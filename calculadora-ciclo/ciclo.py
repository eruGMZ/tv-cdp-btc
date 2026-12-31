#!/usr/bin/env python3
"""Calculadora de un ciclo MXN → USDT → BTC → USDT → MXN en Binance Spot.

Pide los datos que conoces y estima el resto. Los valores estimados se marcan
con "~". Consulta en Binance el precio actual de USDT/MXN (público, sin API key);
sin conexión, te lo pide. Nunca envía órdenes.

Uso:
  ./ciclo.py                                    simula un ciclo; no guarda nada
  ./ciclo.py abrir --mxn 6000 --btc 0.00315     registra la compra de ahora
  ./ciclo.py cerrar --btc 0.00314               registra la venta y calcula
  ./ciclo.py cerrar                             cierra un ciclo de vigilar.py
  ./ciclo.py csv                                vuelve a crear datos/ciclos.csv

«abrir» y «cerrar» toman el bid/ask del momento en que los ejecutas y suponen
la comisión, así que su resultado es una estimación. Con un ciclo registrado por
vigilar.py, «cerrar» lee tus órdenes de USDT/MXN y el resultado es exacto.
"""
import argparse
import csv
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from decimal import ROUND_DOWN, Decimal as D

import cierre
import vigilar
from vigilar import Binance, ErrorFatal, ErrorTemporal, texto

# --- Supuestos para lo que no conozcas. Cámbialos aquí si hace falta. ---
COMISION = D("0.001")           # 0.1 % por orden, sin BNB
COMISION_BNB = D("0.00075")     # 0.075 % por orden, pagando con BNB
SLIPPAGE = D("0.000013")        # 0.0013 % por orden de BTC
SPREAD = D("0.01")              # diferencia ask − bid en BTC/USDT, en USDT
PASO_BTC = D("0.00001")         # cantidad mínima en que avanza BTC/USDT
PASO_USDT = D("1")              # cantidad mínima en que avanza USDT/MXN
MINIMO_USDT = D("5")            # valor mínimo de una orden BTC/USDT
MINIMO_MXN = D("150")           # valor mínimo de una orden USDT/MXN

CERO = D(0)


def al_paso(cantidad, paso):
    """Redondea hacia abajo al paso que admite Binance."""
    return (cantidad / paso).to_integral_value(ROUND_DOWN) * paso


def calcular(d):
    """Fórmulas de la sección 5 del documento. Con BNB, fee_buy va en USDT.

    El cierre exacto usa bnb=False y pone en fee_bnb_usdt lo cobrado en BNB.
    """
    r = {}
    q, fb, fs = d["btc_real"], d["avg_fill_buy"], d["avg_fill_sell"]
    r["capital_usdt"] = q * fb
    r["mid_buy"] = (d["bid_buy"] + d["ask_buy"]) / 2
    r["mid_sell"] = (d["bid_sell"] + d["ask_sell"]) / 2
    r["slippage_buy"] = fb - d["ask_buy"]
    r["slippage_sell"] = d["bid_sell"] - fs
    r["btc_esperado"] = r["capital_usdt"] / d["ask_buy"]

    fee_buy_usdt = d["fee_buy"] if d["bnb"] else d["fee_buy"] * fs
    r["fees_totales"] = fee_buy_usdt + d["fee_sell"] + d.get("fee_bnb_usdt", CERO)
    r["pnl_neto"] = (fs - fb) * q - r["fees_totales"]
    r["roi_neto"] = r["pnl_neto"] / r["capital_usdt"] * 100

    r["pnl_vs_mid"] = (r["mid_sell"] - r["mid_buy"]) * q
    r["spread_cost"] = ((d["ask_buy"] - r["mid_buy"])
                        + (r["mid_sell"] - d["bid_sell"])) * q
    r["slippage_cost"] = (r["slippage_buy"] + r["slippage_sell"]) * q

    r["profit"] = d["mxn_finales"] - d["monto_mxn"] - d["comisiones_bnb_mxn"]
    r["round_trip"] = r["profit"] / d["monto_mxn"] * 100
    r["costo_mxn"] = r["pnl_neto"] * d["tc_salida"] - r["profit"]

    fee_btc = CERO if d["bnb"] else d["fee_buy"]
    fee_usdt = CERO if d["bnb"] else d["fee_sell"]
    r["sobrante_btc"] = q - fee_btc - d["btc_vendido"]
    r["sobrante_usdt"] = (d["usdt_comprado"] - r["capital_usdt"] + fs * d["btc_vendido"] - fee_usdt - d["usdt_vendido"])
    return r


CONCEPTOS_MXN = (
    ("mxn_movimiento_btc", "Movimiento del precio de BTC"),
    ("mxn_comisiones_btc", "Comisiones al comprar y vender BTC"),
    ("mxn_comisiones_usdt", "Comisiones al comprar y vender USDT"),
    ("mxn_comisiones_bnb", "Comisiones pagadas en BNB"),
    ("mxn_cambio_usdt", "Cambio del precio USDT/MXN"),
    ("mxn_usdt_sin_cambiar", "USDT sin cambiar a pesos"),
    ("mxn_btc_sin_vender", "BTC sin vender"),
)


def desglose_mxn(d, r):
    """Reparte la ganancia real por concepto, en pesos. La suma es profit.

    Lo que está en USDT se convierte al precio de venta de USDT.
    """
    q, fb, fs, tc = d["btc_real"], d["avg_fill_buy"], d["avg_fill_sell"], d["tc_salida"]
    usdt_bruto = d["monto_mxn"] / d["tc_entrada"]
    comision_btc = CERO if d["bnb"] else d["fee_buy"] * fs + d["fee_sell"]
    comision_usdt = ((usdt_bruto - d["usdt_comprado"]) * tc
                     + d["usdt_vendido"] * tc - d["mxn_finales"])
    return {
        "mxn_movimiento_btc": (fs - fb) * q * tc,
        "mxn_comisiones_btc": -comision_btc * tc,
        "mxn_comisiones_usdt": -comision_usdt,
        "mxn_comisiones_bnb": -d["comisiones_bnb_mxn"],
        "mxn_cambio_usdt": usdt_bruto * (tc - d["tc_entrada"]),
        "mxn_usdt_sin_cambiar": -r["sobrante_usdt"] * tc,
        "mxn_btc_sin_vender": -r["sobrante_btc"] * fs * tc,
    }


# --- Consola ---

def leer_numero(texto):
    """Acepta 6000, 6,000 y 6,000.50. Rechaza 20,5 porque es ambiguo."""
    texto = texto.strip().lstrip("$").replace(" ", "")
    if re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d+)?", texto):
        texto = texto.replace(",", "")
    if not re.fullmatch(r"\d+(\.\d*)?|\.\d+", texto):
        raise ValueError
    return D(texto)


def fmt(valor, dec=2, signo=False):
    valor = round(valor, dec) + CERO     # "+ CERO" evita mostrar -0.00
    return f"{valor:{'+' if signo else ''},.{dec}f}"


class Entrada:
    def __init__(self):
        self.estimados = set()

    def numero(self, clave, texto, unidad, estimado=None, dec=2,
               minimo=CERO, permite_cero=False):
        """Sin estimado, el dato es obligatorio. Con estimado, Enter lo acepta."""
        pista = "" if estimado is None else f" [Enter = ~{fmt(estimado, dec)}]"
        while True:
            respuesta = input(f"  {texto} ({unidad}){pista}: ").strip()
            if not respuesta and estimado is not None:
                self.estimados.add(clave)
                return estimado
            try:
                valor = leer_numero(respuesta)
            except ValueError:
                print("    Escribe un número con punto decimal, por ejemplo 6000.50")
                continue
            if valor == 0 and not permite_cero:
                print("    Debe ser mayor que cero.")
            elif valor < minimo:
                print(f"    El mínimo es {fmt(minimo, dec)} {unidad}.")
            else:
                return valor

    @staticmethod
    def si_no(texto):
        while True:
            respuesta = input(f"  {texto} (s/N): ").strip().lower()
            if respuesta in ("", "n", "no"):
                return False
            if respuesta in ("s", "si", "sí"):
                return True
            print("    Responde s o n.")


def precio_usdt_mxn():
    """Bid y ask actuales de USDT/MXN en Binance, o (None, None) si falla."""
    try:
        datos = Binance().pedir("/api/v3/ticker/bookTicker", symbol="USDTMXN")
        bid, ask = D(datos["bidPrice"]), D(datos["askPrice"])
    except (ErrorTemporal, ErrorFatal, KeyError, TypeError, ArithmeticError):
        return None, None
    return (bid, ask) if 0 < bid <= ask else (None, None)


def pedir_datos(e):
    d = {}
    print("\nLo que necesito de ti")
    presupuesto = e.numero("monto_mxn", "Pesos que inviertes", "MXN",
                           minimo=MINIMO_MXN)
    bid, ask = precio_usdt_mxn()
    if ask:
        print(f"  USDT/MXN en Binance ahora: compras a {fmt(ask, 3)}, vendes a {fmt(bid, 3)}.")
        print("  Enter usa ese precio. Si ya hiciste la orden, escribe el de tu historial.")
    else:
        print("  No pude consultar USDT/MXN en Binance; escribe el precio tú.")
    d["tc_entrada"] = e.numero("tc_entrada", "Precio al comprar USDT", "MXN por USDT",
                               estimado=ask, dec=3)
    d["avg_fill_buy"] = e.numero("avg_fill_buy", "Precio al comprar BTC", "USDT")
    d["avg_fill_sell"] = e.numero("avg_fill_sell", "Precio al vender BTC", "USDT")
    d["tc_salida"] = e.numero("tc_salida", "Precio al vender USDT", "MXN por USDT",
                              estimado=bid or d["tc_entrada"], dec=3)
    d["bnb"] = bnb = e.si_no("¿Pagas las comisiones con BNB?")
    tasa = COMISION_BNB if bnb else COMISION
    fb, fs = d["avg_fill_buy"], d["avg_fill_sell"]

    print("\nLo que quizá conozcas (si no, lo estimo)")
    exactos = e.si_no("¿Tienes las cantidades y comisiones exactas de Binance?")
    libro = e.si_no("¿Anotaste el bid y el ask de cada orden de BTC?")

    def dato(clave, texto, unidad, estimado, dec, cero=False):
        if exactos:
            return e.numero(clave, texto, unidad, estimado, dec, permite_cero=cero)
        e.estimados.add(clave)
        return estimado

    precio_bnb = {}

    def comision_bnb(clave, texto, valor_usdt, momento):
        """Devuelve la comisión en USDT a partir del BNB cobrado, o la estima."""
        if exactos:
            respuesta = e.numero(clave, texto + ", 0 si no la sabes", "BNB",
                                 CERO, 8, permite_cero=True)
            if respuesta:
                e.estimados.discard(clave)
                if momento not in precio_bnb:
                    precio_bnb[momento] = e.numero(
                        "precio_bnb", f"Precio de BNB {momento}", "USDT")
                return respuesta * precio_bnb[momento]
        e.estimados.add(clave)
        return valor_usdt

    if exactos:
        print("\nDatos exactos (Enter acepta la estimación)")

    # 1. MXN → USDT. Solo se compran USDT enteros; el resto queda en pesos.
    usdt_bruto = al_paso(presupuesto / d["tc_entrada"], PASO_USDT)
    d["monto_mxn"] = dato("monto_mxn", "Pesos realmente gastados", "MXN",
                          usdt_bruto * d["tc_entrada"], 2)
    d["mxn_sin_usar"] = max(presupuesto - d["monto_mxn"], CERO)
    usdt_bruto = d["monto_mxn"] / d["tc_entrada"]
    d["usdt_comprado"] = dato("usdt_comprado", "USDT recibidos, ya sin comisión",
                              "USDT", usdt_bruto * (1 if bnb else 1 - tasa), 4)
    bnb_1 = (comision_bnb("comisiones_bnb_mxn", "Comisión al comprar USDT",
                          usdt_bruto * tasa, "en la compra") if bnb else CERO)

    # 2. USDT → BTC
    d["btc_real"] = dato("btc_real", "BTC comprado, antes de comisión", "BTC",
                         al_paso(d["usdt_comprado"] / fb, PASO_BTC), 8)
    if d["btc_real"] * fb < MINIMO_USDT:
        raise ValueError(f"La compra de BTC no llega al mínimo de {MINIMO_USDT} USDT.")
    if bnb:
        d["fee_buy"] = comision_bnb("fee_buy", "Comisión al comprar BTC",
                                    d["btc_real"] * fb * tasa, "en la compra")
    else:
        d["fee_buy"] = dato("fee_buy", "Comisión al comprar BTC", "BTC",
                            d["btc_real"] * tasa, 8, cero=True)

    # 3. BTC → USDT
    disponible = d["btc_real"] - (CERO if bnb else d["fee_buy"])
    d["btc_vendido"] = dato("btc_vendido", "BTC vendido", "BTC",
                            al_paso(disponible, PASO_BTC), 8)
    if d["btc_vendido"] * fs < MINIMO_USDT:
        raise ValueError(f"La venta de BTC no llega al mínimo de {MINIMO_USDT} USDT.")
    estimada = d["btc_vendido"] * fs * tasa
    if bnb:
        d["fee_sell"] = comision_bnb("fee_sell", "Comisión al vender BTC",
                                     estimada, "en la venta")
    else:
        d["fee_sell"] = dato("fee_sell", "Comisión al vender BTC", "USDT",
                             estimada, 6, cero=True)

    # 4. USDT → MXN
    saldo = (d["usdt_comprado"] - d["btc_real"] * fb + d["btc_vendido"] * fs
             - (CERO if bnb else d["fee_sell"]))
    d["usdt_vendido"] = dato("usdt_vendido", "USDT cambiados a pesos", "USDT",
                             al_paso(saldo, PASO_USDT), 2)
    if d["usdt_vendido"] * d["tc_salida"] < MINIMO_MXN:
        raise ValueError(f"La venta de USDT no llega al mínimo de {MINIMO_MXN} MXN.")
    d["mxn_finales"] = dato(
        "mxn_finales", "Pesos recibidos, ya sin comisión", "MXN",
        d["usdt_vendido"] * d["tc_salida"] * (1 if bnb else 1 - tasa), 2)
    bnb_4 = (comision_bnb("comisiones_bnb_mxn", "Comisión al vender USDT",
                          d["usdt_vendido"] * tasa, "en la venta") if bnb else CERO)

    d["comisiones_bnb_mxn"] = CERO
    if bnb:
        d["comisiones_bnb_mxn"] = ((bnb_1 + d["fee_buy"]) * d["tc_entrada"]
                                   + (d["fee_sell"] + bnb_4) * d["tc_salida"])

    # Bid y ask: se parte del precio ejecutado y se descuentan los supuestos.
    ask_buy, bid_sell = fb / (1 + SLIPPAGE), fs / (1 - SLIPPAGE)
    if libro:
        print("\nBid y ask al enviar cada orden")

        def par(momento, sufijo):
            while True:
                bid = e.numero("bid_" + sufijo, f"Bid al {momento}", "USDT")
                ask = e.numero("ask_" + sufijo, f"Ask al {momento}", "USDT")
                if ask >= bid:
                    return bid, ask
                print("    El ask no puede ser menor que el bid. Repite los dos.")

        d["bid_buy"], d["ask_buy"] = par("comprar", "buy")
        d["bid_sell"], d["ask_sell"] = par("vender", "sell")
    else:
        d["ask_buy"], d["bid_buy"] = ask_buy, ask_buy - SPREAD
        d["bid_sell"], d["ask_sell"] = bid_sell, bid_sell + SPREAD
        e.estimados |= {"bid_buy", "ask_buy", "bid_sell", "ask_sell"}
    return d


def mostrar(d, r, estimados):
    est = set(estimados)
    # Un resultado es estimado si depende de algún dato estimado.
    cantidades = {"btc_real"} & est
    comisiones = ({"fee_buy", "fee_sell"} & est)
    libro = {"ask_buy", "bid_sell"} & est
    tramos = {"monto_mxn", "mxn_finales", "comisiones_bnb_mxn"} & est
    if not d["bnb"]:
        tramos.discard("comisiones_bnb_mxn")
    elif est & {"tc_entrada", "tc_salida"}:
        tramos.add("comisiones_bnb_mxn")
    if cantidades:
        est |= {"capital_usdt", "btc_esperado"}
    if "ask_buy" in est:
        est |= {"mid_buy", "slippage_buy", "btc_esperado"}
    if "bid_sell" in est:
        est |= {"mid_sell", "slippage_sell"}
    if libro or cantidades:
        est |= {"pnl_vs_mid", "spread_cost", "slippage_cost"}
    if comisiones:
        est.add("fees_totales")
    if comisiones or cantidades:
        est |= {"pnl_neto", "roi_neto"}
    if tramos or (d["bnb"] and comisiones):
        est |= {"profit", "round_trip", "comisiones_bnb_mxn"}
    if est & {"pnl_neto", "profit", "tc_salida"}:
        est.add("costo_mxn")
    if est & {"btc_real", "btc_vendido"} or (not d["bnb"] and "fee_buy" in est):
        est.add("sobrante_btc")
    if (est & {"usdt_comprado", "btc_real", "btc_vendido", "usdt_vendido"}
            or (not d["bnb"] and "fee_sell" in est)):
        est.add("sobrante_usdt")

    todo = {**d, **r}

    def fila(clave, nombre, unidad, dec=2, signo=False, extra=""):
        marca = "~" if clave in est else " "
        numero = fmt(todo[clave], dec, signo)
        print(f"  {nombre:<34}{marca}{numero:>14} {unidad}{extra}")

    def deslizamiento(clave, nombre, base):
        fila(clave, nombre, "USDT", extra=f" por BTC ({fmt(r[clave] / base * 100, 4)}%)")

    print("\n" + "=" * 62 + "\nRESULTADO   (~ = estimado, no sale de tus órdenes)\n" + "=" * 62)
    print("Compra")
    fila("monto_mxn", "Monto invertido", "MXN")
    if d["mxn_sin_usar"]:
        fila("mxn_sin_usar", "Pesos que no se usaron", "MXN")
    fila("tc_entrada", "Precio al comprar USDT", "MXN", 3)
    fila("usdt_comprado", "USDT recibidos", "USDT")
    fila("capital_usdt", "USDT usados", "USDT")
    fila("mid_buy", "Precio medio al comprar", "USDT")
    fila("ask_buy", "Ask", "USDT")
    fila("avg_fill_buy", "Precio ejecutado", "USDT")
    deslizamiento("slippage_buy", "Deslizamiento", d["ask_buy"])
    fila("btc_esperado", "BTC esperado", "BTC", 8)
    fila("btc_real", "BTC comprado", "BTC", 8)
    if d["bnb"]:
        fila("fee_buy", "Comisión, pagada en BNB", "USDT", 3)
    else:
        fila("fee_buy", "Comisión", "BTC", 8)
    print("Venta")
    fila("mid_sell", "Precio medio al vender", "USDT")
    fila("bid_sell", "Bid", "USDT")
    fila("avg_fill_sell", "Precio ejecutado", "USDT")
    deslizamiento("slippage_sell", "Deslizamiento", d["bid_sell"])
    fila("btc_vendido", "BTC vendido", "BTC", 8)
    fila("fee_sell", "Comisión, pagada en BNB" if d["bnb"] else "Comisión", "USDT", 3)
    if d.get("fee_bnb_usdt"):
        fila("fee_bnb_usdt", "Comisiones de BTC pagadas en BNB", "USDT", 3)
    print("De dónde sale el resultado en USDT")
    fila("pnl_vs_mid", "Movimiento del precio", "USDT", 3, True)
    fila("spread_cost", "− Spread", "USDT", 3)
    fila("slippage_cost", "− Deslizamiento", "USDT", 3)
    fila("fees_totales", "− Comisiones", "USDT", 3)
    fila("pnl_neto", "= Ganancia neta en USDT", "USDT", 3, True)
    fila("roi_neto", "Rentabilidad neta en USDT", "%", 2, True)
    print("Resultado final en MXN")
    fila("usdt_vendido", "USDT cambiados a pesos", "USDT")
    fila("tc_salida", "Precio al vender USDT", "MXN", 3)
    fila("mxn_finales", "MXN finales", "MXN")
    if d["comisiones_bnb_mxn"]:
        fila("comisiones_bnb_mxn", "Comisiones en BNB (4 órdenes)", "MXN")
    fila("costo_mxn", "Costo de los tramos MXN", "MXN")
    fila("sobrante_btc", "BTC sin vender", "BTC", 8)
    fila("sobrante_usdt", "USDT sin cambiar", "USDT", 3)
    print("-" * 62)
    fila("profit", "GANANCIA REAL" if r["profit"] >= 0 else "PÉRDIDA REAL", "MXN", 2, True)
    fila("round_trip", "RENTABILIDAD DEL CICLO", "%", 2, True)
    print("-" * 62)

    print("\nDE DÓNDE SALE EL RESULTADO, SOLO EN MXN")
    print("-" * 62)
    montos = desglose_mxn(d, r)
    for clave, nombre in CONCEPTOS_MXN:
        if round(montos[clave], 2):
            print(f"  {nombre:<40}{fmt(montos[clave], 2, True):>12} MXN")
    print("-" * 62)
    print(f"  {'TOTAL':<40}{fmt(r['profit'], 2, True):>12} MXN")
    print("-" * 62)

    if r["sobrante_btc"] < 0 or r["sobrante_usdt"] < -D("0.01"):
        print("Aviso: hay un sobrante negativo. Usaste saldo que ya tenías antes del\n"
              "ciclo, o alguna cantidad no es correcta. Revisa los datos.")
    if r["sobrante_usdt"] > cierre.TOLERANCIA_USDT:
        print(f"Aviso: quedaron {fmt(r['sobrante_usdt'])} USDT sin cambiar, que no cuentan "
              "en la ganancia real.")


# --- Registro sin preguntas: abrir, cerrar y csv ---

def precios_actuales():
    """Bid/ask de BTC/USDT y USDT/MXN en una sola consulta, con reintentos."""
    pares = json.dumps(["BTCUSDT", "USDTMXN"], separators=(",", ":"))
    for intento in range(3):
        if intento:
            time.sleep(1)
        try:
            datos = Binance().pedir("/api/v3/ticker/bookTicker", symbols=pares)
            libros = {x["symbol"]: {"bid": x["bidPrice"], "ask": x["askPrice"]}
                      for x in datos}
            if all(0 < D(libros[p]["bid"]) <= D(libros[p]["ask"])
                   for p in ("BTCUSDT", "USDTMXN")):
                return libros
        except (ErrorTemporal, ErrorFatal, KeyError, TypeError, ArithmeticError):
            pass
    raise ErrorFatal("no pude obtener los precios de Binance y no guardé nada.\n"
                     "Repite el comando añadiendo los precios de tus órdenes:\n"
                     "  --precio-btc 95051.20 --precio-usdt 20.013")


def tomar_precios(opciones, lado):
    """Precios de la operación. Los que escribas tienen prioridad sobre los actuales."""
    btc, usdt = opciones.precio_btc, opciones.precio_usdt
    libros = precios_actuales() if btc is None or usdt is None else {}
    if btc is None:
        libro_btc = libros["BTCUSDT"]
        btc = D(libro_btc[lado])
    else:
        bid, ask = (btc - SPREAD, btc) if lado == "ask" else (btc, btc + SPREAD)
        libro_btc = {"bid": texto(bid), "ask": texto(ask), "supuesto": True}
    if usdt is None:
        libro_usdt = libros["USDTMXN"]
        usdt = D(libro_usdt[lado])
    else:
        libro_usdt = {"bid": None, "ask": None, lado: texto(usdt)}
    return btc, libro_btc, usdt, libro_usdt


def orden_estimada(lado, cantidad, precio, comision, activo, libro):
    ahora = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
    return {"id_orden": None, "par": "BTCUSDT", "lado": lado, "tipo": "ESTIMADA",
            "fecha_envio_utc": ahora, "fecha_ejecucion_utc": ahora,
            "cantidad": texto(cantidad), "importe_usdt": texto(cantidad * precio),
            "precio_medio": texto(precio), "comisiones": {activo: texto(comision)},
            "libro": None if libro.get("supuesto") else libro}


def comprobar_btc(btc, precio):
    if btc != al_paso(btc, PASO_BTC):
        raise ErrorFatal(f"{texto(btc)} BTC no es una cantidad válida: "
                         f"Binance avanza de {PASO_BTC} en {PASO_BTC}.")
    if btc * precio < MINIMO_USDT:
        raise ErrorFatal(f"{texto(btc)} BTC no llega al mínimo de {MINIMO_USDT} USDT.")


def abrir(opciones):
    with vigilar.bloquear():
        registro = vigilar.cargar()
        activo = vigilar.ciclo_activo(registro)
        if activo:
            raise ErrorFatal(f"el ciclo {activo['id']} sigue sin cerrar "
                             f"({activo['estado']}). Ciérralo antes de abrir otro.")
        precio, libro, tc, libro_usdt = tomar_precios(opciones, "ask")
        comprobar_btc(opciones.btc, precio)
        tasa = COMISION_BNB if opciones.bnb else COMISION
        usdt = al_paso(opciones.mxn / tc, PASO_USDT)
        monto = usdt * tc
        if monto < MINIMO_MXN:
            raise ErrorFatal(f"la compra de USDT no llega al mínimo de {MINIMO_MXN} MXN.")
        comprado = usdt * (1 if opciones.bnb else 1 - tasa)
        capital = opciones.btc * precio
        if capital > comprado * D("1.01"):
            raise ErrorFatal(
                f"{texto(opciones.btc)} BTC cuestan {fmt(capital)} USDT, pero con "
                f"{fmt(opciones.mxn)} MXN compras {fmt(comprado)}. Revisa las cantidades.")
        fee = (capital if opciones.bnb else opciones.btc) * tasa
        ciclo = {
            "id": len(registro["ciclos"]) + 1, "modo": "estimado", "estado": "ABIERTO",
            "bnb": opciones.bnb,
            "compra_btc": orden_estimada("BUY", opciones.btc, precio, fee,
                                         "USDT" if opciones.bnb else "BTC", libro),
            "venta_btc": None,
            "entrada": {
                "monto_mxn": texto(monto), "mxn_sin_usar": texto(opciones.mxn - monto),
                "tc_entrada": texto(tc), "usdt_comprado": texto(comprado),
                "comision_usdt": texto(usdt * tasa),
                "btc_bid": libro["bid"], "btc_ask": libro["ask"],
                "usdt_mxn": libro_usdt,
                "precios_escritos": [n for n, v in (("avg_fill_buy", opciones.precio_btc),
                                                    ("tc_entrada", opciones.precio_usdt))
                                     if v is not None]},
            "salida": None, "resultado": None}
        registro["ciclos"].append(ciclo)
        vigilar.guardar(registro)
        print(f"Ciclo {ciclo['id']} ABIERTO (estimado)")
        print(f"  {fmt(monto)} MXN → {fmt(comprado)} USDT, a {fmt(tc, 3)} MXN por USDT")
        vigilar.mostrar_orden(ciclo["compra_btc"])
        disponible = opciones.btc - (CERO if opciones.bnb else fee)
        print(f"Al vender, ejecuta: ./ciclo.py cerrar --btc {al_paso(disponible, PASO_BTC)}")
        exportar(registro)


def bid_ask(precio, lado):
    """Bid y ask supuestos a partir del precio ejecutado."""
    if lado == "BUY":
        ask = precio / (1 + SLIPPAGE)
        return ask - SPREAD, ask
    bid = precio / (1 - SLIPPAGE)
    return bid, bid + SPREAD


def cerrar_exacto(opciones, registro, ciclo):
    if opciones.btc or opciones.precio_btc or opciones.precio_usdt:
        raise ErrorFatal(f"el ciclo {ciclo['id']} es exacto y lee los datos de Binance. "
                         "Ejecuta solo: ./ciclo.py cerrar")
    if ciclo["estado"] != "BTC_VENDIDO":
        raise ErrorFatal(f"el ciclo {ciclo['id']} aún no tiene la venta de BTC. "
                         "Si ya vendiste, ejecuta ./vigilar.py para registrarla.")
    api = vigilar.conectar()
    d, compras, ventas = cierre.preparar(api, ciclo, registro,
                                         opciones.usdt_compra, opciones.usdt_venta)
    estimados = set()
    for sufijo, orden in (("buy", ciclo["compra_btc"]), ("sell", ciclo["venta_btc"])):
        claves = f"bid_{sufijo}", f"ask_{sufijo}"
        if orden["libro"]:
            valores = D(orden["libro"]["bid"]), D(orden["libro"]["ask"])
        else:
            valores = bid_ask(D(orden["precio_medio"]), orden["lado"])
            estimados |= set(claves)
        d.update(zip(claves, valores))
    r = calcular(d)
    ciclo["compras_usdt"], ciclo["ventas_usdt"] = compras, ventas
    ciclo["entrada"] = {k: texto(d[k]) for k in ("monto_mxn", "tc_entrada", "usdt_comprado")}
    ciclo["salida"] = {"tc_salida": texto(d["tc_salida"])}
    ciclo["resultado"] = {k: texto(v) for k, v in {**d, **r}.items() if k != "bnb"}
    ciclo["estado"] = "CERRADO"
    vigilar.guardar(registro)
    mostrar(d, r, estimados)
    for nombre, ordenes in (("Compra", compras), ("Venta", ventas)):
        print(f"{nombre} de USDT, orden: " + ", ".join(str(o["id_orden"]) for o in ordenes))
    print(f"Ciclo {ciclo['id']} CERRADO y guardado, con datos exactos.")
    if registro["pendientes"]:
        print("Hay órdenes de BTC pendientes: ejecuta ./vigilar.py para registrarlas.")
    exportar(registro)


def cerrar(opciones):
    with vigilar.bloquear():
        registro = vigilar.cargar()
        ciclo = vigilar.ciclo_activo(registro)
        if ciclo is None:
            raise ErrorFatal("no hay ningún ciclo abierto.")
        if not vigilar.es_estimado(ciclo):
            return cerrar_exacto(opciones, registro, ciclo)
        if opciones.usdt_compra or opciones.usdt_venta:
            raise ErrorFatal("--usdt-compra y --usdt-venta son solo para ciclos exactos.")
        if opciones.btc is None:
            raise ErrorFatal("indica cuánto BTC vendiste: ./ciclo.py cerrar --btc 0.00314")
        compra, entrada, bnb = ciclo["compra_btc"], ciclo["entrada"], ciclo["bnb"]
        fee_buy = D(next(iter(compra["comisiones"].values())))
        comprado = D(compra["cantidad"])
        disponible = comprado - (CERO if bnb else fee_buy)
        maximo = al_paso(disponible, PASO_BTC)
        if opciones.btc > maximo:
            raise ErrorFatal(f"en este ciclo puedes vender {maximo} BTC como máximo.")
        precio, libro, tc, libro_usdt = tomar_precios(opciones, "bid")
        comprobar_btc(opciones.btc, precio)
        tasa = COMISION_BNB if bnb else COMISION
        fee_sell = opciones.btc * precio * tasa
        d = {"bnb": bnb, "btc_real": comprado, "fee_buy": fee_buy,
             "avg_fill_buy": D(compra["precio_medio"]),
             "bid_buy": D(entrada["btc_bid"]), "ask_buy": D(entrada["btc_ask"]),
             "btc_vendido": opciones.btc, "fee_sell": fee_sell, "avg_fill_sell": precio,
             "bid_sell": D(libro["bid"]), "ask_sell": D(libro["ask"]), "tc_salida": tc}
        for clave in ("monto_mxn", "mxn_sin_usar", "tc_entrada", "usdt_comprado"):
            d[clave] = D(entrada[clave])
        saldo = (d["usdt_comprado"] - comprado * d["avg_fill_buy"]
                 + opciones.btc * precio - (CERO if bnb else fee_sell))
        vendido = d["usdt_vendido"] = al_paso(saldo, PASO_USDT)
        if vendido * tc < MINIMO_MXN:
            raise ErrorFatal(f"la venta de USDT no llega al mínimo de {MINIMO_MXN} MXN.")
        d["mxn_finales"] = vendido * tc * (1 if bnb else 1 - tasa)
        d["comisiones_bnb_mxn"] = CERO
        if bnb:
            d["comisiones_bnb_mxn"] = (
                (D(entrada["comision_usdt"]) + fee_buy) * d["tc_entrada"]
                + (fee_sell + vendido * tasa) * tc)
        r = calcular(d)

        escritos = entrada["precios_escritos"] + [
            n for n, v in (("avg_fill_sell", opciones.precio_btc),
                           ("tc_salida", opciones.precio_usdt)) if v is not None]
        ciclo["venta_btc"] = orden_estimada("SELL", opciones.btc, precio, fee_sell,
                                            "USDT", libro)
        ciclo["salida"] = {"tc_salida": texto(tc), "btc_bid": libro["bid"],
                           "btc_ask": libro["ask"], "usdt_mxn": libro_usdt,
                           "precios_escritos": escritos}
        ciclo["resultado"] = {k: texto(v) for k, v in {**d, **r}.items() if k != "bnb"}
        ciclo["estado"] = "CERRADO"
        vigilar.guardar(registro)
        mostrar(d, r, (set(d) | set(r)) - {"btc_real", "btc_vendido", *escritos})
        print(f"Ciclo {ciclo['id']} CERRADO y guardado.")
        if maximo - opciones.btc >= PASO_BTC:
            print(f"Aviso: te quedaron {disponible - opciones.btc:.8f} BTC sin vender, "
                  "que no cuentan en la ganancia real.")
        exportar(registro)


COLUMNAS_RESULTADO = (
    "usdt_comprado", "capital_usdt", "avg_fill_buy", "btc_real", "fee_buy",
    "avg_fill_sell", "btc_vendido", "fee_sell", "usdt_vendido", "mxn_finales",
    "comisiones_bnb_mxn", "pnl_vs_mid", "spread_cost", "slippage_cost", "fees_totales",
    "pnl_neto", "roi_neto", "costo_mxn", "sobrante_btc", "sobrante_usdt",
    "profit", "round_trip")


def fila_csv(ciclo):
    compra, venta = ciclo["compra_btc"], ciclo["venta_btc"] or {}
    entrada, salida = ciclo.get("entrada") or {}, ciclo.get("salida") or {}
    resultado = ciclo.get("resultado") or {}
    bnb = ciclo.get("bnb")
    if bnb is None:
        bnb = "BNB" in compra["comisiones"]
    fila = {"id": ciclo["id"], "modo": ciclo.get("modo", "exacto"),
            "estado": ciclo["estado"], "bnb": "si" if bnb else "no",
            "fecha_compra_utc": compra["fecha_ejecucion_utc"],
            "fecha_venta_utc": venta.get("fecha_ejecucion_utc"),
            "monto_mxn": entrada.get("monto_mxn")}
    for momento, orden, tramo in (("compra", compra, entrada), ("venta", venta, salida)):
        usdt, btc = tramo.get("usdt_mxn") or {}, orden.get("libro") or {}
        for lado in ("bid", "ask"):
            fila[f"usdt_mxn_{lado}_{momento}"] = usdt.get(lado)
            fila[f"btc_usdt_{lado}_{momento}"] = btc.get(lado) or tramo.get(f"btc_{lado}")
    # Mientras no haya resultado, se muestra lo que ya se sabe de cada orden.
    conocido = {"usdt_comprado": entrada.get("usdt_comprado"),
                "capital_usdt": compra["importe_usdt"],
                "avg_fill_buy": compra["precio_medio"], "btc_real": compra["cantidad"],
                "avg_fill_sell": venta.get("precio_medio"),
                "btc_vendido": venta.get("cantidad")}
    for columna in COLUMNAS_RESULTADO:
        fila[columna] = resultado.get(columna, conocido.get(columna))
    montos = {}
    if resultado:
        valores = {k: D(v) for k, v in resultado.items()}
        # En los ciclos exactos, lo cobrado en BNB ya va aparte.
        valores["bnb"] = ciclo.get("modo") == "estimado" and bnb
        montos = desglose_mxn(valores, valores)
    for columna, _ in CONCEPTOS_MXN:
        fila[columna] = texto(round(montos[columna], 2) + CERO) if montos else None
    for columna, valor in fila.items():
        if isinstance(valor, str) and re.fullmatch(r"-?\d+\.\d{9,}", valor):
            fila[columna] = texto(round(D(valor), 8))
    return fila


def exportar(registro):
    """Crea el CSV completo a partir del JSON, que es el registro principal."""
    ruta = vigilar.ARCHIVO_CICLOS.with_suffix(".csv")
    temporal = ruta.with_suffix(".csv.tmp")
    filas = [fila_csv(c) for c in registro["ciclos"]]
    if not filas:
        print("Todavía no hay ciclos que exportar.")
        return
    try:
        with open(temporal, "w", encoding="utf-8", newline="") as archivo:
            escritor = csv.DictWriter(archivo, fieldnames=list(filas[0]))
            escritor.writeheader()
            escritor.writerows(filas)
        os.chmod(temporal, 0o600)
        os.replace(temporal, ruta)
    except OSError as error:
        print(f"Aviso: el ciclo está guardado, pero no pude crear el CSV ({error}).")
        return
    print(f"CSV: {ruta}")


def solo_csv(_):
    with vigilar.bloquear():
        exportar(vigilar.cargar())


def cantidad(argumento):
    try:
        valor = leer_numero(argumento)
    except ValueError:
        valor = CERO
    if valor <= 0:
        raise argparse.ArgumentTypeError(
            f"«{argumento}» no vale: usa un número mayor que cero con punto decimal")
    return valor


def leer_opciones():
    analizador = argparse.ArgumentParser(
        description="Sin comando, simula un ciclo haciendo preguntas y no guarda nada.")
    comandos = analizador.add_subparsers(dest="comando", metavar="comando")
    p_abrir = comandos.add_parser("abrir", help="registra la compra con los precios de ahora")
    p_abrir.add_argument("--mxn", type=cantidad, required=True, help="pesos que inviertes")
    p_abrir.add_argument("--btc", type=cantidad, required=True,
                         help="BTC comprado, antes de comisión")
    p_abrir.add_argument("--bnb", action="store_true", help="pagas las comisiones con BNB")
    p_abrir.set_defaults(accion=abrir)
    p_cerrar = comandos.add_parser("cerrar", help="registra la venta y calcula el resultado")
    p_cerrar.add_argument("--btc", type=cantidad,
                          help="BTC vendido (solo en ciclos abiertos con «abrir»)")
    for nombre, que in (("--usdt-compra", "compra"), ("--usdt-venta", "venta")):
        p_cerrar.add_argument(nombre, type=int, nargs="+", metavar="ID",
                              help=f"ciclo exacto: órdenes de {que} de USDT, si no las encuentra")
    p_cerrar.set_defaults(accion=cerrar)
    for p in (p_abrir, p_cerrar):
        p.add_argument("--precio-btc", type=cantidad,
                       help="precio de tu orden de BTC en USDT, en lugar del actual")
        p.add_argument("--precio-usdt", type=cantidad,
                       help="precio de tu orden de USDT en MXN, en lugar del actual")
    comandos.add_parser("csv", help="vuelve a crear datos/ciclos.csv").set_defaults(
        accion=solo_csv)
    return analizador.parse_args()


def main():
    opciones = leer_opciones()
    if opciones.comando:
        try:
            opciones.accion(opciones)
        except ErrorFatal as error:
            print(f"Error: {error}", file=sys.stderr)
            return 1
        except KeyboardInterrupt:
            print("\nCancelado.")
            return 130
        return 0

    print("Calculadora de ciclo BTC: MXN → USDT → BTC → USDT → MXN")
    print("Usa punto decimal. Ctrl+C para salir.")
    entrada = Entrada()
    try:
        datos = pedir_datos(entrada)
    except (KeyboardInterrupt, EOFError):
        print("\nCancelado.")
        return 1
    except ValueError as error:
        print(f"\nNo se puede calcular: {error}")
        return 1
    mostrar(datos, calcular(datos), entrada.estimados)
    return 0


if __name__ == "__main__":
    sys.exit(main())

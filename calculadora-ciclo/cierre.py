"""Cierre exacto de un ciclo: lee de Binance las órdenes de USDT/MXN.

Lo usa «ciclo.py cerrar» con los ciclos que registró vigilar.py.
"""
from datetime import datetime
from decimal import Decimal as D

from vigilar import ErrorFatal, TERMINADAS, con_reintentos, resumir

PAR_MXN = "USDTMXN"
# Diferencia admitida entre los USDT del ciclo y los de las órdenes en pesos.
# Cubre el resto que queda por vender USDT enteros y el que venga de otro ciclo.
TOLERANCIA_USDT = D(2)
CERO = D(0)


def milisegundos(fecha_iso):
    return round(datetime.fromisoformat(fecha_iso).timestamp() * 1000)


def comision(orden, activo):
    return D(orden["comisiones"].get(activo, "0"))


def comprobar_monedas(orden, propia):
    otras = set(orden["comisiones"]) - {propia, "BNB"}
    if otras:
        raise ErrorFatal(f"la orden {orden['id_orden']} cobró comisión en "
                         f"{', '.join(sorted(otras))}, y no sé convertirla.")


def bnb_en_usdt(api, orden):
    """Valor en USDT del BNB cobrado, con el precio del segundo de la orden."""
    pagado = comision(orden, "BNB")
    if not pagado:
        return CERO
    segundo = milisegundos(orden["fecha_ejecucion_utc"]) // 1000 * 1000
    velas = con_reintentos(lambda: api.pedir(
        "/api/v3/klines", symbol="BNBUSDT", interval="1s", startTime=segundo, limit=1))
    if not velas or velas[0][0] != segundo:
        raise ErrorFatal("Binance no devolvió el precio de BNB de la orden "
                         f"{orden['id_orden']}. Inténtalo más tarde.")
    return pagado * D(velas[0][4])


def leer_orden(api, orden):
    """Resume una orden de USDT/MXN con todas sus ejecuciones."""
    ejecuciones = con_reintentos(api.ejecuciones, orden["orderId"], PAR_MXN)
    if sum(D(e["qty"]) for e in ejecuciones) != D(orden["executedQty"]):
        raise ErrorFatal("Binance aún no publica todos los datos de la orden "
                         f"{orden['orderId']}. Repite el comando en un minuto.")
    datos = resumir(orden, ejecuciones, None, PAR_MXN, "importe_mxn")
    comprobar_monedas(datos, "USDT" if datos["lado"] == "BUY" else "MXN")
    return datos


def describir(ordenes):
    return "\n".join(f"  {o['orderId']}: {D(o['executedQty']).normalize():f} USDT, "
                     f"{datetime.fromtimestamp(o['time'] / 1000):%Y-%m-%d %H:%M}"
                     for o in ordenes)


def ejecutada(orden):
    return orden["status"] in TERMINADAS and D(orden["executedQty"]) > 0


def elegidas(api, ids, lado, usadas):
    """Órdenes que indicó el usuario por su ID."""
    resultado = []
    for id_orden in dict.fromkeys(ids):
        orden = con_reintentos(api.orden, id_orden, PAR_MXN)
        if orden["side"] != lado or not ejecutada(orden):
            raise ErrorFatal(f"la orden {id_orden} no es una "
                             f"{'compra' if lado == 'BUY' else 'venta'} de USDT completada.")
        if id_orden in usadas:
            raise ErrorFatal(f"la orden {id_orden} ya pertenece a otro ciclo.")
        resultado.append(leer_orden(api, orden))
    return resultado


def buscar_compra(api, candidatas, capital):
    if not candidatas:
        raise ErrorFatal("no encuentro la compra de USDT anterior a la de BTC.\n"
                         "Si cambiaste los pesos con Convert, no aparece aquí.")
    compra = leer_orden(api, candidatas[-1])
    if D(compra["cantidad"]) - comision(compra, "USDT") < capital - TOLERANCIA_USDT:
        raise ErrorFatal(
            f"la última compra de USDT no cubre los {capital:.2f} USDT que usaste.\n"
            "Indica las órdenes del ciclo con --usdt-compra ID [ID ...]. Las más recientes:\n"
            + describir(candidatas[-5:]))
    return [compra]


def buscar_ventas(api, candidatas, saldo):
    """Suma ventas en orden hasta completar los USDT del ciclo."""
    ventas, vendido = [], CERO
    for orden in candidatas:
        if saldo - vendido <= TOLERANCIA_USDT:
            break
        if orden["status"] not in TERMINADAS:
            raise ErrorFatal(f"la venta de USDT {orden['orderId']} sigue en curso. "
                             "Repite el comando cuando se complete.")
        if not ejecutada(orden):
            continue
        ventas.append(leer_orden(api, orden))
        vendido += D(ventas[-1]["cantidad"])
    if saldo - vendido > TOLERANCIA_USDT:
        raise ErrorFatal(
            f"faltan por vender {saldo - vendido:.2f} USDT de este ciclo "
            f"({vendido:.2f} vendidos). El ciclo sigue pendiente.\n"
            "Si no vas a venderlos, indica las ventas con --usdt-venta ID [ID ...].")
    if vendido - saldo > TOLERANCIA_USDT:
        raise ErrorFatal(
            f"vendiste {vendido:.2f} USDT, pero el ciclo solo tenía {saldo:.2f}.\n"
            "Si aun así son las ventas del ciclo, confírmalo con --usdt-venta ID [ID ...]:\n"
            + describir(candidatas[:5]))
    return ventas


def preparar(api, ciclo, registro, ids_compra=None, ids_venta=None):
    """Devuelve los datos para calcular() (sin bid/ask) y las órdenes en pesos."""
    compra, venta = ciclo["compra_btc"], ciclo["venta_btc"]
    comprobar_monedas(compra, "BTC")
    comprobar_monedas(venta, "USDT")
    usadas = {o["id_orden"] for c in registro["ciclos"]
              for o in c.get("compras_usdt", []) + c.get("ventas_usdt", [])}
    todas = [o for o in con_reintentos(api.ordenes, None, 1000, PAR_MXN)
             if o["orderId"] not in usadas]

    capital = D(compra["importe_usdt"])
    if ids_compra:
        compras = elegidas(api, ids_compra, "BUY", usadas)
    else:
        limite = milisegundos(compra["fecha_envio_utc"])
        compras = buscar_compra(api, [o for o in todas if o["side"] == "BUY"
                                      and ejecutada(o) and o["updateTime"] <= limite], capital)
    comprado = sum(D(o["cantidad"]) - comision(o, "USDT") for o in compras)

    saldo = comprado - capital + D(venta["importe_usdt"]) - comision(venta, "USDT")
    if ids_venta:
        ventas = elegidas(api, ids_venta, "SELL", usadas)
    else:
        desde = milisegundos(venta["fecha_envio_utc"])
        ventas = buscar_ventas(api, [o for o in todas if o["side"] == "SELL"
                                     and o["time"] >= desde], saldo)

    pagado = sum(D(o["importe_mxn"]) for o in compras)
    recibido = sum(D(o["importe_mxn"]) for o in ventas)
    vendido = sum(D(o["cantidad"]) for o in ventas)
    tc_entrada = pagado / sum(D(o["cantidad"]) for o in compras)
    tc_salida = recibido / vendido
    bnb_btc = bnb_en_usdt(api, compra), bnb_en_usdt(api, venta)
    bnb_entrada = bnb_btc[0] + sum(bnb_en_usdt(api, o) for o in compras)
    bnb_salida = bnb_btc[1] + sum(bnb_en_usdt(api, o) for o in ventas)
    datos = {
        # Las comisiones en BNB van aparte: una orden puede cobrar en dos monedas.
        "bnb": False,
        "fee_bnb_usdt": sum(bnb_btc),
        "comisiones_bnb_mxn": bnb_entrada * tc_entrada + bnb_salida * tc_salida,
        "monto_mxn": pagado, "mxn_sin_usar": CERO,
        "tc_entrada": tc_entrada, "usdt_comprado": comprado,
        "avg_fill_buy": D(compra["precio_medio"]), "btc_real": D(compra["cantidad"]),
        "fee_buy": comision(compra, "BTC"),
        "avg_fill_sell": D(venta["precio_medio"]), "btc_vendido": D(venta["cantidad"]),
        "fee_sell": comision(venta, "USDT"),
        "usdt_vendido": vendido, "tc_salida": tc_salida,
        "mxn_finales": recibido - sum(comision(o, "MXN") for o in ventas),
    }
    return datos, compras, ventas

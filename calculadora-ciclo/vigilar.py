#!/usr/bin/env python3
"""Vigila tus órdenes de BTC/USDT en Binance Spot y registra el ciclo.

Ejecútalo ANTES de enviar la orden. Guarda el bid/ask del momento en que la
envías, espera a que se complete y anota el ciclo en datos/ciclos.json.
Solo lee: nunca envía órdenes.

Uso:
  ./vigilar.py            vigila hasta registrar la compra o la venta
  ./vigilar.py --probar   comprueba la conexión y la API key, sin registrar nada
  ./vigilar.py --estado   muestra los ciclos guardados
"""
import argparse
import fcntl
import hashlib
import hmac
import http.client
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import deque
from datetime import datetime, timezone
from decimal import Decimal as D
from pathlib import Path

CARPETA = Path(__file__).resolve().parent
ARCHIVO_ENV = CARPETA / ".env"
ARCHIVO_CICLOS = CARPETA / "datos" / "ciclos.json"
URL = "https://api.binance.com"
PAR = "BTCUSDT"

CADA_LIBRO = 1          # segundos entre lecturas del bid/ask
CADA_ORDENES = 3        # segundos entre consultas de órdenes
MEMORIA_LIBRO = 600     # lecturas del bid/ask que se conservan
MAX_DESFASE_MS = 5000   # antigüedad máxima del bid/ask respecto a la orden

TERMINADAS = {"FILLED", "CANCELED", "REJECTED", "EXPIRED", "EXPIRED_IN_MATCH"}
PERMISOS_PROHIBIDOS = {
    "enableWithdrawals": "retiros",
    "enableSpotAndMarginTrading": "trading Spot y Margin",
    "enableMargin": "Margin",
    "enablePortfolioMarginTrading": "Portfolio Margin",
    "enableFutures": "Futuros",
    "enableVanillaOptions": "opciones",
    "enableFixApiTrade": "trading por FIX",
    "enableInternalTransfer": "transferencias internas",
    "permitsUniversalTransfer": "transferencias universales",
}


class ErrorFatal(Exception):
    """Problema que no se arregla reintentando."""


class OrdenArchivada(ErrorFatal):
    """Orden cancelada sin ejecutarse hace más de 90 días: Binance ya no la muestra."""


class ErrorTemporal(Exception):
    """Fallo de red o límite de uso: se reintenta."""

    def __init__(self, mensaje, espera=5):
        super().__init__(mensaje)
        self.espera = espera


# --- Binance ---

def leer_claves():
    valores = {}
    if ARCHIVO_ENV.exists():
        for linea in ARCHIVO_ENV.read_text(encoding="utf-8").splitlines():
            linea = linea.strip()
            if linea and not linea.startswith("#") and "=" in linea:
                nombre, valor = linea.split("=", 1)
                valores[nombre.strip()] = valor.strip().strip("\"'")
    return tuple(os.environ.get(n) or valores.get(n, "")
                 for n in ("BINANCE_API_KEY", "BINANCE_API_SECRET"))


class Binance:
    def __init__(self, key="", secret=""):
        self.key, self.secret = key, secret
        self.desfase = 0    # reloj de Binance − reloj local, en ms

    def ahora(self):
        return int(time.time() * 1000) + self.desfase

    def sincronizar(self):
        antes = time.time()
        servidor = self.pedir("/api/v3/time")["serverTime"]
        self.desfase = int(servidor - (antes + time.time()) / 2 * 1000)

    def pedir(self, ruta, firmado=False, **parametros):
        cabeceras = {}
        if firmado:
            parametros.update(timestamp=self.ahora(), recvWindow=5000)
        consulta = urllib.parse.urlencode(parametros)
        if firmado:
            firma = hmac.new(self.secret.encode(), consulta.encode(), hashlib.sha256)
            consulta += "&signature=" + firma.hexdigest()
            cabeceras["X-MBX-APIKEY"] = self.key
        peticion = urllib.request.Request(f"{URL}{ruta}?{consulta}", headers=cabeceras)
        try:
            with urllib.request.urlopen(peticion, timeout=10) as respuesta:
                return json.load(respuesta)
        except urllib.error.HTTPError as error:
            self._fallo(error)
        except (OSError, http.client.HTTPException, ValueError) as error:
            raise ErrorTemporal(f"sin respuesta de Binance ({type(error).__name__})")

    def _fallo(self, error):
        try:
            cuerpo = json.loads(error.read())
            codigo, mensaje = cuerpo.get("code"), cuerpo.get("msg", "")
        except (OSError, http.client.HTTPException, ValueError, AttributeError):
            codigo, mensaje = None, ""
        if error.code in (418, 429):
            espera = error.headers.get("Retry-After", "")
            raise ErrorTemporal("límite de consultas alcanzado",
                                int(espera) if espera.isdigit() else 60)
        if error.code >= 500:
            raise ErrorTemporal(f"Binance respondió {error.code}")
        if codigo == -1021:
            self.sincronizar()
            raise ErrorTemporal("reloj desajustado, corregido", 1)
        if codigo in (-2014, -2015, -1022):
            raise ErrorFatal("Binance rechazó la API key. Revisa la key, el secret, "
                             "el permiso de lectura y la restricción de IP.")
        clase = OrdenArchivada if codigo == -2026 else ErrorFatal
        raise clase(f"Binance respondió {error.code} ({codigo}): {mensaje}")

    def libro(self):
        antes = self.ahora()
        datos = self.pedir("/api/v3/ticker/bookTicker", symbol=PAR)
        return {"ts": (antes + self.ahora()) // 2,
                "bid": datos["bidPrice"], "ask": datos["askPrice"]}

    def ordenes(self, desde=None, limite=1000, par=PAR):
        extra = {} if desde is None else {"orderId": desde}
        ordenes = self.pedir("/api/v3/allOrders", True, symbol=par, limit=limite, **extra)
        return sorted(ordenes, key=lambda o: o["orderId"])

    def orden(self, id_orden, par=PAR):
        return self.pedir("/api/v3/order", True, symbol=par, orderId=id_orden)

    def ejecuciones(self, id_orden, par=PAR):
        return self.pedir("/api/v3/myTrades", True, symbol=par, orderId=id_orden, limit=1000)

    def revisar_permisos(self):
        permisos = self.pedir("/sapi/v1/account/apiRestrictions", True)
        if not permisos.get("enableReading"):
            raise ErrorFatal("La API key no tiene permiso de lectura.")
        sobran = [n for p, n in PERMISOS_PROHIBIDOS.items() if permisos.get(p)]
        if sobran:
            raise ErrorFatal("La API key debe ser de solo lectura. Desactiva: "
                             + ", ".join(sobran) + ".")


class Libro(threading.Thread):
    """Lee el bid/ask en segundo plano y recuerda los últimos minutos."""

    def __init__(self, api):
        super().__init__(daemon=True)
        self.api = api
        self.lecturas = deque(maxlen=MEMORIA_LIBRO)
        self.lista = threading.Event()

    def run(self):
        while True:
            espera = CADA_LIBRO
            try:
                self.lecturas.append(self.api.libro())
                self.lista.set()
            except ErrorTemporal as error:
                espera = error.espera
            except ErrorFatal:
                espera = 30
            time.sleep(espera)

    def buscar(self, ts_orden):
        """Última lectura anterior a la orden, si es lo bastante reciente."""
        for lectura in reversed(list(self.lecturas)):
            if lectura["ts"] <= ts_orden:
                desfase = ts_orden - lectura["ts"]
                if desfase > MAX_DESFASE_MS:
                    return None
                return {"bid": lectura["bid"], "ask": lectura["ask"],
                        "ms_antes_de_la_orden": desfase}
        return None


# --- Archivo de ciclos ---

def cargar():
    if not ARCHIVO_CICLOS.exists():
        return {"version": 1, "ultimo_order_id": None, "pendientes": [],
                "ciclos": [], "fuera_de_ciclo": []}
    try:
        registro = json.loads(ARCHIVO_CICLOS.read_text(encoding="utf-8"))
    except ValueError:
        raise ErrorFatal(f"{ARCHIVO_CICLOS} está dañado. No lo he modificado.")
    if not isinstance(registro, dict) or registro.get("version") != 1:
        raise ErrorFatal(f"{ARCHIVO_CICLOS} tiene un formato que no reconozco.")
    return registro


def guardar(registro):
    """Escribe en un temporal y lo renombra: un corte no deja el archivo a medias."""
    temporal = ARCHIVO_CICLOS.with_suffix(".tmp")
    with open(temporal, "w", encoding="utf-8") as archivo:
        json.dump(registro, archivo, ensure_ascii=False, indent=2)
        archivo.write("\n")
        archivo.flush()
        os.fsync(archivo.fileno())
    os.chmod(temporal, 0o600)
    os.replace(temporal, ARCHIVO_CICLOS)


def bloquear():
    """Impide que dos programas escriban a la vez."""
    ARCHIVO_CICLOS.parent.mkdir(mode=0o700, exist_ok=True)
    candado = open(ARCHIVO_CICLOS.parent / ".candado", "w")
    try:
        fcntl.flock(candado, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        raise ErrorFatal("Otro programa está usando el archivo de ciclos. "
                         "¿Tienes vigilar.py abierto en otra terminal?")
    return candado


def ciclo_activo(registro):
    ciclos = registro["ciclos"]
    return ciclos[-1] if ciclos and ciclos[-1]["estado"] != "CERRADO" else None


def es_estimado(ciclo):
    """Los ciclos de «ciclo.py abrir» son estimados; los de vigilar, exactos."""
    return ciclo.get("modo") == "estimado"


# --- Lógica ---

def fecha(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc).isoformat(timespec="milliseconds")


def texto(numero):
    return format(numero, "f")


def ts_envio(orden):
    """Momento en que la orden entró al mercado. None si es un stop sin activar."""
    momento = orden.get("workingTime", orden["time"])
    return momento if momento > 0 else None


def resumir(orden, ejecuciones, libro, par=PAR, campo_importe="importe_usdt"):
    """Une las ejecuciones parciales de una orden en un solo registro."""
    cantidad = sum(D(e["qty"]) for e in ejecuciones)
    importe = sum(D(e["quoteQty"]) for e in ejecuciones)
    comisiones = {}
    for e in ejecuciones:
        activo = e["commissionAsset"]
        comisiones[activo] = comisiones.get(activo, D(0)) + D(e["commission"])
    return {
        "id_orden": orden["orderId"],
        "par": par,
        "lado": orden["side"],
        "tipo": orden["type"],
        "fecha_envio_utc": fecha(ts_envio(orden) or orden["time"]),
        "fecha_ejecucion_utc": fecha(max(e["time"] for e in ejecuciones)),
        "cantidad": texto(cantidad),
        campo_importe: texto(importe),
        "precio_medio": texto(importe / cantidad),
        "comisiones": {a: texto(c) for a, c in comisiones.items()},
        "libro": libro,     # None = no se capturó; habrá que estimarlo
    }


def btc_recibido(compra):
    return D(compra["cantidad"]) - D(compra["comisiones"].get("BTC", "0"))


def anotar(registro, datos):
    """Coloca la orden en su ciclo. Devuelve el mensaje y si era la esperada."""
    activo = ciclo_activo(registro)
    if datos["lado"] == "BUY" and activo is None:
        registro["ciclos"].append({"id": len(registro["ciclos"]) + 1,
                                   "estado": "ABIERTO",
                                   "compra_btc": datos, "venta_btc": None})
        return f"Ciclo {len(registro['ciclos'])} ABIERTO", True
    if datos["lado"] == "SELL" and activo and activo["estado"] == "ABIERTO":
        activo["venta_btc"] = datos
        activo["estado"] = "BTC_VENDIDO"
        mensaje = f"Ciclo {activo['id']}: BTC VENDIDO"
        resto = btc_recibido(activo["compra_btc"]) - D(datos["cantidad"])
        if abs(resto) >= D("0.00002"):
            mensaje += (f"\n  Aviso: la venta no coincide con la compra "
                        f"(diferencia de {texto(resto)} BTC).")
        return mensaje, True
    registro["fuera_de_ciclo"].append(datos)
    return ("Aviso: esta orden no encaja en el ciclo actual. "
            "La guardé en \"fuera_de_ciclo\""), False


def mostrar_orden(datos):
    lado = "Compra" if datos["lado"] == "BUY" else "Venta"
    comisiones = " + ".join(f"{c} {a}" for a, c in datos["comisiones"].items())
    print(f"  {lado} de {datos['cantidad']} BTC a {D(datos['precio_medio']):,.2f} USDT")
    print(f"  Comisión: {comisiones}")
    if datos["libro"]:
        ms = datos["libro"].get("ms_antes_de_la_orden")
        cuando = ("tomado al ejecutar el comando" if ms is None
                  else f"leído {ms} ms antes de la orden")
        print(f"  Bid {D(datos['libro']['bid']):,.2f} / ask {D(datos['libro']['ask']):,.2f}, "
              f"{cuando}")
    else:
        print("  Bid/ask: no capturado, se estimará en el cálculo")


def revisar(api, registro, libro):
    """Una vuelta: busca órdenes nuevas y completa las pendientes.

    Guarda tras cada cambio. Devuelve True si se registró la orden esperada.
    """
    nuevas = api.ordenes(registro["ultimo_order_id"] + 1)
    vistas = {o["orderId"]: o for o in nuevas}
    for orden in nuevas:
        registro["pendientes"].append({"id_orden": orden["orderId"], "libro": None})
        registro["ultimo_order_id"] = orden["orderId"]
        if orden["status"] not in TERMINADAS:
            print(f"Orden {orden['orderId']} detectada; espero a que se complete.")
    if nuevas:
        # El bid/ask se guarda ya: la orden puede tardar días en completarse.
        for pendiente in registro["pendientes"]:
            orden = vistas.get(pendiente["id_orden"])
            if orden and ts_envio(orden):
                pendiente["libro"] = libro.buscar(ts_envio(orden))
        guardar(registro)

    esperada = en_espera = False
    for pendiente in list(registro["pendientes"]):
        id_orden = pendiente["id_orden"]
        try:
            orden = vistas.get(id_orden) or api.orden(id_orden)
        except OrdenArchivada:
            registro["pendientes"].remove(pendiente)
            guardar(registro)
            print(f"Orden {id_orden} cancelada sin ejecutarse y archivada; no se registra.")
            continue
        if pendiente["libro"] is None and ts_envio(orden):
            pendiente["libro"] = libro.buscar(ts_envio(orden))
            if pendiente["libro"]:
                guardar(registro)
        if orden["status"] not in TERMINADAS:
            continue
        ejecutado = D(orden["executedQty"])
        if ejecutado == 0:
            registro["pendientes"].remove(pendiente)
            guardar(registro)
            print(f"Orden {id_orden} cancelada sin ejecutarse; no se registra.")
            continue
        # Una compra hecha antes de cerrar el ciclo anterior abre el siguiente:
        # espera en "pendientes", con las órdenes posteriores, hasta ese cierre.
        activo = ciclo_activo(registro)
        if activo and activo["estado"] == "BTC_VENDIDO" and orden["side"] == "BUY":
            en_espera = True
        if en_espera:
            print(f"Orden {id_orden} en espera: se registrará cuando cierres el ciclo "
                  f"{activo['id']} y vuelvas a ejecutar vigilar.py.")
            continue
        ejecuciones = api.ejecuciones(id_orden)
        if sum(D(e["qty"]) for e in ejecuciones) != ejecutado:
            continue    # Binance aún no publica todas las ejecuciones
        datos = resumir(orden, ejecuciones, pendiente["libro"])
        mensaje, era_esperada = anotar(registro, datos)
        registro["pendientes"].remove(pendiente)
        guardar(registro)
        esperada = esperada or era_esperada
        print(f"\n{mensaje}")
        mostrar_orden(datos)
    return esperada


def primer_uso(api, registro):
    """Marca desde qué orden se vigila, para no mezclar el historial anterior.

    Las órdenes que siguen abiertas se vigilan, aunque sean anteriores.
    """
    ordenes = api.ordenes()
    vigiladas = [o["orderId"] for o in ordenes if o["status"] not in TERMINADAS]
    for id_orden in vigiladas:
        print(f"Orden {id_orden} ya estaba abierta; espero a que se complete.")
    ejecutadas = [o for o in ordenes
                  if o["status"] in TERMINADAS and D(o["executedQty"]) > 0]
    if ejecutadas and ejecutadas[-1]["side"] == "BUY":
        orden = ejecutadas[-1]
        print(f"Tu última orden de BTC ejecutada es una compra del "
              f"{fecha(orden['time'])[:10]} por {orden['executedQty']} BTC.")
        if input("¿Es la compra de un ciclo que sigue abierto? (s/N): ").strip().lower() \
                in ("s", "si", "sí"):
            vigiladas.append(orden["orderId"])
    registro["pendientes"] = [{"id_orden": i, "libro": None} for i in sorted(vigiladas)]
    registro["ultimo_order_id"] = ordenes[-1]["orderId"] if ordenes else 0
    guardar(registro)


def con_reintentos(accion, *argumentos):
    while True:
        try:
            return accion(*argumentos)
        except ErrorTemporal as error:
            print(f"  Aviso: {error}. Reintento en {error.espera} s.")
            time.sleep(error.espera)


def conectar():
    key, secret = leer_claves()
    if not key or not secret:
        raise ErrorFatal(f"Falta la API key. Pega BINANCE_API_KEY y BINANCE_API_SECRET "
                         f"en {ARCHIVO_ENV}")
    api = Binance(key, secret)
    con_reintentos(api.sincronizar)
    con_reintentos(api.revisar_permisos)
    return api


def vigilar():
    api = conectar()
    candado = bloquear()    # se libera al terminar el programa
    registro = cargar()
    activo = ciclo_activo(registro)
    if activo and es_estimado(activo):
        raise ErrorFatal(f"El ciclo {activo['id']} se abrió con «ciclo.py abrir». "
                         "Ciérralo con «ciclo.py cerrar» antes de usar vigilar.")
    libro = Libro(api)
    libro.start()
    if registro["ultimo_order_id"] is None:
        con_reintentos(primer_uso, api, registro)

    # Pone al día lo ocurrido mientras el programa estaba apagado.
    con_reintentos(revisar, api, registro, libro)
    activo = ciclo_activo(registro)
    if activo and activo["estado"] == "BTC_VENDIDO":
        print(f"El ciclo {activo['id']} ya tiene compra y venta de BTC. "
              "Cuando vendas los USDT, ejecuta: ./ciclo.py cerrar")
        return
    if not libro.lista.wait(30):
        print("Aviso: todavía no recibo el bid/ask. Espera antes de enviar la orden.")
        libro.lista.wait()
    lectura = libro.lecturas[-1]
    print(f"\nBid {D(lectura['bid']):,.2f} / ask {D(lectura['ask']):,.2f}")
    print(f"LISTO. Ya puedes enviar tu {'VENTA' if activo else 'COMPRA'} de BTC en Binance.")
    print("Ctrl+C para salir; lo registrado se conserva.")
    while not con_reintentos(revisar, api, registro, libro):
        time.sleep(CADA_ORDENES)
    print(f"\nGuardado en {ARCHIVO_CICLOS}")
    candado.close()


def probar():
    publica = Binance()
    con_reintentos(publica.sincronizar)
    lectura = con_reintentos(publica.libro)
    print(f"Conexión: bien. Bid {D(lectura['bid']):,.2f} / ask {D(lectura['ask']):,.2f}")
    print(f"Reloj: {abs(publica.desfase)} ms de diferencia con Binance (se corrige solo)")
    api = conectar()
    print("API key: bien, solo lectura")
    print("Historial de órdenes: bien" if con_reintentos(api.ordenes, None, 1)
          else "Historial de órdenes: bien, todavía sin órdenes de BTC/USDT")


def estado():
    registro = cargar()
    if not registro["ciclos"]:
        print("Todavía no hay ciclos guardados.")
    for ciclo in registro["ciclos"]:
        marca = " (estimado)" if es_estimado(ciclo) else ""
        print(f"\nCiclo {ciclo['id']}: {ciclo['estado']}{marca}")
        for datos in (ciclo["compra_btc"], ciclo["venta_btc"]):
            if datos:
                print(f"  {datos['fecha_ejecucion_utc']}")
                mostrar_orden(datos)
        if ciclo.get("resultado"):
            print(f"  Resultado: {D(ciclo['resultado']['profit']):+,.2f} MXN "
                  f"({D(ciclo['resultado']['round_trip']):+.2f}%)")
    if registro["pendientes"]:
        print(f"\nÓrdenes pendientes o en espera: {len(registro['pendientes'])}")
    if registro["fuera_de_ciclo"]:
        print(f"\nÓrdenes fuera de ciclo: {len(registro['fuera_de_ciclo'])}")


def main():
    analizador = argparse.ArgumentParser(
        description="Vigila tus órdenes de BTC/USDT y registra el ciclo. Solo lee.")
    grupo = analizador.add_mutually_exclusive_group()
    grupo.add_argument("--probar", action="store_true",
                       help="comprueba la conexión y la API key, sin registrar nada")
    grupo.add_argument("--estado", action="store_true", help="muestra los ciclos guardados")
    opciones = analizador.parse_args()
    try:
        (probar if opciones.probar else estado if opciones.estado else vigilar)()
    except ErrorFatal as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    except (KeyboardInterrupt, EOFError):
        print("\nDetenido. Lo registrado se conserva.")
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())

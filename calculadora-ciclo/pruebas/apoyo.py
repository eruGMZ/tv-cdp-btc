"""Binance falso y utilidades comunes. Nada de esto toca tus datos ni tu .env."""
import contextlib
import hashlib
import hmac
import io
import json
import os
import sys
import tempfile
import threading
import time
import unittest
import urllib.parse
from decimal import Decimal as D
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import ciclo  # noqa: E402
import vigilar  # noqa: E402

KEY, SECRET = "key-de-prueba", "secret-de-prueba"
OCHO = D("0.00000001")


class BinanceFalso:
    """Servidor local que valida firmas y lleva los saldos de la cuenta."""

    def __init__(self):
        self.adelanto = 90_000      # su reloj va 90 s por delante del local
        self.permisos = {"enableReading": True}
        self.fallos = []            # códigos HTTP con los que fallar
        self.reiniciar()
        falso = self

        class Peticion(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_GET(self):
                codigo, cuerpo = falso.responder(self.path, self.headers)
                datos = json.dumps(cuerpo).encode()
                self.send_response(codigo)
                self.send_header("Content-Length", str(len(datos)))
                if codigo == 429:
                    self.send_header("Retry-After", "7")
                self.end_headers()
                self.wfile.write(datos)

        self.servidor = ThreadingHTTPServer(("127.0.0.1", 0), Peticion)
        self.url = f"http://127.0.0.1:{self.servidor.server_port}"
        threading.Thread(target=self.servidor.serve_forever, daemon=True).start()

    def apagar(self):
        self.servidor.shutdown()
        self.servidor.server_close()

    def reiniciar(self):
        self.ordenes = {"BTCUSDT": {}, "USDTMXN": {}}
        self.ejecuciones = {}
        self.archivadas = set()
        self.saldo = dict.fromkeys(("MXN", "USDT", "BTC", "BNB"), D(0))
        self.siguiente = 100

    def ahora(self):
        return int(time.time() * 1000) + self.adelanto

    @staticmethod
    def precio_bnb(ms):
        return D(600) + D(ms // 1000 % 97) / 10

    def operar(self, par, lado, ts, partes, en_bnb=(), tasa=D("0.001"), estado="FILLED"):
        """Ejecuta una orden. partes = [(cantidad, precio)]; en_bnb = índices con BNB."""
        id_orden = self.siguiente = self.siguiente + 1
        base, cotizada = par[:-4] if par == "BTCUSDT" else "USDT", par[-4:]
        cotizada = "USDT" if par == "BTCUSDT" else "MXN"
        ejecuciones = []
        for i, (cantidad, precio) in enumerate(partes):
            cantidad, precio = D(cantidad), D(precio)
            importe = cantidad * precio
            signo = 1 if lado == "BUY" else -1
            self.saldo[base] += signo * cantidad
            self.saldo[cotizada] -= signo * importe
            if i in en_bnb:
                activo = "BNB"
                en_usdt = importe if par == "BTCUSDT" else cantidad
                comision = en_usdt * D("0.00075") / self.precio_bnb(ts)
            elif lado == "BUY":
                activo, comision = base, cantidad * tasa
            else:
                activo, comision = cotizada, importe * tasa
            comision = comision.quantize(OCHO)
            self.saldo[activo] -= comision
            ejecuciones.append({
                "qty": str(cantidad), "price": str(precio), "quoteQty": str(importe),
                "commission": str(comision), "commissionAsset": activo, "time": ts})
        self.ejecuciones[par, id_orden] = ejecuciones
        self.ordenes[par][id_orden] = {
            "symbol": par, "orderId": id_orden, "side": lado, "type": "MARKET",
            "status": estado, "time": ts, "updateTime": ts, "workingTime": ts,
            "executedQty": str(sum((D(e["qty"]) for e in ejecuciones), D(0)))}
        return id_orden

    def responder(self, ruta, cabeceras):
        partes = urllib.parse.urlsplit(ruta)
        q = dict(urllib.parse.parse_qsl(partes.query))
        ruta = partes.path
        if ruta.endswith("/time"):
            return 200, {"serverTime": self.ahora()}
        if ruta.endswith("/bookTicker"):
            return 200, {"symbol": "BTCUSDT", "bidPrice": "100.00", "askPrice": "100.01"}
        if ruta.endswith("/klines"):
            t = int(q["startTime"])
            p = str(self.precio_bnb(t))
            return 200, [[t, p, p, p, p]]
        # A partir de aquí todo va firmado.
        consulta, _, firma = partes.query.rpartition("&signature=")
        buena = hmac.new(SECRET.encode(), consulta.encode(), hashlib.sha256).hexdigest()
        if firma != buena or cabeceras["X-MBX-APIKEY"] != KEY:
            return 400, {"code": -1022, "msg": "firma"}
        if abs(int(q["timestamp"]) - self.ahora()) > 5000:
            return 400, {"code": -1021, "msg": "reloj"}
        if self.fallos:
            return self.fallos.pop(0), {}
        if ruta.endswith("/apiRestrictions"):
            return 200, self.permisos
        ordenes = self.ordenes[q["symbol"]]
        if ruta.endswith("/allOrders"):
            lista = sorted(ordenes.values(), key=lambda o: o["orderId"])
            if "orderId" in q:
                lista = [o for o in lista if o["orderId"] >= int(q["orderId"])]
                return 200, lista[:int(q["limit"])]
            return 200, lista[-int(q["limit"]):]
        id_orden = int(q["orderId"])
        if ruta.endswith("/order"):
            if id_orden in self.archivadas:
                return 400, {"code": -2026, "msg": "Order was archived."}
            if id_orden not in ordenes:
                return 400, {"code": -2013, "msg": "Order does not exist."}
            return 200, ordenes[id_orden]
        return 200, self.ejecuciones.get((q["symbol"], id_orden), [])


class LibroFalso:
    def __init__(self, libro=None):
        self.libro = libro

    def buscar(self, _):
        return self.libro


class Caso(unittest.TestCase):
    """Cada prueba usa una carpeta temporal y claves falsas."""

    def setUp(self):
        carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        base = Path(carpeta.name)
        self.falso = BinanceFalso()
        self.addCleanup(self.falso.apagar)
        for parche in (
                mock.patch.object(vigilar, "ARCHIVO_CICLOS", base / "datos" / "ciclos.json"),
                mock.patch.object(vigilar, "ARCHIVO_ENV", base / ".env"),
                mock.patch.object(vigilar, "URL", self.falso.url),
                mock.patch.dict(os.environ, BINANCE_API_KEY=KEY, BINANCE_API_SECRET=SECRET)):
            parche.start()
            self.addCleanup(parche.stop)

    def registro(self):
        return json.loads(vigilar.ARCHIVO_CICLOS.read_text(encoding="utf-8"))

    def contenido(self):
        ruta = vigilar.ARCHIVO_CICLOS
        return ruta.read_text(encoding="utf-8") if ruta.exists() else None

    def ejecutar(self, *argumentos):
        """Ejecuta ciclo.py y devuelve (código de salida, todo lo que imprimió)."""
        salida = io.StringIO()
        with mock.patch.object(sys, "argv", ["ciclo.py", *map(str, argumentos)]), \
                contextlib.redirect_stdout(salida), contextlib.redirect_stderr(salida):
            try:
                codigo = ciclo.main()
            except SystemExit as fin:
                codigo = fin.code
        return codigo, salida.getvalue()

    def bien(self, *argumentos):
        codigo, salida = self.ejecutar(*argumentos)
        self.assertEqual(codigo, 0, salida)
        return salida

    def rechaza(self, texto, *argumentos):
        """El comando falla, lo explica y no cambia el registro."""
        antes = self.contenido()
        codigo, salida = self.ejecutar(*argumentos)
        self.assertNotEqual(codigo, 0, salida)
        self.assertIn(texto, salida)
        self.assertEqual(antes, self.contenido())

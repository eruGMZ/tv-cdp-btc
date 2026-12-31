"""Registro de las órdenes de BTC con vigilar.py."""
import contextlib
import io
import threading
import time
import unittest
from decimal import Decimal as D
from unittest import mock

from apoyo import Caso, LibroFalso, vigilar

LIBRO = {"bid": "95000", "ask": "95050", "ms_antes_de_la_orden": 80}


class Vigilar(Caso):
    def setUp(self):
        super().setUp()
        self.api = vigilar.conectar()
        vigilar.ARCHIVO_CICLOS.parent.mkdir()
        self.reg = vigilar.cargar()
        self.reg["ultimo_order_id"] = 0

    def vuelta(self, libro=LIBRO):
        with contextlib.redirect_stdout(io.StringIO()) as salida:
            esperada = vigilar.revisar(self.api, self.reg, LibroFalso(libro))
        return esperada, salida.getvalue()

    def btc(self, lado, partes, **extra):
        return self.falso.operar("BTCUSDT", lado, self.falso.ahora(), partes, **extra)

    def test_orden_en_partes_y_datos_con_retraso(self):
        i = self.btc("BUY", [("0.002", 95000)], estado="PARTIALLY_FILLED")
        self.assertFalse(self.vuelta()[0])
        self.assertEqual(len(self.reg["pendientes"]), 1)
        self.falso.ordenes["BTCUSDT"][i].update(status="FILLED", executedQty="0.00315")
        self.assertFalse(self.vuelta(None)[0], "faltan ejecuciones por publicar")
        self.falso.ejecuciones["BTCUSDT", i].append(
            {"qty": "0.00115", "price": "95100", "quoteQty": "109.365",
             "commission": "0.00000115", "commissionAsset": "BTC", "time": self.falso.ahora()})
        self.assertTrue(self.vuelta(None)[0])
        compra = self.registro()["ciclos"][0]["compra_btc"]
        self.assertEqual(D(compra["importe_usdt"]), D("299.365"))
        self.assertEqual(D(compra["comisiones"]["BTC"]), D("0.00000315"))
        self.assertEqual(compra["libro"], LIBRO, "conserva el bid/ask del envío")

    def test_canceladas_y_ordenes_de_mas(self):
        self.btc("BUY", [], estado="CANCELED")
        self.assertFalse(self.vuelta()[0])
        self.btc("BUY", [("0.003", 95000)])
        self.btc("BUY", [("0.001", 95000)])
        self.btc("SELL", [("0.00299", 99000)])
        self.assertTrue(self.vuelta()[0])
        guardado = self.registro()
        self.assertEqual([c["estado"] for c in guardado["ciclos"]], ["BTC_VENDIDO"])
        self.assertEqual(len(guardado["fuera_de_ciclo"]), 1)
        self.assertEqual(guardado["pendientes"], [])
        antes = self.contenido()
        self.vuelta()
        self.assertEqual(antes, self.contenido(), "repetir no duplica")

    def test_orden_archivada_no_bloquea(self):
        i = self.btc("BUY", [], estado="NEW")
        self.vuelta()
        self.assertEqual(len(self.registro()["pendientes"]), 1)
        self.falso.archivadas.add(i)
        self.assertIn("archivada", self.vuelta()[1])
        self.assertEqual(self.registro()["pendientes"], [])
        self.btc("BUY", [("0.003", 95000)])
        self.assertTrue(self.vuelta()[0])

    def primer_uso(self, respuesta=None):
        """Sin respuesta, comprueba que no se pregunta nada."""
        self.reg["ultimo_order_id"] = None
        with mock.patch("builtins.input", return_value=respuesta) as pregunta, \
                contextlib.redirect_stdout(io.StringIO()):
            vigilar.primer_uso(self.api, self.reg)
        self.assertEqual(pregunta.called, respuesta is not None)

    def test_primer_uso_con_orden_abierta(self):
        self.btc("SELL", [("0.001", 90000)])        # historial anterior: se ignora
        i = self.btc("BUY", [], estado="NEW")
        self.primer_uso()
        self.assertFalse(self.vuelta()[0])
        j = self.btc("BUY", [("0.003", 95000)])     # la abierta se ejecuta
        self.falso.ordenes["BTCUSDT"].pop(j)
        self.falso.ejecuciones["BTCUSDT", i] = self.falso.ejecuciones.pop(("BTCUSDT", j))
        self.falso.ordenes["BTCUSDT"][i].update(status="FILLED", executedQty="0.003")
        self.assertTrue(self.vuelta()[0])
        ciclo, = self.registro()["ciclos"]
        self.assertEqual(ciclo["compra_btc"]["id_orden"], i)

    def test_primer_uso_compra_hecha_y_venta_abierta(self):
        for respuesta, ciclos in (("n", 0), ("s", 1)):
            self.falso.reiniciar()
            self.reg = vigilar.cargar()
            self.btc("BUY", [("0.003", 95000)])
            v = self.btc("SELL", [], estado="NEW")
            self.primer_uso(respuesta)
            self.vuelta()
            guardado = self.registro()
            self.assertEqual(len(guardado["ciclos"]), ciclos)
            self.assertEqual([p["id_orden"] for p in guardado["pendientes"]], [v])
            vigilar.ARCHIVO_CICLOS.unlink()

    def test_bid_ask_anterior_y_reciente(self):
        libro = vigilar.Libro(self.api)
        libro.lecturas.extend({"ts": t, "bid": str(t), "ask": str(t)} for t in (1000, 2000, 3000))
        self.assertEqual(libro.buscar(2500)["bid"], "2000")
        self.assertIsNone(libro.buscar(500))
        self.assertIsNone(libro.buscar(3000 + vigilar.MAX_DESFASE_MS + 1))

    def test_reintenta_ante_fallos(self):
        self.falso.fallos = [503, 429]
        with mock.patch.object(vigilar.time, "sleep") as espera, \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(vigilar.con_reintentos(self.api.ordenes), [])
        self.assertEqual([c.args[0] for c in espera.call_args_list], [5, 7])

    def test_key_con_permisos_de_mas_o_mala(self):
        self.falso.permisos = {"enableReading": True, "enableSpotAndMarginTrading": True}
        with self.assertRaisesRegex(vigilar.ErrorFatal, "trading Spot"):
            vigilar.conectar()
        self.falso.permisos = {"enableReading": True, "enablePortfolioMarginTrading": True}
        with self.assertRaisesRegex(vigilar.ErrorFatal, "Portfolio Margin"):
            vigilar.conectar()
        self.falso.permisos = {"enableReading": True}
        with mock.patch.dict("os.environ", BINANCE_API_SECRET="mala"), \
                self.assertRaisesRegex(vigilar.ErrorFatal, "rechazó"):
            vigilar.conectar()

    def test_programa_completo(self):
        """Hilo real: arranca, detecta la compra, empareja el bid/ask y termina."""
        errores = []

        def correr():
            try:
                vigilar.vigilar()
            except BaseException as error:  # se comprueba abajo
                errores.append(error)

        with mock.patch.object(vigilar, "CADA_LIBRO", 0.05), \
                mock.patch.object(vigilar, "CADA_ORDENES", 0.05), \
                contextlib.redirect_stdout(io.StringIO()) as salida:
            hilo = threading.Thread(target=correr, daemon=True)
            hilo.start()
            limite = time.time() + 10
            while "LISTO" not in salida.getvalue() and time.time() < limite:
                time.sleep(0.02)
            time.sleep(0.2)
            self.btc("BUY", [("0.003", 95000)])
            hilo.join(10)
        self.assertFalse(hilo.is_alive())
        self.assertEqual(errores, [])
        libro = self.registro()["ciclos"][0]["compra_btc"]["libro"]
        self.assertLess(libro["ms_antes_de_la_orden"], 1000)
        self.assertEqual(vigilar.ARCHIVO_CICLOS.stat().st_mode & 0o777, 0o600)


if __name__ == "__main__":
    unittest.main()

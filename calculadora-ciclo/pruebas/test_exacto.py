"""Cierre exacto: el resultado se compara con los saldos del Binance falso."""
import contextlib
import csv
import io
import random
import unittest
from decimal import Decimal as D
from unittest import mock

from apoyo import Caso, LibroFalso, ciclo, vigilar

HORA = 3_600_000
LIBRO = {"bid": "95000", "ask": "95050", "ms_antes_de_la_orden": 80}


class Exacto(Caso):
    def setUp(self):
        super().setUp()
        self.t = 1_800_000_000_000      # enero de 2027

    def operar(self, par, lado, *partes, **extra):
        self.t += HORA
        return self.falso.operar(par, lado, self.t, partes, **extra)

    def vigilar(self, libro=LIBRO):
        """Una vuelta de vigilar.py: registra lo que haya nuevo."""
        with contextlib.redirect_stdout(io.StringIO()):
            api = vigilar.conectar()
            with vigilar.bloquear():
                registro = vigilar.cargar()
                registro["ultimo_order_id"] = registro["ultimo_order_id"] or 0
                vigilar.revisar(api, registro, LibroFalso(libro))

    def hasta_vender_btc(self):
        self.operar("USDTMXN", "BUY", (300, 20))
        self.operar("BTCUSDT", "BUY", ("0.00315", "95051.20"))
        self.operar("BTCUSDT", "SELL", ("0.00314", "100698.80"))
        self.vigilar()

    def ultimo(self):
        return {k: D(v) for k, v in self.registro()["ciclos"][-1]["resultado"].items()}

    def test_ejemplo_del_documento(self):
        self.hasta_vender_btc()
        self.operar("USDTMXN", "SELL", (316, 20))
        salida = self.bien("cerrar")
        self.assertIn("+313.68", salida)
        self.assertNotIn("~  ", salida, "con todo capturado no hay estimaciones")
        self.assertEqual(self.ultimo()["profit"], self.falso.saldo["MXN"])
        antes = self.contenido()
        self.rechaza("ningún ciclo", "cerrar")
        self.assertEqual(antes, self.contenido())
        with open(vigilar.ARCHIVO_CICLOS.with_suffix(".csv"), encoding="utf-8") as archivo:
            fila, = csv.DictReader(archivo)
        self.assertEqual((fila["modo"], fila["estado"], D(fila["monto_mxn"])),
                         ("exacto", "CERRADO", 6000))

    def test_coincide_con_los_saldos(self):
        """Ciclos al azar: partes, y comisión normal, en BNB o mezclada en una orden."""
        azar = random.Random(3)
        for _ in range(60):
            self.falso.reiniciar()
            vigilar.ARCHIVO_CICLOS.unlink(missing_ok=True)
            costo_bnb = D(0)
            bnb_usdt = []       # BNB de cada orden, en USDT

            def orden(par, lado, total, precio, paso, tc):
                nonlocal costo_bnb
                primera = (total / 3 // paso) * paso
                partes = [(primera, precio), (total - primera, precio + D("0.01"))]
                en_bnb = azar.choice([(), (0,), (0, 1)])
                antes = self.falso.saldo["BNB"]
                self.operar(par, lado, *partes, en_bnb=en_bnb)
                en_usdt = (antes - self.falso.saldo["BNB"]) * self.falso.precio_bnb(self.t)
                costo_bnb += en_usdt * tc
                bnb_usdt.append(en_usdt)

            def medio(total, precio):
                primera = total / 3 // 1
                return (primera * precio + (total - primera) * (precio + D("0.01"))) / total

            usdt = D(azar.randint(50, 5000))
            entra, sale = (D(azar.randint(17000, 22000)) / 1000 for _ in range(2))
            compra, vende = (D(azar.randint(3000000, 20000000)) / 100 for _ in range(2))
            tc_entrada = medio(usdt, entra)
            orden("USDTMXN", "BUY", usdt, entra, D(1), tc_entrada)
            usdt_antes = self.falso.saldo["USDT"]
            btc = ciclo.al_paso(self.falso.saldo["USDT"] / (compra + D("0.01")), ciclo.PASO_BTC)
            orden("BTCUSDT", "BUY", btc, compra, ciclo.PASO_BTC, tc_entrada)
            # El tipo de cambio de salida depende de cuánto se venda; se aplica después.
            entrada_bnb, costo_bnb = costo_bnb, D(0)
            vendible = ciclo.al_paso(self.falso.saldo["BTC"], ciclo.PASO_BTC)
            orden("BTCUSDT", "SELL", vendible, vende, ciclo.PASO_BTC, D(1))
            usdt_despues = self.falso.saldo["USDT"]
            final = ciclo.al_paso(self.falso.saldo["USDT"], D(1))
            orden("USDTMXN", "SELL", final, sale, D(1), D(1))
            total_bnb = entrada_bnb + costo_bnb * medio(final, sale)

            self.vigilar(azar.choice([None, LIBRO]))
            self.bien("cerrar")
            r = self.ultimo()
            self.assertAlmostEqual(r["profit"], self.falso.saldo["MXN"] - total_bnb, 10)
            self.assertAlmostEqual(r["sobrante_btc"], self.falso.saldo["BTC"], 15)
            self.assertAlmostEqual(r["sobrante_usdt"], self.falso.saldo["USDT"], 15)
            ganado = (usdt_despues - usdt_antes - bnb_usdt[1] - bnb_usdt[2]
                      + self.falso.saldo["BTC"] * r["avg_fill_sell"])
            self.assertAlmostEqual(r["pnl_neto"], ganado, 12)
            self.assertAlmostEqual(r["pnl_neto"], r["pnl_vs_mid"] - r["spread_cost"]
                                   - r["slippage_cost"] - r["fees_totales"], 12)

    def test_sin_bid_ask_se_marca_estimado(self):
        self.operar("USDTMXN", "BUY", (300, 20))
        self.operar("BTCUSDT", "BUY", ("0.00315", "95051.20"))
        self.vigilar()
        self.operar("BTCUSDT", "SELL", ("0.00314", "100698.80"))
        self.vigilar(None)      # venta hecha con vigilar apagado
        self.operar("USDTMXN", "SELL", (316, 20))
        lineas = self.bien("cerrar").splitlines()
        marcada = {li.split("  ")[1].strip(): "~" in li for li in lineas if li.startswith("  ")}
        self.assertTrue(marcada["Bid"])
        self.assertFalse(marcada["Ask"])
        self.assertFalse(marcada["GANANCIA REAL"])

    def test_todavia_no_se_puede_cerrar(self):
        self.operar("USDTMXN", "BUY", (300, 20))
        self.operar("BTCUSDT", "BUY", ("0.00315", "95051.20"))
        self.vigilar()
        self.rechaza("aún no tiene la venta de BTC", "cerrar")
        self.operar("BTCUSDT", "SELL", ("0.00314", "100698.80"))
        self.vigilar()
        self.rechaza("faltan por vender 316.17 USDT", "cerrar")
        self.rechaza("Ejecuta solo", "cerrar", "--btc", "0.00314")
        i = self.operar("USDTMXN", "SELL", (100, 20), estado="PARTIALLY_FILLED")
        self.rechaza("sigue en curso", "cerrar")
        self.falso.ordenes["USDTMXN"][i]["status"] = "CANCELED"     # ejecutó 100 y se canceló
        self.rechaza("faltan por vender 216.17 USDT", "cerrar")
        self.operar("USDTMXN", "SELL", estado="CANCELED")
        self.operar("USDTMXN", "SELL", (216, 21))
        self.bien("cerrar")
        self.assertEqual(self.ultimo()["profit"], self.falso.saldo["MXN"])

    def test_no_elige_a_ciegas(self):
        a = self.operar("USDTMXN", "BUY", (150, 20))
        b = self.operar("USDTMXN", "BUY", (150, 21))
        self.operar("BTCUSDT", "BUY", ("0.00315", 95000))
        self.operar("BTCUSDT", "SELL", ("0.00314", 100000))
        self.vigilar()
        c = self.operar("USDTMXN", "SELL", (900, 20))
        self.rechaza("no cubre", "cerrar")
        self.rechaza("no es una compra", "cerrar", "--usdt-compra", c)
        self.rechaza("Order does not exist", "cerrar", "--usdt-compra", 9999)
        self.rechaza("el ciclo solo tenía", "cerrar", "--usdt-compra", a, b)
        self.assertIn("sobrante negativo",
                      self.bien("cerrar", "--usdt-compra", a, b, "--usdt-venta", c))
        self.assertEqual(self.ultimo()["monto_mxn"], 6150)

    def test_sin_compra_de_usdt(self):
        self.operar("BTCUSDT", "BUY", ("0.00315", 95000))
        self.operar("BTCUSDT", "SELL", ("0.00314", 100000))
        self.vigilar()
        self.rechaza("Convert", "cerrar")

    def test_segundo_ciclo_no_reutiliza_ordenes(self):
        self.hasta_vender_btc()
        self.operar("USDTMXN", "SELL", (316, 20))
        self.bien("cerrar")
        primero = self.falso.saldo["MXN"]
        usadas = self.registro()["ciclos"][0]["compras_usdt"][0]["id_orden"]
        self.operar("BTCUSDT", "BUY", ("0.00315", 95000))
        self.operar("BTCUSDT", "SELL", ("0.00314", 100000))
        self.vigilar()
        self.rechaza("no encuentro la compra", "cerrar")
        self.rechaza("ya pertenece", "cerrar", "--usdt-compra", usadas)
        self.assertGreater(primero, 0)

    def test_dos_ciclos_seguidos(self):
        for _ in range(2):
            antes = self.falso.saldo["MXN"]
            self.hasta_vender_btc()
            self.operar("USDTMXN", "SELL", (316, 20))
            self.bien("cerrar")
            self.assertEqual(self.ultimo()["profit"], self.falso.saldo["MXN"] - antes)
        self.assertEqual([c["id"] for c in self.registro()["ciclos"]], [1, 2])

    def test_operar_antes_de_cerrar_no_pierde_el_ciclo(self):
        self.hasta_vender_btc()
        self.operar("USDTMXN", "SELL", (316, 20))
        primero = self.falso.saldo["MXN"]
        self.hasta_vender_btc()     # segundo ciclo, con el primero sin cerrar
        self.vigilar(None)          # repetir no cambia nada
        self.operar("USDTMXN", "SELL", (316, 21))
        registro = self.registro()
        self.assertEqual([c["estado"] for c in registro["ciclos"]], ["BTC_VENDIDO"])
        self.assertEqual((len(registro["pendientes"]), registro["fuera_de_ciclo"]), (2, []))
        self.assertIn("ejecuta ./vigilar.py", self.bien("cerrar"))
        self.assertEqual(self.ultimo()["profit"], primero)
        self.vigilar(None)
        registro = self.registro()
        self.assertEqual([c["estado"] for c in registro["ciclos"]], ["CERRADO", "BTC_VENDIDO"])
        self.assertEqual(registro["ciclos"][1]["compra_btc"]["libro"], LIBRO)
        self.assertEqual((registro["pendientes"], registro["fuera_de_ciclo"]), ([], []))
        self.assertNotIn("pendientes", self.bien("cerrar"))
        self.assertEqual(self.ultimo()["profit"], self.falso.saldo["MXN"] - primero)

    def test_corte_de_red_durante_el_cierre(self):
        self.hasta_vender_btc()
        self.operar("USDTMXN", "SELL", (316, 20))
        self.falso.fallos = [503, 503]
        with mock.patch.object(vigilar.time, "sleep"):
            self.assertIn("+313.68", self.bien("cerrar"))


if __name__ == "__main__":
    unittest.main()

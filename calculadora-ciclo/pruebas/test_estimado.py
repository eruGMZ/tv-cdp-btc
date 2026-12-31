"""Calculadora de pruebas, comandos «abrir» y «cerrar», y CSV."""
import contextlib
import csv
import io
import random
import unittest
from decimal import Decimal as D
from unittest import mock

from apoyo import Caso, ciclo, vigilar


class Estimado(Caso):
    def setUp(self):
        super().setUp()
        self.libros = {}
        parche = mock.patch.object(ciclo, "precios_actuales", lambda: dict(self.libros))
        parche.start()
        self.addCleanup(parche.stop)

    def poner(self, btc_bid, btc_ask, usdt_bid, usdt_ask):
        self.libros = {"BTCUSDT": {"bid": str(btc_bid), "ask": str(btc_ask)},
                       "USDTMXN": {"bid": str(usdt_bid), "ask": str(usdt_ask)}}

    def calculadora(self, *respuestas):
        it = iter(map(str, respuestas))
        with mock.patch("builtins.input", lambda _="": next(it)), \
                mock.patch.object(ciclo, "precio_usdt_mxn", lambda: (None, None)), \
                contextlib.redirect_stdout(io.StringIO()):
            d = ciclo.pedir_datos(ciclo.Entrada())
        return {**d, **ciclo.calcular(d)}

    def test_ejemplo_del_documento(self):
        r = self.calculadora(6000, 20, "95051.20", "100698.80", 20, "n", "n", "s",
                             95000, 95050, 100700, 100753)
        for clave, decimales, valor in (
                ("profit", 2, "313.68"), ("round_trip", 2, "5.23"), ("pnl_neto", 3, "17.157"),
                ("fees_totales", 3, "0.633"), ("costo_mxn", 2, "29.45"),
                ("sobrante_btc", 8, "0.00000685"), ("sobrante_usdt", 3, "0.167")):
            self.assertEqual(round(r[clave], decimales), D(valor), clave)

    def test_el_desglose_siempre_cuadra(self):
        azar = random.Random(1)
        for i in range(500):
            r = self.calculadora(
                azar.randint(500, 200000), f"{azar.uniform(16, 22):.3f}",
                f"{azar.uniform(3e4, 2e5):.2f}", f"{azar.uniform(3e4, 2e5):.2f}",
                f"{azar.uniform(16, 22):.3f}", "s" if i % 2 else "n", "n", "n")
            suma = r["pnl_vs_mid"] - r["spread_cost"] - r["slippage_cost"] - r["fees_totales"]
            self.assertAlmostEqual(r["pnl_neto"], suma, 15)
            self.assertTrue(0 <= r["sobrante_btc"] < ciclo.PASO_BTC)
            self.assertTrue(0 <= r["sobrante_usdt"] < ciclo.PASO_USDT)

    def test_comandos_igual_que_calculadora(self):
        azar = random.Random(2)
        for i in range(60):
            bnb = i % 2
            pesos = azar.randint(1000, 200000)
            usdt_bid, btc_bid = D(azar.randint(17000, 22000)) / 1000, D(azar.randint(3000000, 9900000)) / 100
            usdt_ask, btc_ask = usdt_bid + D("0.011"), btc_bid + D("0.01")
            venta, salida = D(azar.randint(3000000, 9900000)) / 100, D(azar.randint(17000, 22000)) / 1000
            queda = 1 if bnb else D("0.999")
            btc = ciclo.al_paso(ciclo.al_paso(pesos / usdt_ask, D(1)) * queda / btc_ask, ciclo.PASO_BTC)
            vendible = ciclo.al_paso(btc * queda, ciclo.PASO_BTC)
            vigilar.ARCHIVO_CICLOS.unlink(missing_ok=True)
            self.poner(btc_bid, btc_ask, usdt_bid, usdt_ask)
            aviso = self.bien("abrir", "--mxn", pesos, "--btc", btc, *(["--bnb"] if bnb else []))
            self.assertIn(f"cerrar --btc {vendible}", aviso)
            self.poner(venta, venta + D("0.01"), salida, salida + D("0.011"))
            self.bien("cerrar", "--btc", vendible)
            guardado = self.registro()["ciclos"][0]["resultado"]
            esperado = self.calculadora(pesos, usdt_ask, btc_ask, venta, salida,
                                        "s" if bnb else "n", "n", "s",
                                        btc_bid, btc_ask, venta, venta + D("0.01"))
            for clave, valor in esperado.items():
                if clave != "bnb":
                    self.assertAlmostEqual(D(guardado[clave]), valor, 12, clave)

    def test_errores_no_cambian_nada(self):
        self.poner(95000, 95050, "19.99", 20)
        self.rechaza("ningún ciclo", "cerrar", "--btc", "0.003")
        self.rechaza("Revisa", "abrir", "--mxn", 6000, "--btc", "0.0315")
        self.rechaza("no es una cantidad válida", "abrir", "--mxn", 6000, "--btc", "0.003155")
        self.rechaza("punto decimal", "abrir", "--mxn", "20,5", "--btc", "1")
        self.bien("abrir", "--mxn", 6000, "--btc", "0.00315")
        self.rechaza("sigue sin cerrar", "abrir", "--mxn", 6000, "--btc", "0.00315")
        self.rechaza("como máximo", "cerrar", "--btc", "0.00315")
        self.rechaza("indica cuánto BTC", "cerrar")
        self.rechaza("solo para ciclos exactos", "cerrar", "--btc", "0.003", "--usdt-venta", 5)
        with vigilar.bloquear():
            self.rechaza("Otro programa", "cerrar", "--btc", "0.00314")

    def test_sin_internet_con_precios_escritos(self):
        def caido():
            raise vigilar.ErrorFatal("no pude obtener los precios")
        with mock.patch.object(ciclo, "precios_actuales", caido):
            self.rechaza("no pude", "abrir", "--mxn", 6000, "--btc", "0.00315")
            self.bien("abrir", "--mxn", 6000, "--btc", "0.00315",
                      "--precio-btc", "95051.20", "--precio-usdt", 20)
            salida = self.bien("cerrar", "--btc", "0.00314",
                               "--precio-btc", "100698.80", "--precio-usdt", 20)
        self.assertIn("+313.68", salida)
        with open(vigilar.ARCHIVO_CICLOS.with_suffix(".csv"), encoding="utf-8") as archivo:
            fila, = csv.DictReader(archivo)
        self.assertEqual((fila["modo"], fila["estado"]), ("estimado", "CERRADO"))
        self.assertEqual(round(D(fila["profit"]), 2), D("313.68"))

    def test_vigilar_no_toca_un_ciclo_estimado(self):
        self.poner(95000, 95050, "19.99", 20)
        self.bien("abrir", "--mxn", 6000, "--btc", "0.00315")
        antes = self.contenido()
        with self.assertRaisesRegex(vigilar.ErrorFatal, "ciclo.py abrir"):
            vigilar.vigilar()
        self.assertEqual(antes, self.contenido())


if __name__ == "__main__":
    unittest.main()

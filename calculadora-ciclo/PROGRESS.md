# Progreso: registro de ciclos BTC

Actualizado: 2026-12-31

## Objetivo

Registrar cada ciclo **MXN → USDT → BTC → USDT → MXN** en Binance Spot sin teclear precios, y obtener la ganancia real en MXN.

**Se da por bueno cuando** un ciclo real, registrado de principio a fin con la API key, da el mismo `profit` que el historial de Binance (±0.01 MXN).

## Estado: construido por completo, falta probarlo con una cuenta real

| Parte | Estado |
|---|---|
| Calculadora de pruebas (`ciclo.py`) | Hecha y probada |
| Precio USDT/MXN en vivo | Hecho y probado con Binance |
| Registro estimado (`ciclo.py abrir` y `cerrar`) | Hecho y probado con precios reales |
| Exportación a CSV | Hecha y probada |
| Registro exacto de las órdenes de BTC (`vigilar.py`) | Hecho; probado solo con un Binance simulado |
| API key de solo lectura | Pendiente: la consigue el usuario |
| Cierre exacto con las órdenes de USDT/MXN (`ciclo.py cerrar`) | Hecho; probado solo con un Binance simulado |
| Pruebas automáticas (`pruebas/`) | Hechas: 25, todas pasan |
| Ensayo del flujo completo con cuenta simulada | Hecho el 2026-12-31: el `profit` coincide con el saldo |
| Ciclo real de principio a fin | Sin hacer |

## Ensayo del 2026-12-31

Se ejecutaron `vigilar.py` y `ciclo.py` como procesos reales, en una copia aislada y contra un Binance simulado. Los precios de partida eran los reales de ese día; las subidas y bajadas, inventadas. No se envió ninguna orden ni se usó una API key.

| Caso | Resultado |
|---|---|
| Flujo correcto: 300 USDT, BTC +5 % | +252.46 MXN (+4.20 %), igual al cambio de saldo en MXN |
| Pérdida (BTC −4 %), con todas las comisiones en BNB | −259.96 MXN, con 17.66 MXN de comisiones en BNB incluidas |
| Comprar BTC antes del primer `vigilar.py` | Pregunta; con «s» lo recupera y el `profit` es correcto |
| Vender BTC con `vigilar.py` cerrado | Se recupera al abrirlo; se estima el bid/ask y el `profit` no cambia |
| `cerrar` antes de tiempo o con USDT sin vender | Se detiene y explica qué falta |
| Vender los USDT en dos órdenes | Las suma y cierra bien |
| Vender el BTC en dos órdenes | **El ciclo se atasca** (ver limitaciones en [HANDOFF.md](HANDOFF.md)) |
| `abrir` y después `vigilar.py` | `vigilar.py` no arranca hasta cerrar el ciclo estimado |
| `./ciclo.py` sin comando, con precios reales | Calcula y no guarda nada |

## Requisitos del objetivo

| Requisito | Estado |
|---|---|
| No teclear precios | Cumplido. Solo se piden a mano si no hay internet |
| Guardar bid y ask de los dos pares al abrir y al cerrar | Cumplido en modo estimado. `vigilar.py` solo captura BTC/USDT |
| Calcular con los precios del momento de la operación | Estimado: los del momento del comando. Exacto: los precios ejecutados |
| Sin preguntas | Cumplido en `abrir` y `cerrar`. `vigilar.py` puede hacer una pregunta la primera vez |
| Tolerancia a cortes de internet | Cumplido. `vigilar.py` reintenta y conserva las lecturas mientras siga abierto |
| Conservar `--estado` y tener CSV | Cumplido |
| Sin WebSocket | Cumplido |
| Sin API key | Solo es posible en modo estimado; el resultado exacto la necesita |
| Lectura cada 0.25 s | No aplicado: se decidió dejarla en 1 s hasta ver datos reales |
| `profit` igual al real, ±0.01 MXN | Cumplido con saldos simulados. **Falta confirmarlo con un ciclo real** |

## Lo que falta, en orden

- [x] **1. Construir el cierre exacto.**
- [x] **2. Guardar las pruebas en el proyecto.**
- [ ] **3. Conseguir la API key** de solo lectura y pegarla en `.env`.
- [ ] **4. Comprobarla** con `./vigilar.py --probar`.
- [ ] **5. Hacer un ciclo real pequeño.** El tramo de pesos exige órdenes de al menos 150 MXN; conviene usar unos 300 para tener margen.
- [ ] **6. Comparar** el `profit` con el historial de Binance (±0.01 MXN).
- [ ] **7. Confirmar la comisión real**, sobre todo la de USDT/MXN, y ajustar los supuestos de `ciclo.py`.

- [ ] **8. Construir el servicio automático** descrito en [SERVICIO.md](SERVICIO.md). Aplazado por decisión del usuario: solo después de que los datos del ciclo real coincidan (paso 6) y con su visto bueno.

Los pasos 3 a 7 dependen de la key del usuario.

## Ciclo real, paso a paso

1. Comprar USDT con pesos, en una orden Spot (no con Convert).
2. Ejecutar `./vigilar.py`, esperar a que diga **LISTO** y comprar BTC. El programa termina solo al registrar la compra.
3. Al vender: ejecutar `./vigilar.py` otra vez, esperar **LISTO** y vender todo el BTC.
4. Vender los USDT por pesos, en una orden Spot.
5. Ejecutar `./ciclo.py cerrar`.

En el primer ciclo, después de comprar y de vender BTC, ejecutar `./vigilar.py --estado` y comparar precio, cantidad y comisión con Binance. Si algo no coincide, no ejecutar `cerrar`. Al terminar, guardar una copia de `datos/ciclos.json`.

## Opcional, después

- Capturar también el bid/ask de USDT/MXN en el modo exacto. No cambia el `profit`; esas columnas del CSV quedan vacías.
- Datos fiscales de la sección 6 del documento de diseño.
- Dashboard.

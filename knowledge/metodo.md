# Método — cómo analizamos

Última revisión: 2026-12-21

## Principios

1. **Datos antes que narrativa.** Leer precio y velas del gráfico antes de razonar sobre la hipótesis previa. La hipótesis se contrasta contra los datos, nunca al revés (ver E-001).
2. **Solo lectura.** Estado, OHLCV, valores de estudios, captura. Sin dibujar, guardar, alertas ni Pine. Al terminar, dejar la temporalidad como estaba.
3. **Nada inventado.** Si un dato no se pudo leer (p. ej. la tabla del indicador protegido), se dice y no se rellena.
4. **Relativo, no absoluto.** Volumen y tamaño de vela se juzgan contra el promedio y el ATR del momento, no contra cifras fijas (ver E-003).
5. **La política manda.** LONG y SHORT, cada uno con sus condiciones de SKILL.md. Un setup SHORT solo existe si cumple la señal SHORT; si no, se dice "sin señal válida" (ver E-004, superado el 2026-12-21).

## Papel de cada temporalidad (definido por el usuario, 2026-12-22)

- **4H = referencia de liquidez:** mínimos y máximos barridos o protegidos, contexto. No define la entrada ni el stop.
- **1H = operativa:** entrada, stop, objetivo, FVGs y FRVP pertenecen a 1H. Un setup de 1H se juzga con estructura y ATR de 1H.

## Preflight (antes de cualquier lectura)

- [ ] TradingView abierto con CDP (`scripts/linux/launch_tv.sh`).
- [ ] MCP de TradingView disponible (`tv_health_check` responde `cdp_connected: true`).
- [ ] Símbolo `BINANCE:BTCUSDT` y temporalidad inicial anotada para restaurarla.
- [ ] Mouse fuera del chart (la Data Window lee la vela bajo el cursor).
- [ ] Hora actual CDMX anotada: define qué vela está abierta.

## Secuencia de lectura

| # | Paso | Para qué |
|---|------|----------|
| 1 | `quote_get` | Precio real ahora. Compararlo con la narrativa recibida: si difiere en más de 0,5 ATR 1H, la narrativa está desfasada |
| 2 | 1D, OHLCV ~10 velas | Tendencia y rango mayor |
| 3 | 4H, OHLCV ~15 velas | Estructura: secuencia de máximos y mínimos; hora de cierre de la vela 4H abierta |
| 4 | 1H, OHLCV ~20 velas | Ejecución: volumen promedio, ATR, vela actual |
| 4b | 15m (opcional) | Microestructura del rebote o la caída: mínimos/máximos y volumen frente a la vela de barrida |
| 5 | `data_get_study_values` en cada TF | Indicadores (vacío si el estudio está protegido) |
| 6 | `capture_screenshot` | FRVP, POC, FVGs dibujados y tabla del indicador |
| 7 | Restaurar temporalidad | Dejar el chart como estaba |

## Cálculos estándar

- **Volumen promedio 1H:** media de las últimas 20 velas cerradas.
- **ATR 1H y 4H:** si el indicador no se puede leer, media del true range de las últimas 14 velas. Indicar que es estimado.
- **Distancia en ATR:** (nivel − precio) / ATR 1H, para decir si un nivel es alcanzable en la sesión.

## Limitaciones conocidas (compensar a mano)

- Los datos de Binance en TradingView son "Indicative data", no tiempo real.
- La skill no detecta FVGs ni rellenos parciales: revisar los gaps de 3 velas en las OHLCV.
- La skill no evalúa la liquidez por fecha: aplicar la ventana de `estrategia.md`.
- La skill no trata el POC como zona: aplicar ± 0,3 ATR 1H.
- Niveles tomados de dibujos del chart (FVG, POC) no son lecturas exactas: marcarlos como tales.

## Lectura de niveles

- **POC según la temporalidad:** el mismo FRVP puede marcar otro POC al cambiar de 1H a 4H. Anotar siempre desde qué temporalidad se leyó; no son dos perfiles.

- **POC (FRVP):** imán y pivote. Cerrado por encima pasa de techo a soporte, y viceversa. Pierde peso con cada retesteo (al tercer toque, débil).
- **FVG:** zona; se considera "rellenado" cuando el precio la cruza completa. Entrar a un FVG no es romperlo: se confirma con cierre más allá del borde opuesto.
- **Estructura 4H:** el cambio de tendencia exige superar el último máximo menor (o perder el último mínimo mayor), no solo un nivel intermedio.
- **Nodos de bajo volumen del FRVP:** el precio los cruza rápido; los de alto volumen frenan.

## Salida

Usar [plantillas/analisis.md](plantillas/analisis.md). Toda probabilidad es una estimación
y se registra en [calibracion.md](calibracion.md) para medirla después.

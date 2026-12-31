# Mejoras — backlog

Estado: `propuesta`, `en prueba`, `adoptada` (ya está en `estrategia.md` o `metodo.md`), `descartada`.
Una mejora pasa a `adoptada` tras funcionar en 2 o más análisis.

| ID | Fecha | Mejora | Motivo | Estado |
|---|---|---|---|---|
| M-001 | 2026-12-21 | Volumen de confirmación ≥ 1,2 × promedio 20 velas 1H | E-003 | en prueba |
| M-002 | 2026-12-21 | Criterio de vela de ruptura por ATR: cuerpo ≥ 0,5 ATR y cierre ≥ 0,25 ATR más allá del nivel | Pregunta 5 del análisis 2026-12-21 | en prueba |
| M-003 | 2026-12-21 | Registrar cada probabilidad dada y su resultado en `calibracion.md` | Las probabilidades hoy son estimaciones sin medición | en prueba |
| M-004 | 2026-12-21 | Encontrar una forma de leer ADX/RSI/ATR del indicador protegido (tabla visible en captura, o indicadores públicos equivalentes en el chart) | E-007 | en prueba (2026-12-22: con el estudio visible, `data tables` devuelve la tabla y la serie del indicador se lee con el método de `monitor.mjs`; valores iguales a los calculados. Leer en 4H o 1H: en 1D la tabla usa una H4 anterior) |
| M-005 | 2026-12-21 | Actualizar `references/levels.md` al inicio de cada sesión; está desde el 2026-12-14 | Niveles y referencias de EMA desfasados | propuesta |
| M-006 | 2026-12-21 | Revisar si la regla "precio > EMA200 4H" deja la estrategia sin operar durante semanas en tendencia bajista, y si se acepta así | Hoy ningún escenario LONG es válido por reglas | propuesta |
| M-007 | 2026-12-21 | Ventana de liquidez de fin de año con reglas por fecha | Resumen del día | en prueba |
| M-008 | 2026-12-21 | POC como zona ± 0,3 ATR 1H | Resumen del día, E-009 | en prueba |
| M-009 | 2026-12-21 | Detectar FVGs y rellenos parciales desde las OHLCV, en vez de depender del dibujo | Limitación de la skill | propuesta |
| M-010 | 2026-12-21 | Decidir si la lectura short discrecional se registra aparte (sin operar) o se deja de analizar | Choca con la política solo LONG | descartada (2026-12-21: el usuario habilita SHORT como política; ver M-011) |
| M-011 | 2026-12-21 | Calibrar las condiciones SHORT (hoy espejo de LONG: RSI 1H 45–70, precio < EMA200 4H, SL/T1/T2 con ATR 4H); decidir si el monitor (`scripts/monitor.*`) evalúa SHORT | Habilitación de SHORT; el espejo no está medido | propuesta |
| M-012 | 2026-12-22 | Usar la API pública de Binance como respaldo de OHLCV e indicadores cuando TradingView no tenga CDP | El 22-dic no se pudo leer el gráfico; las velas coincidieron con las del 21-dic | propuesta |
| M-013 | 2026-12-22 | Comparar stop estructural y stop de regla (1,5 × ATR 4H) en cada setup | En b del 21-dic el estructural (45.400) saltó; el de regla (~44.525) habría aguantado el mínimo 44.640. Un solo caso | propuesta |
| M-014 | 2026-12-22 | Registrar cada proyección dibujada por el usuario con su hora de trazado, y medir por separado dirección, destino, hora y puntos intermedios | La del 21-dic acertó el destino (47.023 frente a 47.093) y falló los intermedios hasta 1.346 puntos. Un solo caso | propuesta |
| M-015 | 2026-12-22 | Medir la «liquidez protegida»: mínimo 4H que barre un mínimo previo, cierra de vuelta por encima y precede a la ruptura de un máximo 4H; mientras aguante, buscar LONG en 1H, con entrada y stop de 1H (4H es solo la referencia). Anotar la tesis antes del resultado | LONG del usuario del 21-dic (mínimo 43.818 del 18-dic, ~4R). Un solo caso, contado después | propuesta |
| M-016 | 2026-12-22 | Decidir si SKILL.md se adapta a la operativa 1H del usuario: hoy filtra con ADX y EMA200 de 4H y pone SL/T1/T2 con ATR 4H (stop ~1.330 puntos, frente a los 449 del LONG del 21-dic) | El usuario opera en 1H y usa 4H solo para liquidez | propuesta |

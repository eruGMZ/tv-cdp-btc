# Calibración — probabilidades frente a resultados

Cada escenario con probabilidad se anota aquí al cerrar su análisis.
Resultado: `1` si ocurrió, `0` si no, `—` si quedó pendiente o el setup venció sin resolverse.

Con 20 o más filas, agrupar por tramo de probabilidad (20–39 %, 40–59 %, 60–79 %) y comparar
la frecuencia real con la media del tramo. Si dimos 45 % y ocurre 20 % de las veces, sobreestimamos.

| Análisis | Escenario | Prob. dada | Vence | Resultado | Nota |
|---|---|---|---|---|---|
| [2026-12-21-2134](analisis/2026-12-21-2134.md) | a) Rechazo en FVG-1 → retesteo POC 4H → rango 45.130–45.810 | 45 % | 2026-12-23 23:59 | 0 | El retesteo perdió 45.127 (cierre 44.809) |
| [2026-12-21-2134](analisis/2026-12-21-2134.md) | b) Cierre 1H > 45.811 → hacia 46.085 / 46.430 | 30 % | 2026-12-23 23:59 | 0 | Se activó primero; stop 45.400 antes de 46.085. Targets alcanzados después |
| [2026-12-21-2134](analisis/2026-12-21-2134.md) | c) Cierre 1H < 45.127 → hacia 44.682 / 44.468 | 25 % | 2026-12-23 23:59 | 1 | Parcial: llegó a 44.682, no a 44.468 |
| [2026-12-22-1501](analisis/2026-12-22-1501.md) | a) Retesteo de 46.577 que aguanta → supera 47.093 | 45 % | 2026-12-24 23:59 | 0 | b se cumplió primero |
| [2026-12-22-1501](analisis/2026-12-22-1501.md) | b) Cierre 1H > 47.215 sin retesteo | 25 % | 2026-12-24 23:59 | 1 | Cierre 48.043 en la vela 22-dic 15:00 |
| [2026-12-22-1501](analisis/2026-12-22-1501.md) | c) Cierre 1H < 45.983 (falsa ruptura) | 30 % | 2026-12-24 23:59 | 0 | b se cumplió primero |

# Prompt de análisis — plantilla

Versión condensada del prompt del 2026-12-21. El contexto (niveles, escenarios, fechas) **no** se
escribe aquí: se toma de `handoff.md` y de la bitácora vigente, para que no quede desfasado (E-011).

```
Analiza BTC/USDT en TradingView con la skill tv-cdp-btc (solo lectura) en 1D, 4H, 1H y 15m.

Antes de razonar:
- Sigue knowledge/metodo.md (preflight + secuencia de lectura).
- Toma el contexto de knowledge/handoff.md y de la bitácora que cite.
- Lee el precio primero; si la narrativa difiere > 0,5 ATR 1H, actualízala antes de responder.

Aplica:
- knowledge/estrategia.md: POC como zona ± 0,3 ATR 1H, confirmación de ruptura
  (borde exterior + vol ≥ 1,2× prom. 20 + cuerpo ≥ 0,5 ATR + cierre ≥ 0,25 ATR más allá),
  doble suelo frente a ruptura, ventana de liquidez por fecha.
- Revisa a mano gaps de 3 velas (FVGs) y su estado: sin tocar / tocado / dentro / rellenado.
- LONG y SHORT: evalúa la señal de cada lado con SKILL.md. Una lectura short fuera de las condiciones se marca como discrecional.
- Calcula R con la entrada del gatillo; no estimes a ojo.

Salida (knowledge/plantillas/analisis.md):
- Estado actual · Precio actual · Vela actual (O/H/L/precio/vol parcial con minutos)
- Nivel clave: soporte / techo / neutralizado
- ¿Señal LONG válida? ¿Señal SHORT válida? (SKILL.md) y qué condición falla en cada una
- Escenarios a/b/c con probabilidad, gatillo, stop, targets, convicción
- Fecha límite del setup y próximo dato a vigilar
- Datos no leídos o tomados del dibujo, marcados
```

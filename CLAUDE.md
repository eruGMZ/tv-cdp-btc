# tv-cdp-btc — instrucciones de sesión

Análisis técnico de BTC/USDT leyendo TradingView Desktop vía MCP. LONG y SHORT (desde 2026-12-21).
TradingView es solo lectura visual: nunca fuente de datos para SwingPilot.

## Jerarquía de lectura

Leer en este orden. Los niveles 1–3 se cargan solos al abrir la sesión.

| Nivel | Archivo | Qué es | Cuándo |
|---|---|---|---|
| 1 | `CLAUDE.md` (este) | Reglas y jerarquía | Siempre (automático) |
| 2 | `knowledge/handoff.md` | Estado actual y qué sigue | Siempre (importado abajo) |
| 3 | `knowledge/progress.md` | Historial de sesiones | Siempre (importado abajo) |
| 4 | `SKILL.md` | Reglas base de trading y secuencia MCP | Antes de usar TradingView |
| 5 | `knowledge/metodo.md`, `knowledge/estrategia.md`, `knowledge/errores.md` | Cómo analizamos, criterios, errores a evitar | Antes de cada análisis |
| 6 | `references/levels.md`, `knowledge/mejoras.md`, `knowledge/calibracion.md` | Niveles, backlog, medición | Cuando el análisis lo pida |
| 7 | `knowledge/analisis/*.md` | Bitácoras individuales | Solo la que se cite o se vaya a cerrar |

Si un archivo de nivel inferior contradice a uno superior, manda el superior
(excepto `handoff.md`, que puede estar desfasado: el gráfico manda sobre lo que diga).

## Reglas fijas

- TradingView: solo lectura (estado, OHLCV, estudios, captura, cambiar temporalidad y restaurarla). Sin dibujar, guardar, alertas ni Pine, salvo petición explícita.
- Nunca inventar datos. Lo que no se pudo leer se dice.
- LONG y SHORT. Cada uno se valida con sus propias condiciones de `SKILL.md`; sin señal válida → sin setup. Las condiciones SHORT son un espejo de las LONG y están **en prueba** hasta el visto bueno del usuario.
- No operar, no tocar configuración, no conectar nada a SwingPilot.

## Al empezar la sesión

1. Leer el handoff (abajo). Si hay un setup vencido, cerrarlo primero (bitácora + `calibracion.md`).
2. Preflight de `knowledge/metodo.md` antes de cualquier lectura del gráfico.

## Al terminar la sesión (obligatorio si se hizo trabajo)

1. **Reescribir** `knowledge/handoff.md` completo con el estado nuevo.
2. **Añadir** una entrada al inicio de `knowledge/progress.md`.
3. Registrar errores y mejoras nuevos en sus archivos.

---

@knowledge/handoff.md

@knowledge/progress.md

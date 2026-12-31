# Handoff — estado para la próxima sesión

> Se **reescribe completo** al final de cada sesión. Solo el estado actual; la historia va en `progress.md`.

**Última actualización:** 2026-12-22 ~16:30 CDMX

## Estado del mercado (al cierre de la sesión)

- BTC/USDT ~49.016 (16:29 CDMX), máximo 49.588. La vela 1H 15:00 cerró en 48.043, sobre 47.478.
- **Estructura 1H (usuario):** canal ascendente expansivo, techo ~49.572 y base ~45.272 a las 16:00. El precio tocó el techo y retrocedió. Detalle: [analisis/2026-12-22-1629.md](analisis/2026-12-22-1629.md).
- Referencias de retroceso: HIGH del FRVP 47.442–47.478 (junto a la línea media del canal) · FVG-3 46.720–46.865 · POC 1H 46.283–46.577.
- Liquidez 4H (usuario): mínimo 43.818 del 18-dic; su LONG desde 44.918 alcanzó el objetivo 46.720 (M-015).
- **Auditoría de la noticia de Anthropic:** [analisis/2026-12-22-1649-auditoria.md](analisis/2026-12-22-1649-auditoria.md). Techo del canal tocado, no roto. BOS en 1H; 4H pendiente del cierre de las 18:00 (47.478 / 48.745); 1D sigue bajista bajo 51.100.
- Sin señal de SKILL.md: ADX 4H 12,6 en la última vela cerrada y fuera de 07–11.

## Setup abierto

- Ninguno. El análisis de las 15:01 se cerró con el escenario b cumplido.
- **Ventana de liquidez:** 22–23 dic confirmación 1H; 24–25 riesgo alto; desde el 26 solo 4H; 30–31 no operar.

## Entorno

- TradingView corre con CDP en el puerto 9222 (relanzado el 2026-12-22 16:28 con `./scripts/linux/launch_tv.sh`).
- El MCP no está registrado en Claude Code, pero su CLI funciona sin registrarlo: desde `/home/erick/tradingview-mcp`, `node src/cli/index.js <status|state|quote|ohlcv|timeframe|data|draw list|screenshot>`.
- El indicador BTC Paper H4 Trend (kCkqSi) está visible y se lee con `data tables` en 4H o 1H. Si sale vacío, comprobar que no esté oculto (E-014).
- Velas de Binance y de TradingView verificadas como idénticas en 1D, 4H y 1H.

## Próximos pasos

1. Revisar el cierre 4H del 22-dic 18:00.
2. Vigilar la reacción en el techo del canal. Abrir TradingView siempre con el script: si se abre normal, queda sin CDP.
3. Redibujar el FRVP: el del 47.478 → 44.468 ya cumplió su regla de cambio.
4. Aprobar o ajustar las condiciones SHORT (M-011) y decidir si `scripts/monitor.*` evalúa SHORT.
5. Decidir si la API de Binance queda como respaldo (M-012).
6. Setup short discrecional del 21-dic en POC 1H: el precio cruzó la zona y superó su stop (46.950); la duda del TP3 ya no aplica.

## Decisiones vigentes del usuario

- Knowledge base solo de conocimiento, sin código (2026-12-21).
- **2026-12-21:** el proyecto acepta LONG y SHORT. Condiciones SHORT = espejo de LONG, **en prueba** (SKILL.md, M-011). Sustituye la regla "solo LONG" y la lectura short "discrecional".
- No se opera ni se conecta nada a SwingPilot (sin cambios).
- Criterios de volumen relativo y vela de ruptura por ATR están **en prueba**, no adoptados.
- **2026-12-22:** 1H es la temporalidad operativa (entradas, stops, FVGs y FRVP); 4H es solo referencia de liquidez (`metodo.md`). SKILL.md sigue con filtros 4H hasta decidir M-016.

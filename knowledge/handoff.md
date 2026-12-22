# Handoff — estado para la próxima sesión

> Se **reescribe completo** al final de cada sesión. Solo el estado actual; la historia va en `progress.md`.

**Última actualización:** 2026-12-21 ~21:45 CDMX

## Estado del mercado (al cierre de la sesión)

- BTC/USDT 45.656 (21:34 CDMX), dentro de FVG-1 (45.484–45.811).
- POC 4H (45.127) roto como techo por la vela 1H de 20:00 (cierre 45.475, vol 1.290). Faltaba confirmar con el cierre 4H de las 22:00 (> 45.175).
- Estructura 4H sigue bajista: hace falta superar 45.983 para cambiarla.
- Sin señal LONG válida según SKILL.md (precio muy debajo de la EMA200 4H).
- SHORT habilitado (2026-12-21): cumple precio < EMA200 4H, pero ADX 4H ≈ 12,9 < 25 y la ventana 07–11 no aplica a esta hora → sin señal SHORT válida tampoco (datos del 14-dic en `levels.md`, releer).

## Setup abierto

- **Análisis:** [analisis/2026-12-21-2134.md](analisis/2026-12-21-2134.md)
- **Lectura del día y mapa de niveles (FRVP 47.478 → 44.468):** [analisis/2026-12-21-dia.md](analisis/2026-12-21-dia.md)
- **Niveles que mandan:** FVG-1 45.484–45.811 (precio dentro) · POC 4H 45.127–45.175 · POC 1H 46.318–46.542 · FVG-2 46.507–46.587 · FVG-3 46.720–46.825 · FVG-4 44.354–44.682.
- **Escenarios:** a) rechazo en FVG-1 y rango 45.130–45.810 (45 %) · b) cierre > 45.811 hacia 46.085/46.430 (30 %) · c) cierre < 45.127 hacia 44.682/44.468 (25 %).
- **Vence:** 2026-12-23 23:59 CDMX, o antes si supera 45.983 o pierde 44.468.
- **Ventana de liquidez:** 22–23 dic confirmación 1H; desde el 26 solo 4H; 30–31 no operar (`estrategia.md`).
- **Acción al vencer:** leer las velas 1H del 22 y 23-dic, llenar la sección 5 de la bitácora y las filas de `calibracion.md`.

## Entorno

- TradingView se lanza con `./scripts/linux/launch_tv.sh` (CDP en puerto 9222).
- El MCP de TradingView está en `/home/erick/tradingview-mcp/src/server.js` pero **no está registrado** en Claude Code: sus herramientas no aparecen en la sesión.
- La sesión del 2026-12-21 lo usó con un cliente temporal fuera del repo, que pudo haberse borrado.
- El indicador BTC Paper H4 Trend (kCkqSi) está protegido: `data_get_study_values` devuelve vacío y su tabla no salió en la captura.

## Próximos pasos

1. Registrar el MCP: `claude mcp add` apuntando a `server.js` (decisión del usuario).
2. Cerrar el análisis del 21-dic cuando venza.
3. Actualizar `references/levels.md` (desde el 14-dic) — M-005.
4. Resolver la lectura del indicador protegido — M-004.
5. Decidir el TP3 del setup short (44.682 o 44.900–44.965).
6. Aprobar o ajustar las condiciones SHORT espejo (M-011) y decidir si `scripts/monitor.*` evalúa SHORT (no se tocó código).

## Decisiones vigentes del usuario

- Knowledge base solo de conocimiento, sin código (2026-12-21).
- **2026-12-21:** el proyecto acepta LONG y SHORT. Condiciones SHORT = espejo de LONG, **en prueba** (SKILL.md, M-011). Sustituye la regla "solo LONG" y la lectura short "discrecional".
- No se opera ni se conecta nada a SwingPilot (sin cambios).
- Criterios de volumen relativo y vela de ruptura por ATR están **en prueba**, no adoptados.

---
name: tv-cdp-btc
description: Análisis técnico de BTC en TradingView Desktop vía MCP. LONG y SHORT. Indicador BTC Paper H4 Trend como fuente de verdad.
metadata:
  type: skill
  updated: 2026-12-14
---

# TradingView BTC — Skill

## Archivos

```
tv-cdp-btc/
├── CLAUDE.md                 ← jerarquía de lectura (se carga solo)
├── SKILL.md                  ← este archivo
├── .env.example              ← plantilla de variables (copiar a .env)
├── scripts/
│   ├── monitor.mjs           ← monitoreo automático, Windows y Linux
│   ├── monitor.py            ← versión anterior, solo Windows
│   ├── windows/
│   │   ├── launch_tv.ps1     ← lanzar TradingView con CDP
│   │   └── reset_tv.ps1      ← kill + relaunch (quita popups)
│   └── linux/
│       ├── launch_tv.sh      ← lanzar TradingView con CDP
│       └── reset_tv.sh       ← kill + relaunch (quita popups)
├── templates/
│   └── pine_btc_paper_h4_trend.pine ← código del indicador (único script en TV)
├── references/
│   └── levels.md             ← niveles estructurales (actualizar cada sesión)
└── knowledge/                ← base de conocimiento: método, criterios, errores,
                                mejoras, calibración y bitácora de análisis
```

> **Sesión nueva:** `CLAUDE.md` carga solo `knowledge/handoff.md` y `knowledge/progress.md`.
> **Antes de cada análisis:** leer `knowledge/metodo.md`, las reglas activas de
> `knowledge/errores.md` y `knowledge/estrategia.md`. **Después:** registrar la bitácora
> en `knowledge/analisis/` con `knowledge/plantillas/analisis.md`. Ver `knowledge/README.md`.

---

## Inicio rápido

Copiar `.env.example` a `.env` y llenar `TV_MCP_SERVER`.

**Windows**

```powershell
# 1. Lanzar TradingView
.\scripts\windows\launch_tv.ps1

# 2. Verificar conexión MCP
# En Claude Code: tv_health_check

# 3. Monitoreo automático
node scripts\monitor.mjs
```

**Linux**

```bash
# 1. Lanzar TradingView (debe estar cerrado)
./scripts/linux/launch_tv.sh

# 2. Verificar conexión MCP
# En Claude Code: tv_health_check

# 3. Monitoreo automático
node scripts/monitor.mjs
```

---

## Workflow de análisis (secuencia MCP)

```
1. chart_get_state            → confirmar símbolo y entity IDs
2. quote_get                  → precio actual
3. chart_set_timeframe("D")   → diario
4. data_get_ohlcv(count=30, summary=true)
5. data_get_study_values      → RSI/ADX/EMA/BB en 1D
6. chart_set_timeframe("240") → 4H
7. data_get_ohlcv(count=50, summary=true)
8. data_get_study_values      → RSI/ADX/EMA/BB en 4H
9. chart_set_timeframe("60")  → 1H (ejecución)
10. data_get_ohlcv(count=30, summary=true)
11. data_get_study_values     → RSI/ADX/EMA/BB en 1H
12. capture_screenshot        → leer tabla del indicador
```

---

> **Ojo:** `data_get_study_values` lee la Data Window, es decir, la vela que esté bajo el cursor.
> Antes de un análisis manual, sacar el mouse del chart. `monitor.mjs` no tiene este problema:
> lee la última vela directo de la serie del indicador.

---

## Indicador principal — BTC Paper H4 Trend (entity_id: kCkqSi)

Indicador protegido activo en chart. Expone vía `data_get_study_values`:

| Campo | Valor referencia dic-2026 |
|-------|--------------------------|
| EMA 20 (1H) | 47,050 |
| EMA 50 (1H) | 47,361 |
| EMA 100 (1H) | 47,538 |
| EMA 200 (1H) | 48,333 |
| BB Superior (1H) | 47,746 |
| BB Inferior (1H) | 46,396 |
| ADX 14 (1H) | 21.56 |
| RSI 14 (1H) | 39.71 |
| ATR 14 (1H) | 381.77 |

La tabla visual del chart también muestra (vía `capture_screenshot`):
- `Señal LONG` → SÍ / NO
- `ADX14 > 25` → valor actual
- `ATR14 H4` → para calcular stops
- `Distancia stop (2 ATR)` → referencia
- `Ventana 07-11 CDMX` → DENTRO / FUERA

---

## Reglas de Trading — LONG y SHORT

**Política:** se analizan ambos lados. Sin señal válida de ninguno → sin orden. El indicador solo muestra `Señal LONG`; la señal SHORT se evalúa a mano con las condiciones de abajo.

### Condiciones (todas deben cumplirse)

| # | Condición | Fuente |
|---|-----------|--------|
| 1 | ADX 4H > 25 | `data_get_study_values` en 4H |
| 2 | Precio > EMA200 en 4H | tabla del indicador |
| 3 | RSI 1H entre 30–55 | `data_get_study_values` en 1H |
| 4 | Horario CDMX 07:00–11:00 | hora del sistema |
| 5 | R:R en T1 ≥ 1 (con T1 arriba del precio) | cálculo del monitor |

### Cálculo de niveles (con ATR_4H del indicador)

```
Stop Loss = entrada - (1.5 × ATR_4H)
Target 1  = entrada + (1.5 × ATR_4H)   → R:R 1:1
Target 2  = entrada + (2.5 × ATR_4H)   → R:R 1:1.67
```

Ejemplo con ATR_4H = $840: SL = entrada − $1,260 / T1 = entrada + $1,260 / T2 = entrada + $2,100

### Señal SHORT — espejo de LONG (en prueba, 2026-12-21)

| # | Condición | Fuente |
|---|-----------|--------|
| 1 | ADX 4H > 25 | `data_get_study_values` en 4H |
| 2 | Precio < EMA200 en 4H | tabla del indicador |
| 3 | RSI 1H entre 45–70 | `data_get_study_values` en 1H |
| 4 | Horario CDMX 07:00–11:00 | hora del sistema |
| 5 | R:R en T1 ≥ 1 (con T1 debajo del precio) | cálculo |

```
Stop Loss = entrada + (1.5 × ATR_4H)
Target 1  = entrada - (1.5 × ATR_4H)   → R:R 1:1
Target 2  = entrada - (2.5 × ATR_4H)   → R:R 1:1.67
```

Los rangos RSI 45–70 y el resto son el espejo directo de LONG, no están calibrados: pendientes de aprobación del usuario (M-011).

### Dibujar niveles en chart

```
ts = unix timestamp actual
draw_shape(shape="horizontal_line", point={"time": ts, "price": ENTRADA},
  overrides='{"linecolor":"#00FF88","linewidth":2,"linestyle":1,"text":"LONG $X"}')
draw_shape(shape="horizontal_line", point={"time": ts, "price": SL},
  overrides='{"linecolor":"#FF0000","linewidth":2,"text":"SL $X"}')
draw_shape(shape="horizontal_line", point={"time": ts, "price": T1},
  overrides='{"linecolor":"#00CCFF","linewidth":2,"text":"T1 $X"}')
draw_shape(shape="horizontal_line", point={"time": ts, "price": T2},
  overrides='{"linecolor":"#AAFFCC","linewidth":2,"text":"T2 $X"}')
```

---

## Reset (popup de upgrade / app colgada)

```powershell
# Windows
.\scripts\windows\reset_tv.ps1
```

```bash
# Linux
./scripts/linux/reset_tv.sh
```

**Conserva:** layout, indicadores, símbolo, timeframe (guardados en nube TV)
**Pierde:** drawings de sesión sin guardar, Pine Scripts inyectados sin `pine_save`

**En monitoreo automático:**
- El layout se guarda (Ctrl+S vía CDP) cada 2 min. El layout debe tener nombre en TradingView.
- Con señal: guardar → reset → dibujar el paper nuevo → guardar. Si falla el primer guardado, no se resetea.
- Si una llamada MCP falla 2 veces seguidas → intentar guardar y ejecutar reset automático.
- Nunca usar `draw_clear`: los dibujos son el historial de papers.

---

## Troubleshooting

| Error | Causa | Solución |
|-------|-------|----------|
| `tv_health_check` falla | TV no tiene CDP activo | `scripts/windows/launch_tv.ps1` o `scripts/linux/launch_tv.sh` |
| `pine_set_source` falla | Pine Editor cerrado | `ui_open_panel pine-editor open` primero |
| `pine_smart_compile` severity 4 | `ta.lowest` dentro de `if barstate.islast` | Mover fuera del bloque if |
| `chart_manage_indicator` falla | Nombre corto ("RSI") | Nombre completo ("Relative Strength Index") |
| Indicador cifrado → blob en inputs | Protegido | Usar `capture_screenshot` para leer tabla visual |
| Popup upgrade bloquea todo | Plan Básico | `scripts/windows/reset_tv.ps1` o `scripts/linux/reset_tv.sh` |
| `Invoke-CommandInDesktopPackage` falla 0x800704C7 | Bug MSIX | Usar Shell.Application COM (ver scripts/windows/launch_tv.ps1) |

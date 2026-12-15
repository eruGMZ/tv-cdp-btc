---
name: tv-cdp-btc
description: Análisis técnico de BTC en TradingView Desktop vía MCP. Solo LONG. Indicador BTC Paper H4 Trend como fuente de verdad.
metadata:
  type: skill
  updated: 2026-12-14
---

# TradingView BTC — Skill

## Archivos

```
tv-cdp-btc/
├── SKILL.md                  ← este archivo
├── scripts/
│   ├── monitor.py            ← monitoreo automático (Claude API + MCP)
│   ├── launch_tv.ps1         ← lanzar TradingView con CDP
│   └── reset_tv.ps1          ← kill + relaunch (quita popups)
├── templates/
│   └── pine_rsi_bb.pine      ← Pine Script backup (RSI + BB)
└── references/
    └── levels.md             ← niveles estructurales (actualizar cada sesión)
```

---

## Inicio rápido

```powershell
# 1. Lanzar TradingView
.\scripts\launch_tv.ps1

# 2. Verificar conexión MCP
# En Claude Code: tv_health_check

# 3. Monitoreo automático
python scripts\monitor.py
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
- `Ventana 06-10 CDMX` → DENTRO / FUERA

---

## Reglas de Trading — Solo LONG

**Política:** No se opera short. Sin señal → sin orden.

### Condiciones (todas deben cumplirse)

| # | Condición | Fuente |
|---|-----------|--------|
| 1 | ADX 4H > 25 | `data_get_study_values` en 4H |
| 2 | Precio > EMA200 en 4H | tabla del indicador |
| 3 | RSI 1H entre 30–55 | `data_get_study_values` en 1H |
| 4 | Horario CDMX 06:00–10:00 | hora del sistema |

### Cálculo de niveles (con ATR_4H del indicador)

```
Stop Loss = entrada - (1.5 × ATR_4H)
Target 1  = entrada + (1.5 × ATR_4H)   → R:R 1:1
Target 2  = entrada + (2.5 × ATR_4H)   → R:R 1:1.67
```

Ejemplo con ATR_4H = $840: SL = entrada − $1,260 / T1 = entrada + $1,260 / T2 = entrada + $2,100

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
.\scripts\reset_tv.ps1
```

**Conserva:** layout, indicadores, símbolo, timeframe (guardados en nube TV)
**Pierde:** drawings de sesión sin guardar, Pine Scripts inyectados sin `pine_save`

**En monitoreo automático:** si una llamada MCP falla 2 veces seguidas → ejecutar reset automático.

---

## Troubleshooting

| Error | Causa | Solución |
|-------|-------|----------|
| `tv_health_check` falla | TV no tiene CDP activo | `.\scripts\launch_tv.ps1` |
| `pine_set_source` falla | Pine Editor cerrado | `ui_open_panel pine-editor open` primero |
| `pine_smart_compile` severity 4 | `ta.lowest` dentro de `if barstate.islast` | Mover fuera del bloque if |
| `chart_manage_indicator` falla | Nombre corto ("RSI") | Nombre completo ("Relative Strength Index") |
| Indicador cifrado → blob en inputs | Protegido | Usar `capture_screenshot` para leer tabla visual |
| Popup upgrade bloquea todo | Plan Básico | `.\scripts\reset_tv.ps1` |
| `Invoke-CommandInDesktopPackage` falla 0x800704C7 | Bug MSIX | Usar Shell.Application COM (ver launch_tv.ps1) |

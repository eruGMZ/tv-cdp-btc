# Progress — historial de sesiones

> Entrada nueva **al inicio**. Máximo 10 entradas aquí; las más viejas se mueven a
> `progress-archivo.md` para no cargar contexto de más (este archivo se importa en cada sesión).
> Cada entrada: qué se hizo, qué se decidió, qué quedó pendiente. Breve.

## 2026-12-22 — Contraste con el 21-dic y cierre del análisis

- **Hecho:** análisis del 21-dic cerrado (venció al superar 45.983): b activó y tocó stop, c cumplió su primer target, a falló. Nueva bitácora `2026-12-22-1501.md`; `levels.md` actualizado.
- **Mercado:** la vela 14:00 subió de 45.443 a 47.093 con ~3,9 × el volumen promedio. Sin señal LONG ni SHORT.
- **Entorno:** primera lectura con la API pública de Binance; después el usuario cerró TradingView, se relanzó con CDP y se verificó: velas idénticas en 1D, 4H y 1H.
- **Hallazgo:** el indicador salía vacío porque estaba oculto; el usuario lo activó y su tabla confirma los cálculos (ADX 4H 12,55, Señal LONG NO).
- **Añadido:** E-012 a E-015, M-012 a M-016; comparación de la proyección del usuario en la bitácora.
- **Canal 1H del usuario:** medido en `2026-12-22-1629.md`; el análisis de las 15:01 se cerró con b cumplido.
- **Auditoría:** expansión de BTC frente a las notas de Anthropic (`2026-12-22-1649-auditoria.md`): catalizador plausible, causalidad no demostrada.
- **Decidido (usuario):** 1H es la operativa y 4H solo la referencia de liquidez.
- **Pendiente:** decidir M-016; confirmar el cierre 4H de las 18:00; redibujar el FRVP.

## 2026-12-21 — Habilitar SHORT

- **Hecho:** el proyecto pasa de "solo LONG" a LONG y SHORT en `CLAUDE.md`, `SKILL.md` (sección SHORT espejo), `metodo.md`, `estrategia.md`, `prompt-analisis.md`, `README.md`.
- **Decidido:** condiciones SHORT = espejo de LONG (precio < EMA200 4H, RSI 1H 45–70, SL/T1/T2 invertidos), en prueba. M-010 descartada; nueva M-011.
- **No tocado:** `scripts/monitor.*` (solo evalúa LONG), `references/levels.md`, bitácoras cerradas (la del 21-dic conserva su texto "solo LONG").
- **Pendiente:** aprobar/ajustar las condiciones SHORT; decidir si el monitor evalúa SHORT.

## 2026-12-21 — Condensado de la lectura del día

- **Hecho:** el resumen del día (usuario + otro agente) se contrastó con el OHLCV leído y se guardó en `analisis/2026-12-21-dia.md` con marcas de verificación.
- **Corregido:** máximos 4H mezclados con mínimos (E-008), zona del POC 1H mal centrada (E-009), múltiplos R (E-010), estados desfasados (E-011).
- **Añadido:** lectura de FRVP/POC/FVG y ventana de liquidez de fin de año en `estrategia.md`; limitaciones de la skill y paso 15m en `metodo.md`; `plantillas/prompt-analisis.md`; mejoras M-007–M-010.
- **Pendiente:** elegir TP3 del short discrecional; decidir M-010.

## 2026-12-21 — Análisis 21:34 y creación de la knowledge base

- **Hecho:** análisis BTC 1D/4H/1H vía MCP (solo lectura). La narrativa de las 21:00 estaba desfasada: el precio ya había roto el POC 4H y entrado en FVG-1.
- **Creado:** `knowledge/` (método, estrategia, errores E-001–E-007, mejoras M-001–M-006, calibración, plantilla, bitácora), `CLAUDE.md` con jerarquía de lectura, `handoff.md` y este archivo.
- **Decidido:** criterios de volumen ≥ 1,2 × promedio y vela de ruptura por ATR quedan en prueba.
- **Pendiente:** registrar el MCP de TradingView; cerrar el análisis el 23-dic; actualizar `levels.md`.

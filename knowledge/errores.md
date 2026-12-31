# Errores — registro y reglas que los evitan

Cada error lleva la regla que lo previene. Las reglas activas se revisan antes de cada análisis.

Tipo: `datos` (dato mal leído o desfasado), `criterio` (umbral o regla débil),
`política` (contra las reglas base), `proceso` (paso omitido), `entorno` (herramientas).

| ID | Fecha | Tipo | Error | Causa | Regla preventiva | Estado |
|---|---|---|---|---|---|---|
| E-001 | 2026-12-21 | datos | La actualización de las 21:00 describía el precio en 45.000–45.100 "rebotando en curva"; el gráfico estaba en 45.656 y la vela 20:00 ya había roto el POC 4H | Narrativa escrita sin releer el precio | Paso 1 de `metodo.md`: `quote_get` antes de razonar; si difiere > 0,5 ATR 1H de la narrativa, rehacer el contexto | activa |
| E-002 | 2026-12-21 | datos | Volumen de la vela 16:00 anotado como 454; cerró en 487. Se esperaba que la de 17:00 tuviera menos y tuvo 633 | Volumen leído con la vela aún abierta | Solo citar volumen de velas cerradas; marcar el de la vela abierta como "parcial" con minutos transcurridos | activa |
| E-003 | 2026-12-21 | criterio | Umbral de volumen fijo (> 500) para confirmar ruptura, cuando el promedio del día era ~1.000 | Cifra absoluta sin contexto | Volumen siempre relativo al promedio de 20 velas (ver `estrategia.md`) | activa |
| E-004 | 2026-12-21 | política | Se planteó un "setup short alternativo" en FVG-1 | Olvido de la política solo LONG | Escenarios bajistas solo como gestión de riesgo, sin entrada | superada 2026-12-21 (SHORT habilitado; ver SKILL.md) |
| E-005 | 2026-12-21 | criterio | FVG-1 (45.484–45.811) "descartado para hoy"; el precio entró en él 5 horas después | Se juzgó alcance por la velocidad de las velas lentas, no por el ATR (FVG-1 estaba a ~1 ATR 1H) | Descartar un nivel solo si está a > 2 ATR 1H o si hay un nivel de alto volumen en medio | activa |
| E-006 | 2026-12-21 | entorno | Al empezar, el MCP de TradingView no estaba cargado y TradingView no estaba abierto | Sin preflight | Checklist de preflight en `metodo.md` | activa |
| E-007 | 2026-12-21 | proceso | La tabla del indicador protegido no salió en la captura; ADX/RSI/señal no se pudieron leer | Estudio protegido + tabla no visible | Si la tabla no se ve, decirlo y no afirmar que hay o no señal; ver M-004 | activa |
| E-008 | 2026-12-21 | datos | El resumen del día listaba "máximos descendentes 4H" incluyendo 44.673 y 44.468, que son mínimos | Mezcla de swing highs y lows en una sola serie | Listar máximos y mínimos por separado, cada uno con su vela | activa |
| E-009 | 2026-12-21 | datos | POC 1H dado como 46.430 y como zona 46.350–46.620, que no está centrada en 46.430 | Zona escrita a ojo | Zona del POC = línea ± 0,3 ATR 1H, calculada | activa |
| E-010 | 2026-12-21 | criterio | Múltiplos R de los setups short (1,1/2,2/3,1R y 1,1/1,7/2,2R) no coincidían con entrada y stop declarados | R calculado con otra entrada o a ojo | Calcular R = (target − entrada) / (entrada − stop) con la entrada del gatillo | activa |
| E-011 | 2026-12-21 | datos | El resumen compilado a las 21:34 mantenía estados ya superados ("FVG-1 borde inferior tocado", rango 44.850–45.130) | Documento armado por partes a lo largo del día | Antes de cerrar un resumen, actualizar cada estado contra la última vela | activa |
| E-012 | 2026-12-22 | criterio | Los escenarios a, b y c del 21-dic no eran excluyentes: b y c se activaron con dos horas de diferencia y el resultado quedó ambiguo | Se definieron por gatillo, sin decir cuál cuenta ni cuándo se dan por cumplidos | Cada escenario lleva condición de cumplimiento medible y cuenta el primero que se cumpla | activa |
| E-013 | 2026-12-22 | criterio | El gatillo de b (cierre > 45.811) no incluía el filtro de distancia de `estrategia.md`; se activó con 44 puntos (~0,12 ATR) y falló | Criterio en prueba no trasladado al gatillo | Escribir el gatillo con el margen ya sumado (nivel ± 0,25 ATR 1H) | activa |
| E-014 | 2026-12-22 | entorno | La lectura vacía del indicador se atribuyó a que está protegido; en el gráfico está oculto (`visible: false`) y su serie tiene 0 datos | No se comprobó la visibilidad del estudio | Si un estudio sale vacío, revisar `visible` antes de concluir la causa | activa |
| E-015 | 2026-12-22 | criterio | Se cuestionó el stop de un LONG de 1H por no estar bajo el mínimo 4H de referencia (43.818) | Mezcla de la temporalidad de referencia con la de ejecución | Juzgar entrada, stop y objetivo en la temporalidad del setup (1H); 4H solo como contexto de liquidez | activa |

# Knowledge — base de conocimiento de análisis BTC

Solo conocimiento: aquí no hay código ni configuración. Sirve para que cada análisis
parta de lo aprendido en los anteriores y deje registro para el siguiente.

TradingView es solo lectura visual. Nada de esta carpeta alimenta a SwingPilot.

## Estructura

| Archivo | Qué guarda | Cuándo se toca |
|---|---|---|
| [handoff.md](handoff.md) | Estado actual y próximos pasos (se reescribe cada sesión) | Al final de cada sesión |
| [progress.md](progress.md) | Historial de sesiones, más reciente arriba | Al final de cada sesión |
| [metodo.md](metodo.md) | Nuestra forma de analizar: orden, fuentes, reglas de lectura | Cuando cambia el proceso |
| [estrategia.md](estrategia.md) | Criterios operativos derivados (volumen, ruptura, escenarios, expiración) | Cuando una mejora se aprueba |
| [errores.md](errores.md) | Errores cometidos, con causa y regla que los evita | Después de cada análisis |
| [mejoras.md](mejoras.md) | Ideas y cambios pendientes, con estado | Después de cada análisis |
| [calibracion.md](calibracion.md) | Probabilidades dadas frente a lo que pasó | Al cerrar cada análisis |
| [analisis/](analisis/) | Una bitácora por análisis | Cada análisis |
| [plantillas/](plantillas/) | Formato de salida (`analisis.md`) y prompt de análisis (`prompt-analisis.md`) | Rara vez |

Las reglas base de trading (LONG y SHORT, condiciones, cálculo de SL/T1/T2) siguen en
[../SKILL.md](../SKILL.md). Los niveles vivos siguen en
[../references/levels.md](../references/levels.md). Aquí no se duplican.

La jerarquía de lectura y el protocolo de inicio y cierre de sesión están en
[../CLAUDE.md](../CLAUDE.md), que Claude Code carga solo en cada sesión nueva.

## Ciclo de un análisis

1. **Antes:** leer `metodo.md`, las reglas activas de `errores.md` y los criterios de `estrategia.md`.
2. **Durante:** seguir `metodo.md`. Datos del gráfico primero; la narrativa previa se contrasta, no se asume.
3. **Después:** crear `analisis/AAAA-MM-DD-HHMM.md` con la plantilla, incluidas las predicciones con probabilidad.
4. **Cierre (al vencer el setup):** anotar el resultado en la bitácora y en `calibracion.md`.
   Todo fallo de proceso entra a `errores.md`; toda idea, a `mejoras.md`.
5. **Promoción:** una mejora que se confirma en 2 o más análisis pasa a `estrategia.md` o a `metodo.md`.

## Convenciones

- Horas en CDMX (UTC−6). Una vela se nombra por su hora de **apertura**: "vela 20:00" es 20:00–20:59.
- Precios con punto de miles como en el gráfico (45.127) o sin separador; nunca con coma decimal ambigua.
- Cada entrada lleva fecha absoluta. Nada de "ayer" u "hoy".
- IDs: errores `E-###`, mejoras `M-###`, análisis por fecha.

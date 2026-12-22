# knowledge/ — reglas de edición

Se carga al trabajar con archivos de esta carpeta. Complementa el `CLAUDE.md` de la raíz.

- Solo conocimiento en Markdown. Nada de código ni configuración.
- `handoff.md`: se reescribe entero. `progress.md`: se añade al inicio, máximo 10 entradas.
- `errores.md`, `mejoras.md`, `calibracion.md`: solo se añaden filas o se cambia el estado; no se borran entradas.
- IDs correlativos: siguiente error y mejora = último ID + 1.
- Bitácoras: `analisis/AAAA-MM-DD-HHMM.md` con `plantillas/analisis.md`. Una vez cerradas, no se reescriben.
- Una mejora pasa a `adoptada` (y a `estrategia.md` o `metodo.md`) solo tras funcionar en 2 o más análisis y con visto bueno del usuario.
- Fechas absolutas, horas CDMX, velas nombradas por su hora de apertura.

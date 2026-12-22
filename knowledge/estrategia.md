# Estrategia — criterios operativos derivados

Complementa las reglas base de [../SKILL.md](../SKILL.md) (LONG y SHORT; LONG: ADX 4H > 25, precio > EMA200 4H,
RSI 1H 30–55; SHORT: espejo, en prueba; ventana 07–11 CDMX, R:R ≥ 1, SL/T1/T2 con ATR 4H). Si algo de aquí choca con SKILL.md,
manda SKILL.md hasta que se actualice.

Estado: `activo` (se usa), `en prueba` (se aplica y se mide), `retirado`.

## Confirmación de ruptura de nivel (POC, FVG, borde de rango)

| Criterio | Regla | Estado | Origen |
|---|---|---|---|
| Cierre | Cierre 1H más allá del **borde exterior** de la zona, no del valor central (p. ej. 45.175, no 45.127) | en prueba | 2026-12-21 |
| Volumen | ≥ 1,2 × volumen promedio 1H de 20 velas | en prueba | 2026-12-21 (M-001) |
| Cuerpo | Cuerpo ≥ 0,5 × ATR 1H | en prueba | 2026-12-21 |
| Distancia | Cierre ≥ 0,25 × ATR 1H más allá del nivel, para filtrar barridos de mecha | en prueba | 2026-12-21 |

## Lectura de FRVP, POC y FVG

| Criterio | Regla | Estado | Origen |
|---|---|---|---|
| POC como zona | El POC es una zona de ± 0,3 ATR 1H alrededor de la línea; no esperar reacción en el precio exacto | en prueba | 2026-12-21 |
| Pausa intermedia | En una pierna con pausa (lateral, mechas, fin de semana), el POC queda en la zona media-alta: es la principal zona de rechazo de un rebote. Si la pausa fue de baja liquidez, sus mechas pesan menos | en prueba | 2026-12-21 |
| FVG de estructura anterior | Actúa como imán. Toques con volumen decreciente = agotamiento vendedor | en prueba | 2026-12-21 |
| Estados de un FVG | sin tocar → tocado (borde) → dentro → rellenado (cruzado completo). Un FVG rellenado en TF mayor pesa menos; uno rellenado ya no es zona | activo | 2026-12-21 |
| FVG como stop | Usar el FVG superior más cercano como techo para colocar el stop, no como zona de entrada | en prueba | 2026-12-21 |
| Redibujar FRVP | Cuando cambia la estructura 4H o se pierde el swing low del trazo | activo | 2026-12-21 |

## Doble suelo frente a ruptura de soporte

- **Doble suelo:** mecha que entra a la zona, cierre de vuelta por encima del borde superior de la zona, volumen ≥ al del toque anterior.
- **Ruptura:** cierre por debajo del borde inferior con volumen ≥ 1,5 × promedio y criterios de cuerpo/distancia de arriba.

Estado: en prueba (2026-12-21).

## Escenarios

- Siempre 3: continuación, rango, invalidación. Cada uno con gatillo, stop, targets, convicción y probabilidad.
- Un escenario bajista puede ser setup SHORT (gatillo, stop, targets, R) solo si la señal SHORT de SKILL.md es válida; si no, se escribe sin entrada y como gestión de riesgo. Idem para LONG en escenarios alcistas.
- Los criterios de ruptura y de zonas de arriba se aplican en espejo al SHORT (cierre bajo el borde exterior, etc.).
- Si las reglas base de SKILL.md no se cumplen, se dice explícitamente: "sin señal válida", aunque haya un escenario atractivo.
- Stops: dar el estructural (debajo del último mínimo relevante) y el de regla (1,5 × ATR 4H) cuando difieran.

## Expiración del setup

- Un setup vence a las 23:59 CDMX del segundo día después de planteado, o antes si se invalida.
- Redibujar el FRVP de inmediato si cambia la estructura 4H (nuevo máximo mayor o pérdida del mínimo del rango).

## Ventana de liquidez de fin de año (en prueba, 2026-12-21)

BTC no cierra, pero los mercados tradicionales sí: el volumen cae y aumentan las mechas sin decisión.

| Fechas | Riesgo | Regla |
|---|---|---|
| 22–23 dic | Medio | Confirmación 1H válida |
| 24–25 dic | Alto | Tamaño reducido |
| 26–29 dic | Muy alto | Solo confirmación 4H; FVGs nuevos no fiables; volumen relativo no fiable |
| 30–31 dic | Extremo | No operar |
| 2–5 ene | Normal | Liquidez regresa; redibujar FRVP si hace falta |

- Un POC pierde fiabilidad como rechazo con poco volumen.
- Spreads amplios: stop más amplio o no operar.
- FVGs formados dentro de la ventana no se usan como señal.

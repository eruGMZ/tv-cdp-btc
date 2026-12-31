# Handoff: registro de ciclos BTC

Para quien continúe este trabajo, persona o agente. El estado y la lista de pendientes están en [PROGRESS.md](PROGRESS.md).

## Contexto

- El usuario empieza a operar en 2027: BTC/USDT Spot, swing esporádico, una compra y una venta completas por ciclo.
- Quiere un sistema sencillo. Quedan fuera las ventas parciales, varios ciclos a la vez y el envío de órdenes.
- Esta carpeta es independiente del resto de `tv-cdp-btc`. No mezclar reglas ni código.
- Las fórmulas y variables están en `/home/erick/Descargas/binance_api_trade_log_calculations.md` (fuera del repo).
- Esta carpeta está en git, en la rama `calculadora-ciclo`. No hacer commit sin que el usuario lo pida.

## Reglas de operación del usuario

Son fijas. El programa solo tiene que cubrir bien este flujo:

1. Comprar solo los USDT que vaya a usar.
2. Abrir `vigilar.py` y esperar a que diga **LISTO** antes de comprar o vender BTC.
3. Usar órdenes a mercado y vender todo el BTC de una vez.
4. Vender todos los USDT y ejecutar `./ciclo.py cerrar`. Binance solo vende USDT enteros: queda un resto menor de 1 USDT.
5. No usar `abrir` con operaciones reales; ese modo es para estimar. Para estimar sin guardar nada, `./ciclo.py` sin comando.

`vigilar.py` termina al registrar cada orden: en el paso 2 hay que abrirlo una vez para comprar y otra para vender.

## Archivos

| Archivo | Función |
|---|---|
| `ciclo.py` | Calculadora de pruebas; comandos `abrir`, `cerrar` y `csv`. `calcular()` contiene las fórmulas |
| `vigilar.py` | Cliente de Binance, captura del bid/ask, registro de órdenes de BTC y manejo del JSON |
| `cierre.py` | Lee las órdenes de USDT/MXN y prepara los datos del cierre exacto |
| `pruebas/` | Pruebas automáticas, con un Binance falso en `apoyo.py` |
| `.env` | API key y secret. Ignorado por git. No mostrar su contenido |
| `datos/ciclos.json` | Registro principal. Ignorado por git; se crea con el primer uso |
| `datos/ciclos.csv` | Copia generada a partir del JSON. No editar a mano |

Solo usa la biblioteca estándar de Python (probado con 3.12, en Linux).

## Los dos modos

| | Estimado | Exacto |
|---|---|---|
| Se abre con | `ciclo.py abrir` | `vigilar.py` |
| API key | No | Sí, de solo lectura |
| Precio usado | Ask al comprar, bid al vender | El ejecutado, de `myTrades` |
| Comisión | Supuesta | La cobrada |
| Estados | `ABIERTO` → `CERRADO` | `ABIERTO` → `BTC_VENDIDO` → `CERRADO` |

Los estimados llevan `"modo": "estimado"` en el JSON; los exactos no llevan ese campo. Cada ciclo se termina en el modo en que se abrió.

## Decisiones tomadas

- **Precios de Binance, no de Bitso ni de Google.** El usuario compra en Binance y los precios difieren cerca de 0.1–0.2%.
- **Consultas REST, sin WebSocket.** El límite de uso sobra y la orden se empareja por su hora.
- **Bid/ask cada 1 s en `vigilar.py`.** Para usar 0.25 s hay que cambiar `CADA_LIBRO` y subir `MEMORIA_LIBRO` a 2400.
- **Grabar solo al comprar y al vender**, no durante las semanas que dura la posición.
- **Key de solo lectura.** `vigilar.py` rechaza las que permiten operar, transferir o retirar. Debe ser HMAC (generada por el sistema).
- **Importes con `Decimal`**, guardados como texto.

## Cómo funciona el cierre exacto

`ciclo.py cerrar`, sin más datos, sobre un ciclo en `BTC_VENDIDO`:

1. Toma la última compra de USDT anterior a la compra de BTC. Si no cubre lo gastado, se detiene y muestra las compras recientes.
2. Suma las ventas de USDT posteriores a la venta de BTC hasta completar los USDT del ciclo. Si faltan o sobran más de 2 USDT, se detiene.
3. Convierte las comisiones en BNB con el precio BNB/USDT del segundo de cada orden.
4. Calcula, guarda, pasa a `CERRADO` y actualiza el CSV.

Cuando se detiene no cambia nada. Las órdenes se pueden indicar a mano con `--usdt-compra ID [ID ...]` y `--usdt-venta ID [ID ...]`. Una orden no se puede usar en dos ciclos.

En los ciclos exactos, `fee_buy` y `fee_sell` contienen solo lo cobrado en BTC y USDT. Lo cobrado en BNB por las órdenes de BTC va en `fee_bnb_usdt`, porque una misma orden puede cobrar en dos monedas.

## Qué se puede perder si `vigilar.py` está cerrado

Solo el bid/ask de BTC, que se estima y no afecta al `profit`. Las órdenes de BTC se recuperan del historial al abrirlo, salvo en el primer uso (ver limitaciones). Los datos de USDT/MXN y el precio de BNB se leen al ejecutar `cerrar`.

## Siguiente tarea

Probar con la key real, siguiendo los pasos 3 a 7 de [PROGRESS.md](PROGRESS.md).

Después, y no antes, el servicio que registra todo el ciclo sin comandos. El plan y el flujo objetivo están en [SERVICIO.md](SERVICIO.md).

## Limitaciones conocidas

- `vigilar.py` nunca se ha ejecutado con una key real. Todo lo que depende de la cuenta se probó con un servidor simulado.
- Si `vigilar.py` ya se usó antes y después se hace un ciclo con `abrir` y `cerrar`, al volver a `vigilar.py` puede registrar esas mismas órdenes como otro ciclo, esta vez exacto.
- Los pesos cambiados con Convert no aparecen en el historial de órdenes Spot. Un ciclo exacto así no se puede cerrar y bloquea el siguiente.
- Con comisiones en BNB, `profit` depende del precio de BNB que se use para convertirlas. Puede variar algún centavo frente a otra fuente.
- En modo estimado, `abrir` y `cerrar` guardan la hora del comando, no la de la orden. No sirven como dato fiscal.
- Si compras BTC antes de cerrar el ciclo anterior, `vigilar.py` deja esa orden y las siguientes en `pendientes`. Se registran al ejecutarlo de nuevo después de `ciclo.py cerrar`.
- No hay comando para deshacer un registro equivocado.
- **Primer uso:** si se compra y se vende BTC antes de abrir `vigilar.py` por primera vez, `primer_uso()` lo trata como historial anterior y no registra el ciclo ni avisa: muestra **LISTO** para una nueva compra. Confirmado en el ensayo. Si solo se ha comprado, pregunta; Enter equivale a «no» y deja la compra fuera.
- **Venta de BTC en dos órdenes:** la primera pasa el ciclo a `BTC_VENDIDO` y la segunda va a `fuera_de_ciclo`. Al vender todos los USDT, `cerrar` se detiene porque hay más de los que tenía el ciclo. Se resuelve con `./ciclo.py cerrar --usdt-venta ID`, probado en el ensayo: el `profit` en MXN es correcto, pero `btc_vendido`, `fee_sell`, `pnl_neto` y los sobrantes quedan mal, porque solo cuentan la primera venta (marcó −156.28 USDT de sobrante con 0.85 USDT en la cuenta).

## Ensayo del flujo completo

El 2026-12-31 se probó el flujo del usuario y varios descuidos con una cuenta simulada. Los resultados están en [PROGRESS.md](PROGRESS.md).

Ese mismo día se repitió con otro guion, usando los programas reales en una copia aislada, precios de partida reales y movimientos inventados:

| Caso | Resultado |
|---|---|
| Ciclo 1: 300 USDT, BTC +5 %, comisiones normales | +253.10 MXN (+4.21 %), igual al cambio de saldo |
| Ciclo 2, seguido del anterior: BTC −4 %, comisiones en BNB | −259.43 MXN (−4.31 %), con 17.70 MXN de comisiones en BNB; igual al cambio de saldo menos esas comisiones |
| `abrir` con un ciclo exacto abierto | Lo rechaza sin cambiar el registro |
| `cerrar` antes de vender el BTC o los USDT | Se detiene y dice qué falta |
| `./ciclo.py` sin comando | Calcula y no cambia el registro |
| BTC vendido en dos órdenes, y BTC comprado y vendido antes del primer `vigilar.py` | Ver las limitaciones conocidas |

Los guiones de los dos ensayos eran temporales y no están en `pruebas/`.

## Cómo comprobar que todo sigue bien

Desde esta carpeta:

```
python3 -m unittest discover -s pruebas
```

Tardan unos 15 segundos, no usan internet y no tocan `datos/` ni `.env`. La prueba principal genera ciclos al azar y compara el resultado con los saldos de una cuenta simulada.

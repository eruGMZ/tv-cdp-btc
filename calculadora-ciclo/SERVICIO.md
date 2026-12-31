# Plan: servicio de registro automático

Decidido el 2026-12-31. **Estado: aplazado, sin construir.** No empezar hasta cumplir la condición de inicio y tener el visto bueno del usuario.

## Objetivo

El usuario solo envía sus 4 órdenes en Binance. El programa detecta cada una, la registra, cierra el ciclo y avisa con la ganancia real en MXN, sin abrir `vigilar.py` ni ejecutar `./ciclo.py cerrar`.

## Condición de inicio

1. El usuario consigue la API key de solo lectura, la pega en `.env` y `./vigilar.py --probar` sale bien.
2. Hace un ciclo real pequeño (unos 300 MXN) con el flujo manual actual, descrito en [PROGRESS.md](PROGRESS.md).
3. Se compara lo registrado con el historial de Binance:

| Dato | Dónde verlo | Debe coincidir |
|---|---|---|
| Precio medio, cantidad y comisión de las 2 órdenes de BTC | `./vigilar.py --estado` | Exacto |
| Precio, cantidad y comisión de las 2 órdenes de USDT/MXN | `compras_usdt` y `ventas_usdt` en `datos/ciclos.json` | Exacto |
| Moneda en que se cobró cada comisión | Los mismos | Exacto |
| `profit` | Salida de `cerrar` | ±0.01 MXN |

Si algo no coincide, se corrige antes de empezar el servicio.

## Flujo objetivo

| # | Acción del usuario en Binance | Qué hace el servicio | Estado | Aviso |
|---|---|---|---|---|
| 1 | Compra USDT con MXN | Guarda la orden como compra de USDT sin asignar | Aún sin ciclo | «USDT comprados: cantidad y precio» |
| 2 | Compra BTC | Guarda la orden y el bid/ask, abre el ciclo y le asigna la compra de USDT | `ABIERTO` | «Ciclo N abierto» |
| 3 | Vende todo el BTC | Guarda la orden y el bid/ask | `BTC_VENDIDO` | «BTC vendido; faltan por vender X USDT» |
| 4 | Vende los USDT por MXN | Comprueba que cubren los USDT del ciclo (±2 USDT), calcula, guarda y actualiza el CSV | `CERRADO` | «Ciclo N cerrado: ganancia en MXN y %» |

Mientras una orden siga en curso o Binance no publique todas sus ejecuciones, el servicio espera. Tras el paso 4 queda listo para el ciclo siguiente.

## Cómo detecta las órdenes

- Consulta `allOrders` de `BTCUSDT` y `USDTMXN` cada 3 s, a partir del último ID visto de cada par.
- Lee el bid/ask de BTC cada 1 s y lo conserva en memoria. Solo escribe en disco cuando hay una orden.
- Si la PC estuvo apagada o sin internet, recupera las órdenes del historial al volver. Solo se pierde el bid/ask de ese momento: se marca como estimado y no afecta al `profit`.
- Sin WebSocket: ahorraría unos segundos a cambio de manejar reconexiones, con el mismo `profit`.

## Cuándo avisa en vez de decidir

El servicio no adivina. Avisa una sola vez, no cierra el ciclo y dice qué comando ejecutar cuando:

- la última compra de USDT no cubre el BTC comprado, por ejemplo si se hizo en varias órdenes;
- se venden más USDT de los que tiene el ciclo;
- una orden de BTC no encaja en el ciclo actual;
- hay un ciclo estimado abierto;
- la API key falla o tiene permisos de más.

Que falten USDT por vender es la espera normal del paso 4, no un error.

## Almacenamiento: SQLite

Decidido el 2026-12-31: hacerlo junto con el servicio, no antes. Hasta entonces el registro principal sigue siendo `datos/ciclos.json`. Después lo sería `datos/ciclos.db`, y el CSV se generaría a partir de él. SQLite ya viene con Python.

Un trade tiene varias operaciones, normalmente 4. Pueden ser más si una venta se hace en varias órdenes.

```sql
CREATE TABLE trades (
    id           INTEGER PRIMARY KEY,
    mode         TEXT NOT NULL CHECK (mode IN ('exacto', 'estimado')),
    status       TEXT NOT NULL CHECK (status IN ('ABIERTO', 'BTC_VENDIDO', 'CERRADO')),
    opened_at    TEXT NOT NULL,         -- UTC, compra de BTC
    closed_at    TEXT,                  -- UTC, última venta de USDT
    fees_bnb_mxn TEXT,                  -- al cerrar
    profit_mxn   TEXT                   -- al cerrar
);

CREATE TABLE operations (
    id           INTEGER PRIMARY KEY,
    trade_id     INTEGER REFERENCES trades(id),     -- NULL si aún no tiene ciclo
    seq          INTEGER,               -- orden dentro del trade, sin máximo
    pair         TEXT NOT NULL CHECK (pair IN ('USDTMXN', 'BTCUSDT')),
    side         TEXT NOT NULL CHECK (side IN ('BUY', 'SELL')),
    order_id     INTEGER,               -- ID de Binance; NULL en los estimados
    order_status TEXT NOT NULL,         -- NEW, FILLED, CANCELED...
    outside      INTEGER NOT NULL DEFAULT 0,        -- 1 = no encaja en ningún ciclo
    sent_at      TEXT NOT NULL,         -- UTC
    executed_at  TEXT,                  -- UTC; NULL mientras está en curso
    price        TEXT,                  -- precio medio ejecutado, no bid ni ask
    amount       TEXT,                  -- en la moneda base: USDT o BTC
    quote_amount TEXT,                  -- en la otra moneda: MXN o USDT
    fee          TEXT,                  -- cobrada en la moneda recibida
    fee_bnb      TEXT,                  -- cobrada en BNB; una orden puede tener las dos
    bnb_usdt     TEXT,                  -- precio de BNB en ese segundo
    bid          TEXT,                  -- solo BTC; NULL si no se capturó
    ask          TEXT,
    UNIQUE (pair, order_id),            -- impide registrar una orden dos veces
    UNIQUE (trade_id, seq)
);

CREATE TABLE sync (
    pair          TEXT PRIMARY KEY,
    last_order_id INTEGER NOT NULL      -- desde dónde seguir consultando
);
```

### Reglas

- **Importes en `TEXT`**, leídos con `Decimal`. `REAL` redondea. Por eso las sumas se hacen en Python, no con `SUM()`.
- **`PRAGMA foreign_keys = ON`** en cada conexión: SQLite no lo activa solo.
- **Cada cambio, en una transacción.** Cerrar un ciclo guarda sus ventas, el resultado y el estado a la vez.
- **Las compras de USDT sin asignar** son operaciones con `trade_id` vacío. Al comprar BTC pasan al trade nuevo.

### Ganancia

```
profit_mxn = MXN de las ventas de USDT − su comisión en MXN
           − MXN de las compras de USDT
           − fees_bnb_mxn
```

Se usan los importes reales de cada orden, porque los USDT que se venden no son los mismos que se compraron. Las comisiones cobradas en USDT o BTC no se restan aparte: ya reducen lo que se puede vender después. Los demás datos del CSV se calculan con `calcular()`, como ahora.

### Ejemplo: ciclo 1 del ensayo simulado

| seq | pair | side | price | amount | quote_amount | fee |
|---|---|---|---|---|---|---|
| 1 | USDTMXN | BUY | 20.048 | 300 | 6014.40 MXN | 0.30 USDT |
| 2 | BTCUSDT | BUY | 49115.115 | 0.00610 | 299.6022 USDT | 0.00000610 BTC |
| 3 | BTCUSDT | SELL | 51570.86 | 0.00609 | 314.0665 USDT | 0.3141 USDT |
| 4 | USDTMXN | SELL | 20.044 | 313 | 6273.772 MXN | 6.2738 MXN |

6273.772 − 6.2738 − 6014.40 = **+253.10 MXN**

### Paso desde el JSON

1. Guardar una copia de `datos/ciclos.json` y no borrar el original.
2. Importar ciclos, órdenes pendientes, órdenes fuera de ciclo y el último ID de BTC/USDT.
3. Comprobar que el CSV generado desde SQLite es igual al anterior, incluido el `profit` de cada ciclo.

Dos límites de los datos antiguos: el JSON guarda el total de comisiones en BNB, no el precio de BNB de cada orden (`bnb_usdt` queda vacío), y los ciclos estimados no tienen órdenes de USDT/MXN. En ambos casos se importa el resultado ya calculado, sin recalcularlo.

## Cambios necesarios en el código

1. **Último ID por par.** `ultimo_order_id` solo cubre BTC/USDT. Pasa a la tabla `sync`.
2. **Compras de USDT sin asignar** como operaciones sin trade. Así no hace falta un estado nuevo ni ciclos sin `compra_btc`, que el código actual no admite.
3. **Candado breve.** `vigilar.py` lo retiene mientras está abierto. El servicio debe tomarlo solo al leer y escribir el registro; si no, bloquearía `ciclo.py`.
4. **Sin preguntas.** `primer_uso()` usa `input()`, y un servicio no puede contestar.
5. **Cierre reutilizable.** Separar en `cerrar_exacto()` el cálculo y el guardado de lo que se imprime, y distinguir «faltan USDT» de los errores.
6. **Avisos de escritorio** con `notify-send`; si falla, el registro continúa.
7. **Arranque automático** con un servicio de usuario de `systemd` que se reinicie si falla. Por defecto funciona con la sesión iniciada.

Mejoras que se incluyen en el mismo trabajo:

- **Venta de BTC en varias órdenes:** sumarlas todas y pasar a `BTC_VENDIDO` cuando no quede BTC vendible. Hoy la segunda va a `fuera_de_ciclo` y los datos en USDT salen mal.
- **Primer uso:** avisar si ya hay una compra y una venta de BTC recientes sin registrar. Hoy se ignoran en silencio.

`vigilar.py` y `ciclo.py cerrar` siguen disponibles como alternativa manual.

## Fuera del alcance

- Enviar órdenes. La key sigue siendo de solo lectura.
- Operaciones con Convert: no salen en `allOrders`. Binance tiene un historial aparte; añadirlo sería otra tarea.
- Varios ciclos a la vez.

## Pasos de construcción

- [ ] 1. Cumplir la condición de inicio.
- [ ] 2. Confirmar en la documentación de Binance el límite de consultas vigente y el gasto de vigilar los dos pares.
- [ ] 3. Pasar el registro a SQLite, con su importación desde el JSON, y hacer los demás cambios, con pruebas en `pruebas/`.
- [ ] 4. Ensayar con la cuenta simulada: flujo normal, comisiones en BNB, venta en varias órdenes, reinicio en cada estado, corte de red, y `cerrar` manual con el servicio activo.
- [ ] 5. Guardar una copia de `datos/ciclos.json`, importarlo a SQLite, comprobar el resultado y activar el servicio, con permiso del usuario.
- [ ] 6. Hacer un ciclo real pequeño y compararlo con Binance.

**Se da por bueno cuando** un ciclo real queda en `CERRADO` sin ejecutar ningún comando, con el mismo `profit` que el historial de Binance (±0.01 MXN) y sin órdenes duplicadas ni perdidas tras un reinicio.

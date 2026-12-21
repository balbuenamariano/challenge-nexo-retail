# Challenge Data Engineer - Nexo Retail

Pipeline en Python que carga las ventas, devoluciones, precios, costos y objetivos de Nexo Retail
(carga histórica + carga incremental de enero 2026), convierte los importes de USD a moneda local,
aparta los registros con problemas de calidad (sin perderlos) y deja un modelo analítico en SQLite
listo para consultar desde una herramienta de BI.

## Requisitos
- Python 3.10 o superior
- Conexión a internet la primera vez (tipos de cambio de la API Frankfurter). Después se usa la copia
  guardada en `referencia/tasas_cambio.json`.

## Datos
Los CSV son datos de la empresa y **no están en el repositorio**. Hay que copiarlos así:

```
historico/            Costos.csv  Devoluciones.csv  Objetivos.csv  Precios.csv  Ventas.csv
incremental_2026-01/  Costos.csv  Devoluciones.csv  Precios.csv    Ventas.csv
```

## Cómo correrlo desde cero
Instalación (una sola vez):

```
py -m pip install -r requirements.txt
```

Ejecución (un solo comando):

```
py main.py
```

(En Linux o Mac: `python3` en lugar de `py`.)

Al terminar imprime un resumen con filas leídas, cargadas y apartadas por archivo, los motivos de los
apartados y las respuestas de las 6 consultas de control. Devuelve código 0 si todo salió bien y 1 si
algún paso falló.

Se puede correr todas las veces que haga falta: el resultado es siempre el mismo (no duplica filas).

## Cómo correr los tests
```
py -m pytest
```
Usan datos mínimos inventados en una carpeta temporal, no necesitan los CSV reales ni internet.

## Qué se genera
| Ruta | Contenido |
|---|---|
| `salida/nexo_retail.db` | Base SQLite con el modelo analítico (tablas y vista `v_ventas_bi`) |
| `salida/resultados_consultas.txt` | Respuestas de las 6 consultas de control |
| `logs/pipeline.log` | Registro detallado de cada corrida |
| `logs/alertas.log` | Alertas simuladas (error de un paso, API caída, % alto de apartados) |
| `referencia/tasas_cambio.json` | Copia local del último tipo de cambio de cada mes |

Tablas de la base: `ventas`, `devoluciones`, `precios`, `costos`, `objetivos`, `tasas_cambio`,
`apartados` (registros rechazados con motivo y fila original) y `log_ejecucion`
(inicio, fin, estado y filas leídas/cargadas/apartadas por paso y fuente).

## Cómo está organizado
```
main.py              punto de entrada único
src/config.py        TODA la configuración (carpetas, países, categorías, límites, qué hacer ante errores)
src/pipeline.py      ejecución maestra: orden de los pasos, dependencias, log y alertas
src/pasos.py         un paso por tabla: lectura, reglas de calidad y carga
src/calidad.py       motor de reglas, duplicados, apartados
src/monedas.py       tipos de cambio (API + copia local)
src/modelo.py        tablas y vista del modelo analítico
src/consultas.py     las 6 consultas de control
tests/               tests automáticos
```

## Si cambia una regla de negocio
| Si cambia... | Se modifica... |
|---|---|
| Se agrega un país o una forma de escribirlo | `PAISES` y `MONEDA_POR_PAIS` en `src/config.py` |
| Se agrega una categoría de producto | `CATEGORIAS` en `src/config.py` |
| Cantidad máxima aceptada por venta | `CANTIDAD_MAXIMA` en `src/config.py` |
| % de apartados que dispara una alerta | `MAX_RECHAZO_PCT` en `src/config.py` |
| Qué hacer si un paso falla (seguir o frenar) | `DETENER_ANTE_ERROR` en `src/config.py` |
| Volver a pedir todos los tipos de cambio a la API | `REFRESCAR_TASAS = True` en `src/config.py` |
| Llega una nueva carpeta incremental (por ejemplo febrero) | agregarla a `CARPETAS` en `src/config.py` |
| Otra regla de calidad | lista `reglas` del paso correspondiente en `src/pasos.py` |

Para probar la alerta por API caída: `SIMULAR_API_CAIDA=1` (en PowerShell: `$env:SIMULAR_API_CAIDA="1"`) y correr `py main.py`.

# Tablero de Incidencias de Vehículos Eléctricos (BYD)

Aplicación funcional: backend Flask + Amazon DynamoDB + frontend HTML5, que cumple con los requisitos del ejercicio.

## Cómo ejecutarlo

```bash
pip install -r requirements.txt
python3 app.py
```

Abrir en el navegador: **http://localhost:5000**

Endpoint de salud (evidencia de conexión a la base de datos):
**http://localhost:5000/api/health** → devuelve la tabla activa en DynamoDB y el conteo real de items.

## Cómo se registran y consultan las incidencias

**Base de datos:** Amazon DynamoDB, tabla `Incidencias_BYD` (partition key `incidentId`, modo `PAY_PER_REQUEST`). Para esta entrega, DynamoDB se ejecuta simulada en memoria con la librería `moto`, que intercepta las llamadas de `boto3` y responde con la **misma API real de DynamoDB** (`create_table`, `put_item`, `scan`, etc.). Esto significa que todo el código de acceso a datos (`app.py`) es código real de boto3: si se apunta a una cuenta de AWS real —quitando `mock_aws()`— o a DynamoDB Local, funciona sin ningún cambio.

**Registrar una incidencia (escritura):**
1. El usuario hace clic en "+ Registrar incidencia" y llena el formulario (vehículo, tipo, fecha, ubicación, prioridad, estado, descripción).
2. El frontend envía un `POST /api/incidencias` con el JSON del formulario.
3. Flask valida los campos obligatorios y ejecuta `table.put_item(Item=...)` sobre DynamoDB, generando un `incidentId` único (UUID) y una marca de tiempo `creadoEn`.
4. El frontend refresca automáticamente los indicadores y la tabla.

**Consultar incidencias (lectura):**
1. El frontend hace `GET /api/incidencias` (con parámetros opcionales `estado`, `prioridad`, `tipo` según los filtros seleccionados).
2. Flask ejecuta `table.scan()` sobre DynamoDB y filtra los resultados en memoria según los parámetros recibidos.
3. Para los indicadores (KPIs) y los tres gráficos de barras, el frontend consulta `GET /api/stats`, que recorre los mismos datos de DynamoDB y calcula los conteos por tipo, estado, prioridad y ubicación.

## Estructura de datos (esquema DynamoDB)

| Campo | Tipo | Descripción |
|---|---|---|
| `incidentId` | String (PK) | Identificador único (UUID) |
| `vehiculo` | String | Vehículo/placa afectado |
| `tipo` | String | falla_bateria, falla_motor, falla_electronica, incendio, accidente, recall, mantenimiento |
| `fecha` | String (ISO) | Fecha de la incidencia |
| `ubicacion` | String | Sede/patio donde ocurrió |
| `prioridad` | String | alta, media, baja |
| `estado` | String | pendiente, en_proceso, resuelta |
| `descripcion` | String | Detalle libre |
| `creadoEn` | String (ISO datetime) | Marca de tiempo de registro |

La tabla se crea con 8 registros semilla (inspirados en fallas reales reportadas en vehículos BYD: batería, motor, electrónica, recall, incendio) adaptados a una flota operativa ficticia en Colombia.

## Componentes del tablero

- Título: "Tablero de Incidencias de Vehículos Eléctricos".
- 4 tarjetas KPI: total, pendientes, alta prioridad, solucionadas.
- Tabla con listado completo de incidencias.
- Filtros por estado, prioridad y tipo (aplicados en el backend vía querystring).
- Botón "+ Registrar incidencia" con formulario modal.
- 3 gráficos de barras: por tipo, por estado y por prioridad.

## Evidencia de conexión app–base de datos

Se probó end-to-end con `curl` contra los endpoints reales:
- `GET /api/health` → confirma la tabla DynamoDB activa y el conteo de items.
- `GET /api/incidencias?estado=pendiente` → filtro funcionando contra los datos de la tabla.
- `GET /api/stats` → agregaciones calculadas desde DynamoDB.
- `POST /api/incidencias` → registro nuevo persistido (el conteo en `/api/health` subió de 8 a 9 tras la prueba).

Ver `captura_tablero.png` para la captura del tablero funcionando con el navegador (Playwright/Chromium) apuntando a `http://localhost:5000`.

## Notas sobre escalabilidad (arquitectura horizontal)

Este proyecto es la implementación funcional de una arquitectura pensada para escalar horizontalmente en AWS real: API Gateway + Lambda (múltiples instancias en paralelo) + DynamoDB en modo on-demand (autoparticionado horizontal) + CloudFront/S3 para servir el HTML5. El detalle completo del diseño, diagrama y script de aprovisionamiento de la tabla real están en `../arquitectura.md` y `../load_dynamodb.py`.

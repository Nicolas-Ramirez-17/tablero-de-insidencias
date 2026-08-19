#!/usr/bin/env python3
"""
Tablero de Incidencias de Vehículos Eléctricos BYD
----------------------------------------------------
Backend Flask + Amazon DynamoDB.

Para la demo/entrega de curso, DynamoDB se simula en memoria con la
librería `moto` (https://github.com/getmoto/moto), que intercepta las
llamadas boto3 y las responde con la MISMA API real de DynamoDB
(CreateTable, PutItem, Scan, GetItem, etc.). Todo el código de acceso a
datos (dynamo.py) es código real de boto3: si se apunta a una cuenta AWS
real (quitando el decorador @mock_aws) o a DynamoDB Local, funciona sin
cambios.

Ejecutar:
    pip install -r requirements.txt
    python3 app.py
    -> abrir http://localhost:5000
"""
from flask import Flask, jsonify, request, send_from_directory
from moto import mock_aws
import boto3
import uuid
from datetime import datetime, date
import os

# ---------------------------------------------------------------------
# 1. Arrancamos el mock de AWS ANTES de crear cualquier cliente boto3.
#    A partir de aquí, boto3 habla el protocolo real de DynamoDB contra
#    un backend en memoria del propio proceso.
# ---------------------------------------------------------------------
mock = mock_aws()
mock.start()

TABLE_NAME = "Incidencias_BYD"
REGION = "us-east-1"

ddb = boto3.resource("dynamodb", region_name=REGION)
ddb_client = boto3.client("dynamodb", region_name=REGION)

ddb_client.create_table(
    TableName=TABLE_NAME,
    BillingMode="PAY_PER_REQUEST",
    AttributeDefinitions=[{"AttributeName": "incidentId", "AttributeType": "S"}],
    KeySchema=[{"AttributeName": "incidentId", "KeyType": "HASH"}],
)
table = ddb.Table(TABLE_NAME)

# ---------------------------------------------------------------------
# 2. Datos semilla (mínimo 5 registros requeridos por el enunciado).
#    Inspirados en fallas reales reportadas en vehículos BYD (batería,
#    motor, electrónica) adaptados a una flota operativa ficticia.
# ---------------------------------------------------------------------
SEED = [
    {
        "vehiculo": "BYD Dolphin Mini – Placa OMZ-214",
        "tipo": "falla_bateria",
        "fecha": "2026-06-02",
        "ubicacion": "Bogotá – Patio Norte",
        "prioridad": "alta",
        "estado": "pendiente",
        "descripcion": "Pérdida de potencia y aviso de infiltración de humedad en el sello de la batería.",
    },
    {
        "vehiculo": "BYD Tang EV – Placa OMZ-108",
        "tipo": "falla_motor",
        "fecha": "2026-06-05",
        "ubicacion": "Medellín – Patio Sur",
        "prioridad": "alta",
        "estado": "en_proceso",
        "descripcion": "Corrosión en el controlador del motor de tracción, pérdida intermitente de potencia eléctrica.",
    },
    {
        "vehiculo": "BYD Han L – Placa OMZ-301",
        "tipo": "falla_electronica",
        "fecha": "2026-06-08",
        "ubicacion": "Cali – Sede Principal",
        "prioridad": "media",
        "estado": "pendiente",
        "descripcion": "Ajustes de asiento eléctrico fallan intermitentemente y burbujas en el tablero de instrumentos.",
    },
    {
        "vehiculo": "BYD Qin Plus DM-i – Placa OMZ-455",
        "tipo": "recall",
        "fecha": "2026-06-10",
        "ubicacion": "Bogotá – Taller Central",
        "prioridad": "media",
        "estado": "en_proceso",
        "descripcion": "Vehículo incluido en campaña de retiro por defecto de batería; pendiente actualización OTA y revisión.",
    },
    {
        "vehiculo": "BYD Seal – Placa OMZ-512",
        "tipo": "incendio",
        "fecha": "2026-06-12",
        "ubicacion": "Barranquilla – Patio Este",
        "prioridad": "alta",
        "estado": "resuelta",
        "descripcion": "Emisión de humo mientras el vehículo estaba estacionado; posible falla eléctrica. Sin heridos ni daños. Causa investigada y resuelta por posventa.",
    },
    {
        "vehiculo": "BYD Yuan Pro – Placa OMZ-330",
        "tipo": "mantenimiento",
        "fecha": "2026-06-14",
        "ubicacion": "Medellín – Patio Sur",
        "prioridad": "baja",
        "estado": "resuelta",
        "descripcion": "Mantenimiento preventivo de sellos de batería tras campaña de retiro del modelo.",
    },
    {
        "vehiculo": "BYD Dolphin – Placa OMZ-198",
        "tipo": "accidente",
        "fecha": "2026-06-15",
        "ubicacion": "Bogotá – Patio Norte",
        "prioridad": "alta",
        "estado": "pendiente",
        "descripcion": "Colisión leve en maniobra de reversa dentro del patio; daño en parachoques trasero.",
    },
    {
        "vehiculo": "BYD Song Plus – Placa OMZ-276",
        "tipo": "falla_electronica",
        "fecha": "2026-06-17",
        "ubicacion": "Cali – Sede Principal",
        "prioridad": "baja",
        "estado": "en_proceso",
        "descripcion": "Comportamiento errático del sistema de asistencia a la conducción reportado por el conductor.",
    },
]

for item in SEED:
    table.put_item(Item={"incidentId": str(uuid.uuid4()), "creadoEn": datetime.utcnow().isoformat(), **item})

# ---------------------------------------------------------------------
# 3. App Flask: sirve el frontend estático y expone la API REST que
#    lee/escribe en DynamoDB.
# ---------------------------------------------------------------------
app = Flask(__name__, static_folder="static")


@app.get("/")
def index():
    return send_from_directory(app.static_folder, "dashboard.html")


@app.get("/api/incidencias")
def listar_incidencias():
    """Consulta DynamoDB (Scan) y aplica filtros opcionales por
    querystring: estado, prioridad, tipo."""
    resp = table.scan()
    items = resp.get("Items", [])

    estado = request.args.get("estado")
    prioridad = request.args.get("prioridad")
    tipo = request.args.get("tipo")

    if estado:
        items = [i for i in items if i["estado"] == estado]
    if prioridad:
        items = [i for i in items if i["prioridad"] == prioridad]
    if tipo:
        items = [i for i in items if i["tipo"] == tipo]

    items.sort(key=lambda i: i["fecha"], reverse=True)
    return jsonify(items)


@app.post("/api/incidencias")
def crear_incidencia():
    """Registra una nueva incidencia (PutItem en DynamoDB)."""
    body = request.get_json(force=True)
    required = ["vehiculo", "tipo", "fecha", "ubicacion", "prioridad", "estado"]
    missing = [f for f in required if not body.get(f)]
    if missing:
        return jsonify({"error": f"Campos faltantes: {', '.join(missing)}"}), 400

    item = {
        "incidentId": str(uuid.uuid4()),
        "creadoEn": datetime.utcnow().isoformat(),
        "vehiculo": body["vehiculo"],
        "tipo": body["tipo"],
        "fecha": body["fecha"],
        "ubicacion": body["ubicacion"],
        "prioridad": body["prioridad"],
        "estado": body["estado"],
        "descripcion": body.get("descripcion", ""),
    }
    table.put_item(Item=item)
    return jsonify(item), 201


@app.get("/api/stats")
def stats():
    """Indicadores agregados para las tarjetas KPI y los gráficos."""
    items = table.scan().get("Items", [])
    total = len(items)
    pendientes = sum(1 for i in items if i["estado"] == "pendiente")
    alta_prioridad = sum(1 for i in items if i["prioridad"] == "alta")
    resueltas = sum(1 for i in items if i["estado"] == "resuelta")

    def counts_by(key):
        out = {}
        for i in items:
            out[i[key]] = out.get(i[key], 0) + 1
        return out

    return jsonify({
        "total": total,
        "pendientes": pendientes,
        "altaPrioridad": alta_prioridad,
        "resueltas": resueltas,
        "porTipo": counts_by("tipo"),
        "porEstado": counts_by("estado"),
        "porPrioridad": counts_by("prioridad"),
        "porUbicacion": counts_by("ubicacion"),
    })


@app.get("/api/health")
def health():
    """Evidencia rápida de que la app está conectada a DynamoDB:
    devuelve el nombre de la tabla y el conteo real de items."""
    count = table.scan().get("Count", 0)
    tablas = ddb_client.list_tables()["TableNames"]
    return jsonify({"dynamodb_tables": tablas, "tabla_activa": TABLE_NAME, "items_en_tabla": count})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)

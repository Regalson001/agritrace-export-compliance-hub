
from flask import Flask, jsonify, request, send_from_directory, Response

import csv
import io
import json
import uuid

from datetime import datetime, timezone

from core.database import init_db, get_db, serialize
from intelligence.anomaly import analyze_measurements
from compliance.rules import evaluate_compliance
from provenance.hashing import create_seal, verify_payload
from sync.queue import enqueue, process_queue, queue_telemetry

app = Flask(__name__, static_folder="dashboard")


def timestamp():
    return datetime.now(timezone.utc).isoformat()


@app.get("/")
def index():
    return send_from_directory("dashboard", "index.html")


@app.get("/api/health")
def health():
    return jsonify({
        "status": "ok",
        "service": "AgriTrace",
        "timestamp": timestamp()
    })


@app.get("/api/lots")
def get_lots():

    with get_db() as db:
        rows = db.execute(
            "SELECT * FROM lots ORDER BY created_at DESC"
        ).fetchall()

    return jsonify([serialize(row) for row in rows])


@app.post("/api/lots")
def create_lot():

    data = request.get_json(silent=True) or {}

    required = [
        "commodity",
        "origin",
        "quantity_kg",
        "moisture_pct"
    ]

    missing = [
        key for key in required
        if data.get(key) is None
    ]

    if missing:
        return jsonify({
            "error": "Required fields missing",
            "fields": missing
        }), 400

    try:
        quantity = float(data["quantity_kg"])
        moisture = float(data["moisture_pct"])

        if quantity <= 0 or not 0 <= moisture <= 100:
            raise ValueError()

    except (ValueError, TypeError):
        return jsonify({
            "error": "Invalid quantity or moisture"
        }), 400

    lot_id = data.get("lot_id") or (
        "AGT-" + uuid.uuid4().hex[:10].upper()
    )

    record = {
        "lot_id": lot_id,
        "commodity": str(data["commodity"]),
        "origin": str(data["origin"]),
        "destination": str(data.get("destination", "Unassigned")),
        "quantity_kg": quantity,
        "moisture_pct": moisture,
        "mrl_status": "PENDING",
        "phytosanitary_status": "PENDING",
        "overall_status": "PENDING",
        "latitude": data.get("latitude"),
        "longitude": data.get("longitude"),
        "measurements_json": json.dumps(data.get("measurements", [])),
        "metadata_json": json.dumps(data.get("metadata", {})),
        "created_at": timestamp(),
        "updated_at": timestamp()
    }

    try:
        with get_db() as db:

            db.execute(
                """
                INSERT INTO lots (
                    lot_id, commodity, origin, destination,
                    quantity_kg, moisture_pct, mrl_status,
                    phytosanitary_status, overall_status,
                    latitude, longitude, measurements_json,
                    metadata_json, created_at, updated_at
                )
                VALUES (
                    :lot_id, :commodity, :origin, :destination,
                    :quantity_kg, :moisture_pct, :mrl_status,
                    :phytosanitary_status, :overall_status,
                    :latitude, :longitude, :measurements_json,
                    :metadata_json, :created_at, :updated_at
                )
                """,
                record
            )

    except Exception:
        return jsonify({
            "error": "Lot could not be registered. Check for duplicate lot ID."
        }), 409

    enqueue("LOT_CREATED", {"lot_id": lot_id})

    return jsonify(record), 201


@app.get("/api/lots/<lot_id>")
def get_lot(lot_id):

    with get_db() as db:

        row = db.execute(
            "SELECT * FROM lots WHERE lot_id=?",
            (lot_id,)
        ).fetchone()

        events = db.execute(
            "SELECT * FROM audit_events WHERE lot_id=?",
            (lot_id,)
        ).fetchall()

    if not row:
        return jsonify({"error": "Lot not found"}), 404

    result = serialize(row)
    result["audit_events"] = [
        serialize(event) for event in events
    ]

    return jsonify(result)


@app.post("/api/lots/<lot_id>/analyze")
def analyze_lot(lot_id):

    with get_db() as db:

        row = db.execute(
            "SELECT * FROM lots WHERE lot_id=?",
            (lot_id,)
        ).fetchone()

    if not row:
        return jsonify({"error": "Lot not found"}), 404

    lot = serialize(row)

    measurements = json.loads(
        lot["measurements_json"]
    )

    metadata = json.loads(
        lot["metadata_json"]
    )

    anomaly = analyze_measurements(measurements)

    compliance = evaluate_compliance(
        lot,
        metadata
    )

    if compliance["overall_status"] == "NON_COMPLIANT":
        overall = "NON_COMPLIANT"

    elif (
        compliance["overall_status"] == "REVIEW"
        or anomaly["has_anomalies"]
    ):
        overall = "REVIEW"

    else:
        overall = "COMPLIANT"

    with get_db() as db:

        db.execute(
            """
            UPDATE lots
            SET mrl_status=?,
                phytosanitary_status=?,
                overall_status=?,
                updated_at=?
            WHERE lot_id=?
            """,
            (
                compliance["mrl"]["status"],
                compliance["phytosanitary"]["status"],
                overall,
                timestamp(),
                lot_id
            )
        )

        db.execute(
            """
            INSERT INTO audit_events
            (lot_id, event_type, payload_json, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (
                lot_id,
                "ANALYSIS_COMPLETED",
                json.dumps({
                    "anomaly": anomaly,
                    "compliance": compliance
                }),
                timestamp()
            )
        )

    return jsonify({
        "lot_id": lot_id,
        "overall_status": overall,
        "anomaly": anomaly,
        "compliance": compliance
    })


@app.post("/api/lots/<lot_id>/seal")
def seal_lot(lot_id):

    with get_db() as db:

        row = db.execute(
            "SELECT * FROM lots WHERE lot_id=?",
            (lot_id,)
        ).fetchone()

    if not row:
        return jsonify({"error": "Lot not found"}), 404

    seal = create_seal(serialize(row))

    with get_db() as db:

        db.execute(
            """
            INSERT INTO provenance_seals
            (lot_id, sha256, qr_payload, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (
                lot_id,
                seal["sha256"],
                json.dumps(seal["payload"]),
                timestamp()
            )
        )

        db.execute(
            """
            INSERT INTO audit_events
            (lot_id, event_type, payload_json, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (
                lot_id,
                "PROVENANCE_SEALED",
                json.dumps(seal),
                timestamp()
            )
        )

    return jsonify(seal)


@app.post("/api/verify")
def verify():

    data = request.get_json(silent=True) or {}

    payload = data.get("payload")

    if not payload:
        return jsonify({
            "valid": False,
            "error": "Payload required"
        }), 400

    return jsonify(verify_payload(payload))


@app.get("/api/metrics")
def metrics():

    with get_db() as db:

        rows = db.execute(
            "SELECT * FROM lots"
        ).fetchall()

        seals = db.execute(
            "SELECT COUNT(*) AS total FROM provenance_seals"
        ).fetchone()["total"]

    lots = [serialize(row) for row in rows]

    counts = {}

    for lot in lots:

        status = lot["overall_status"]

        counts[status] = counts.get(status, 0) + 1

    return jsonify({
        "total_lots": len(lots),
        "compliant": counts.get("COMPLIANT", 0),
        "review": counts.get("REVIEW", 0),
        "non_compliant": counts.get("NON_COMPLIANT", 0),
        "pending": counts.get("PENDING", 0),
        "sealed_lots": seals,
        "status_distribution": counts,
        "lots": lots
    })


@app.get("/api/telemetry")
def telemetry():
    return jsonify(queue_telemetry())


@app.post("/api/sync/enqueue")
def add_sync():

    data = request.get_json(silent=True) or {}

    if not data.get("operation"):
        return jsonify({"error": "Operation required"}), 400

    return jsonify(
        enqueue(
            data["operation"],
            data.get("payload", {})
        )
    ), 201


@app.post("/api/sync/process")
def sync_process():
    return jsonify(process_queue())


@app.get("/api/export/manifest.json")
def export_json():

    with get_db() as db:

        rows = db.execute(
            "SELECT * FROM lots"
        ).fetchall()

    return jsonify({
        "generated_at": timestamp(),
        "manifest_version": "1.0",
        "lots": [serialize(row) for row in rows]
    })


@app.get("/api/export/manifest.csv")
def export_csv():

    with get_db() as db:

        rows = db.execute(
            """
            SELECT lot_id, commodity, origin, destination,
                   quantity_kg, moisture_pct, overall_status,
                   created_at
            FROM lots
            """
        ).fetchall()

    output = io.StringIO()

    writer = csv.writer(output)

    writer.writerow([
        "lot_id",
        "commodity",
        "origin",
        "destination",
        "quantity_kg",
        "moisture_pct",
        "overall_status",
        "created_at"
    ])

    for row in rows:
        writer.writerow(list(row))

    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={
            "Content-Disposition":
            "attachment; filename=agritrace-manifest.csv"
        }
    )


@app.post("/api/demo")
def load_demo():

    demo_lots = [
        {
            "lot_id": "AGT-KE-001",
            "commodity": "Avocado",
            "origin": "Murang'a, Kenya",
            "destination": "Netherlands",
            "quantity_kg": 12000,
            "moisture_pct": 8.4,
            "latitude": -0.72,
            "longitude": 37.15,
            "values": [7.9, 8.1, 8.3, 8.4, 8.2, 8.5]
        },
        {
            "lot_id": "AGT-KE-002",
            "commodity": "Tea",
            "origin": "Kericho, Kenya",
            "destination": "United Kingdom",
            "quantity_kg": 8500,
            "moisture_pct": 6.8,
            "latitude": -0.37,
            "longitude": 35.28,
            "values": [6.5, 6.7, 6.8, 6.9, 6.8]
        },
        {
            "lot_id": "AGT-KE-003",
            "commodity": "Mango",
            "origin": "Makueni, Kenya",
            "destination": "United Arab Emirates",
            "quantity_kg": 6400,
            "moisture_pct": 15.2,
            "latitude": -1.80,
            "longitude": 37.62,
            "values": [10.2, 10.4, 10.1, 10.3, 15.2]
        }
    ]

    inserted = 0

    for lot in demo_lots:

        record = {
            "lot_id": lot["lot_id"],
            "commodity": lot["commodity"],
            "origin": lot["origin"],
            "destination": lot["destination"],
            "quantity_kg": lot["quantity_kg"],
            "moisture_pct": lot["moisture_pct"],
            "latitude": lot["latitude"],
            "longitude": lot["longitude"],
            "mrl_status": "PENDING",
            "phytosanitary_status": "PENDING",
            "overall_status": "PENDING",
            "measurements_json": json.dumps([
                {"value": value}
                for value in lot["values"]
            ]),
            "metadata_json": json.dumps({
                "pesticide_residues_mg_kg": 0.01,
                "pest_inspection_passed": True,
                "phytosanitary_certificate": True
            }),
            "created_at": timestamp(),
            "updated_at": timestamp()
        }

        with get_db() as db:

            exists = db.execute(
                "SELECT 1 FROM lots WHERE lot_id=?",
                (record["lot_id"],)
            ).fetchone()

            if exists:
                continue

            db.execute(
                """
                INSERT INTO lots (
                    lot_id, commodity, origin, destination,
                    quantity_kg, moisture_pct, latitude,
                    longitude, mrl_status, phytosanitary_status,
                    overall_status, measurements_json,
                    metadata_json, created_at, updated_at
                )
                VALUES (
                    :lot_id, :commodity, :origin, :destination,
                    :quantity_kg, :moisture_pct, :latitude,
                    :longitude, :mrl_status, :phytosanitary_status,
                    :overall_status, :measurements_json,
                    :metadata_json, :created_at, :updated_at
                )
                """,
                record
            )

        inserted += 1

    return jsonify({
        "inserted": inserted,
        "message": "Demo lots registered."
    })


if __name__ == "__main__":

    init_db()

    app.run(
        host="127.0.0.1",
        port=8000,
        debug=False
    )

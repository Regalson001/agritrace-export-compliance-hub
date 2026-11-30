
# AgriTrace Export Compliance Hub

An intelligent agricultural export traceability and compliance platform.

## Core capabilities

- Hybrid statistical anomaly detection.
- Rolling mean and standard deviation analysis.
- Z-score, IQR and MAD outlier detection.
- Phytosanitary compliance checks.
- Maximum residue limit (MRL) validation.
- Moisture quality validation.
- SHA-256 lot provenance.
- HMAC-signed QR verification.
- Offline-first synchronization queue.
- Retry, conflict and failure telemetry.
- Executive operations dashboard.
- Leaflet geospatial mapping.
- SVG statistical charts.
- JSON and CSV export manifests.

## Technology stack

Python, Flask, Pandas, NumPy, SQLite, SQL,
JavaScript, HTML5, CSS3, Leaflet and SVG.

## Installation

```bash
python -m venv .venv
```

Windows:

```powershell
.venv\Scripts\Activate.ps1
```

Linux/macOS:

```bash
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Start:

```bash
python app.py
```

Open:

http://127.0.0.1:8000

## Testing

```bash
python -m unittest discover -s tests -v
```

## Compliance notice

Included thresholds are demonstration values.
They must be replaced with verified, commodity-specific,
pesticide-specific and destination-specific regulatory rules
before operational export certification.

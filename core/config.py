
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")

DATABASE_PATH = os.getenv(
    "AGRITRACE_DB",
    str(BASE_DIR / "agritrace.db")
)

SECRET = os.getenv("AGRITRACE_SECRET")

if not SECRET and os.getenv("FLASK_DEBUG", "false").lower() != "true":
    raise RuntimeError(
        "Set AGRITRACE_SECRET in your environment before running."
    )

if not SECRET:
    SECRET = "development-only-secret-change-this"

MOISTURE_MAX = float(
    os.getenv("AGRITRACE_MOISTURE_MAX", "13.0")
)

Z_THRESHOLD = float(
    os.getenv("AGRITRACE_Z_THRESHOLD", "3.0")
)

IQR_MULTIPLIER = float(
    os.getenv("AGRITRACE_IQR_MULTIPLIER", "1.5")
)

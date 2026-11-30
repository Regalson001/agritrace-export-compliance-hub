
import sqlite3
from contextlib import contextmanager

from core.config import DATABASE_PATH, BASE_DIR


def init_db():
    schema_path = BASE_DIR / "core" / "schema.sql"

    with sqlite3.connect(DATABASE_PATH) as db:
        db.execute("PRAGMA foreign_keys = ON")

        with open(schema_path, encoding="utf-8") as file:
            db.executescript(file.read())

        db.commit()


@contextmanager
def get_db():

    db = sqlite3.connect(DATABASE_PATH, timeout=30)

    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    db.execute("PRAGMA busy_timeout = 30000")

    try:
        yield db
        db.commit()

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


def serialize(row):
    return dict(row) if row else None


CREATE TABLE IF NOT EXISTS lots (
    lot_id TEXT PRIMARY KEY,
    commodity TEXT NOT NULL,
    origin TEXT NOT NULL,
    destination TEXT NOT NULL,
    quantity_kg REAL NOT NULL,
    moisture_pct REAL NOT NULL,

    mrl_status TEXT DEFAULT 'PENDING',
    phytosanitary_status TEXT DEFAULT 'PENDING',
    overall_status TEXT DEFAULT 'PENDING',

    latitude REAL,
    longitude REAL,

    measurements_json TEXT DEFAULT '[]',
    metadata_json TEXT DEFAULT '{}',

    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lot_id TEXT NOT NULL,
    event_type TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL,

    FOREIGN KEY (lot_id)
        REFERENCES lots(lot_id)
);

CREATE TABLE IF NOT EXISTS provenance_seals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lot_id TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    qr_payload TEXT NOT NULL,
    created_at TEXT NOT NULL,

    FOREIGN KEY (lot_id)
        REFERENCES lots(lot_id)
);

CREATE TABLE IF NOT EXISTS sync_queue (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    operation TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    idempotency_key TEXT UNIQUE,

    status TEXT DEFAULT 'PENDING',
    attempts INTEGER DEFAULT 0,

    next_attempt_at TEXT,
    last_error TEXT,

    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_lot_status
ON lots(overall_status);

CREATE INDEX IF NOT EXISTS idx_audit_lot
ON audit_events(lot_id);

CREATE INDEX IF NOT EXISTS idx_sync_status
ON sync_queue(status, next_attempt_at);

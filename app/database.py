import sqlite3
from contextlib import contextmanager

from app.config import get_settings


SCHEMA = """
CREATE TABLE IF NOT EXISTS clients (
 id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL, industry TEXT NOT NULL, status TEXT NOT NULL,
 contact_name TEXT NOT NULL, contact_role TEXT NOT NULL, contact_email TEXT NOT NULL, description TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS notes (
 id INTEGER PRIMARY KEY, client_id INTEGER NOT NULL REFERENCES clients(id), text TEXT NOT NULL,
 created_at TEXT NOT NULL, author TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tasks (
 id INTEGER PRIMARY KEY, client_id INTEGER NOT NULL REFERENCES clients(id), title TEXT NOT NULL,
 description TEXT NOT NULL DEFAULT '', status TEXT NOT NULL, due_date TEXT, created_at TEXT NOT NULL,
 idempotency_key TEXT UNIQUE
);
CREATE TABLE IF NOT EXISTS meetings (
 id INTEGER PRIMARY KEY, client_id INTEGER NOT NULL REFERENCES clients(id), title TEXT NOT NULL,
 summary TEXT NOT NULL, agreements TEXT NOT NULL DEFAULT '', risks TEXT NOT NULL DEFAULT '',
 next_steps TEXT NOT NULL DEFAULT '', occurred_at TEXT NOT NULL, created_at TEXT NOT NULL, author TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit_events (
 id INTEGER PRIMARY KEY, client_id INTEGER NOT NULL REFERENCES clients(id), action TEXT NOT NULL,
 entity_type TEXT NOT NULL, entity_id INTEGER, details TEXT NOT NULL, actor TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS action_requests (
 id TEXT PRIMARY KEY, client_id INTEGER REFERENCES clients(id), actor_id TEXT NOT NULL,
 correlation_id TEXT NOT NULL UNIQUE,
 action TEXT NOT NULL, payload_json TEXT NOT NULL, payload_hash TEXT NOT NULL,
 summary TEXT NOT NULL, requested_at TEXT NOT NULL, expires_at TEXT NOT NULL,
 confirmation_required INTEGER NOT NULL DEFAULT 1, confirmed_at TEXT, confirmed_by TEXT,
 executed_at TEXT, status TEXT NOT NULL, entity_type TEXT, entity_id INTEGER, failure_reason TEXT
);
CREATE INDEX IF NOT EXISTS idx_action_requests_client_created ON action_requests(client_id, requested_at DESC);
"""


@contextmanager
def connection():
    path = get_settings().database_path
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA busy_timeout=5000")
    db.execute("PRAGMA journal_mode=WAL")
    try:
        yield db
        db.commit()
    finally:
        db.close()


def initialize_database() -> None:
    with connection() as db:
        db.executescript(SCHEMA)
        columns={row["name"] for row in db.execute("PRAGMA table_info(action_requests)")}
        if "correlation_id" not in columns:
            db.execute("ALTER TABLE action_requests ADD COLUMN correlation_id TEXT")
            db.execute("UPDATE action_requests SET correlation_id='ACT-' || substr(replace(id,'-',''),1,10) WHERE correlation_id IS NULL")
            db.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_action_requests_correlation ON action_requests(correlation_id)")

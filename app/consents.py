"""Consents (GDPR art. 7): what the candidate agreed to before the live call, and which text they saw."""

import threading

from app.db import connect, db_enabled

TEXT_VERSION = "2026-12-22"

SCHEMA = """
CREATE TABLE IF NOT EXISTS consents (
    id            BIGSERIAL PRIMARY KEY,
    session_id    TEXT NOT NULL,
    kind          TEXT NOT NULL,
    granted       BOOLEAN NOT NULL,
    text_version  TEXT NOT NULL,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS consents_session_idx ON consents (session_id);
"""

_ready = False
_lock = threading.Lock()


def ensure_table(conn) -> None:
    """Create the table once per process."""
    global _ready
    if not _ready:
        with _lock:
            if not _ready:
                conn.execute(SCHEMA)
                _ready = True


def record_consents(session_id: str, choices: dict[str, bool]) -> bool:
    """Store one row per consent kind (granted or not); True when stored or when there is no database."""
    if not db_enabled():
        return True
    try:
        with connect() as conn:
            ensure_table(conn)
            with conn.cursor() as cur:
                cur.executemany(
                    "INSERT INTO consents (session_id, kind, granted, text_version) VALUES (%s, %s, %s, %s)",
                    [(session_id, kind, granted, TEXT_VERSION) for kind, granted in choices.items()],
                )
        return True
    except Exception as exc:
        print(f"[PostgreSQL] თანხმობა ვერ შეინახა: {exc}")
        return False

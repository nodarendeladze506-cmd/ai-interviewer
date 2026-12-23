"""PostgreSQL + pgvector: connection and the interviews table (used when DATABASE_URL is set)."""

import threading

from app.config import DATABASE_URL

EMBED_DIM = 768

SCHEMA = f"""
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE IF NOT EXISTS interviews (
    id          UUID PRIMARY KEY,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    label       TEXT NOT NULL,
    vacancy     TEXT NOT NULL,
    mode        TEXT NOT NULL,
    score       REAL NOT NULL,
    has_cv      BOOLEAN NOT NULL,
    cv_text     TEXT NOT NULL,
    transcript  JSONB NOT NULL,
    evaluation  TEXT NOT NULL,
    document    TEXT NOT NULL,
    embedding   vector({EMBED_DIM}) NOT NULL
);
CREATE INDEX IF NOT EXISTS interviews_embedding_idx
    ON interviews USING hnsw (embedding vector_cosine_ops);
ALTER TABLE interviews ADD COLUMN IF NOT EXISTS focus_leaves INTEGER NOT NULL DEFAULT 0;
ALTER TABLE interviews ADD COLUMN IF NOT EXISTS focus_seconds INTEGER NOT NULL DEFAULT 0;
ALTER TABLE interviews ADD COLUMN IF NOT EXISTS focus_longest INTEGER NOT NULL DEFAULT 0;
ALTER TABLE interviews ADD COLUMN IF NOT EXISTS candidate_id TEXT NOT NULL DEFAULT '';
ALTER TABLE interviews ADD COLUMN IF NOT EXISTS candidate_name TEXT NOT NULL DEFAULT '';
ALTER TABLE interviews ADD COLUMN IF NOT EXISTS candidate_email TEXT NOT NULL DEFAULT '';
"""

_ready = False
_lock = threading.Lock()


def db_enabled() -> bool:
    return bool(DATABASE_URL)


def connect():
    """Open a connection; the first time also create the vector extension, table and index."""
    global _ready
    import psycopg

    conn = psycopg.connect(DATABASE_URL, autocommit=True, connect_timeout=15)
    if not _ready:
        with _lock:
            if not _ready:
                conn.execute(SCHEMA)
                _ready = True
    return conn


def to_vector(values: list[float]) -> str:
    """pgvector text format: [0.1,0.2,...]"""
    return "[" + ",".join(f"{v:.7g}" for v in values) + "]"

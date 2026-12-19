"""Speaker embeddings: the agent sends 192 numbers per answer, we store them in the voiceprints table."""

import threading

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.db import connect, db_enabled, to_vector
from app.live import require_agent

VOICE_DIM = 192

SCHEMA = f"""
CREATE TABLE IF NOT EXISTS voiceprints (
    id          BIGSERIAL PRIMARY KEY,
    session_id  TEXT NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    turn        INTEGER NOT NULL,
    similarity  REAL,
    embedding   vector({VOICE_DIM}) NOT NULL
);
CREATE INDEX IF NOT EXISTS voiceprints_session_idx ON voiceprints (session_id);
"""

router = APIRouter()
_ready = False
_lock = threading.Lock()


class VoiceprintRequest(BaseModel):
    """What the agent sends."""

    session_id: str = Field(min_length=1, max_length=100)
    turn: int = Field(ge=1, le=1000)
    similarity: float | None = Field(default=None, ge=-1, le=1)
    embedding: list[float] = Field(min_length=VOICE_DIM, max_length=VOICE_DIM)


@router.post("/live/agent/voiceprint", dependencies=[Depends(require_agent)])
def save_voiceprint(body: VoiceprintRequest) -> dict:
    """Store one voiceprint (skipped when DATABASE_URL is not set). Raw audio is never stored."""
    global _ready
    if not db_enabled():
        return {"saved": False}
    with connect() as conn:
        if not _ready:
            with _lock:
                if not _ready:
                    conn.execute(SCHEMA)
                    _ready = True
        conn.execute(
            "INSERT INTO voiceprints (session_id, turn, similarity, embedding) VALUES (%s, %s, %s, %s::vector)",
            (body.session_id, body.turn, body.similarity, to_vector(body.embedding)),
        )
    return {"saved": True}

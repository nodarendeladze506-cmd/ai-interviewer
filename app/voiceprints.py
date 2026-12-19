"""Speaker embeddings: the agent sends 192 numbers, pitch and dB per answer; HR sees the voice check on the metrics page."""

import threading

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.auth import require_admin
from app.config import VOICE_THRESHOLD
from app.db import connect, db_enabled, to_vector
from app.live import require_agent

VOICE_DIM = 192
RECENT_SESSIONS = 10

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
ALTER TABLE voiceprints ADD COLUMN IF NOT EXISTS pitch REAL;
ALTER TABLE voiceprints ADD COLUMN IF NOT EXISTS db REAL;
"""

RECENT_QUERY = """
SELECT session_id, turn, similarity, pitch, db, created_at
FROM voiceprints
WHERE session_id IN (
    SELECT session_id FROM voiceprints
    GROUP BY session_id
    ORDER BY max(created_at) DESC
    LIMIT %s
)
ORDER BY created_at
"""

router = APIRouter()
_ready = False
_lock = threading.Lock()


class VoiceprintRequest(BaseModel):
    """What the agent sends."""

    session_id: str = Field(min_length=1, max_length=100)
    turn: int = Field(ge=1, le=1000)
    similarity: float | None = Field(default=None, ge=-1, le=1)
    pitch: float | None = Field(default=None, ge=0, le=1000)
    db: float | None = Field(default=None, ge=-200, le=200)
    embedding: list[float] = Field(min_length=VOICE_DIM, max_length=VOICE_DIM)


def ensure_table(conn) -> None:
    """Create the table (and the new pitch / db columns) once per process."""
    global _ready
    if not _ready:
        with _lock:
            if not _ready:
                conn.execute(SCHEMA)
                _ready = True


@router.post("/live/agent/voiceprint", dependencies=[Depends(require_agent)])
def save_voiceprint(body: VoiceprintRequest) -> dict:
    """Store one voiceprint (skipped when DATABASE_URL is not set). Raw audio is never stored."""
    if not db_enabled():
        return {"saved": False}
    with connect() as conn:
        ensure_table(conn)
        conn.execute(
            "INSERT INTO voiceprints (session_id, turn, similarity, pitch, db, embedding) VALUES (%s, %s, %s, %s, %s, %s::vector)",
            (body.session_id, body.turn, body.similarity, body.pitch, body.db, to_vector(body.embedding)),
        )
    return {"saved": True}


@router.get("/metrics/voice", dependencies=[Depends(require_admin)])
def voice_metrics() -> dict:
    """The voice check of the last calls, grouped by session (HR only)."""
    if not db_enabled():
        return {"enabled": False, "threshold": VOICE_THRESHOLD, "sessions": []}
    with connect() as conn:
        ensure_table(conn)
        rows = conn.execute(RECENT_QUERY, (RECENT_SESSIONS,)).fetchall()
    sessions: dict[str, dict] = {}
    for session_id, turn, similarity, pitch, db, created_at in rows:
        session = sessions.setdefault(session_id, {"session_id": session_id, "started": created_at.isoformat(), "answers": []})
        session["answers"].append({
            "turn": turn,
            "similarity": None if similarity is None else round(similarity, 2),
            "same": None if similarity is None else similarity >= VOICE_THRESHOLD,
            "pitch": None if pitch is None else round(pitch),
            "db": None if db is None else round(db, 1),
        })
    for session in sessions.values():
        session["suspicious"] = sum(1 for a in session["answers"] if a["same"] is False)
    ordered = sorted(sessions.values(), key=lambda s: s["started"], reverse=True)
    return {"enabled": True, "threshold": VOICE_THRESHOLD, "sessions": ordered}

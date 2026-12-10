"""Interview sessions and conversation logic."""

import uuid

from app.config import END_MARKER
from app.gemini import call_gemini

sessions: dict[str, dict] = {}
"""In-memory store: session_id -> {"history": [...], "finished": bool}. Cleared on restart."""


def ask(session: dict, message: str) -> tuple[str, bool]:
    """Add the message to history and return (AI reply, is_finished)."""
    session["history"].append({"role": "user", "parts": [{"text": message}]})
    try:
        text = call_gemini(session["history"])
    except Exception:
        session["history"].pop()
        raise
    session["history"].append({"role": "model", "parts": [{"text": text}]})
    finished = END_MARKER in text
    return text.replace(END_MARKER, "").strip(), finished


def start_session() -> tuple[str, str]:
    """Create a new session and return (session_id, AI greeting)."""
    session = {"history": [], "finished": False}
    reply, _ = ask(session, "გამარჯობა, მზად ვარ გასაუბრების დასაწყებად.")
    session_id = str(uuid.uuid4())
    sessions[session_id] = session
    return session_id, reply

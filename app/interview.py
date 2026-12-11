"""Interview sessions and conversation logic."""

import uuid

from app.config import END_MARKER
from app.gemini import call_gemini
from app.prompts import build_instruction

sessions: dict[str, dict] = {}
"""In-memory store: session_id -> {"instruction", "history", "finished", "vacancy", "mode", "cv_text"}. Cleared on restart."""


def ask(session: dict, message: str) -> tuple[str, bool]:
    """Add the message to history and return (AI reply, is_finished)."""
    session["history"].append({"role": "user", "parts": [{"text": message}]})
    try:
        text = call_gemini(session["history"], session["instruction"])
    except Exception:
        session["history"].pop()
        raise
    session["history"].append({"role": "model", "parts": [{"text": text}]})
    finished = END_MARKER in text
    return text.replace(END_MARKER, "").strip(), finished


def start_session(vacancy: str, mode: str, cv_text: str = "") -> tuple[str, str]:
    """Create a new session for the vacancy, interview type and optional CV; return (session_id, AI greeting)."""
    session = {
        "instruction": build_instruction(vacancy, mode, cv_text),
        "history": [],
        "finished": False,
        "vacancy": vacancy,    
        "mode": mode,
        "cv_text": cv_text,
    }
    reply, _ = ask(session, "გამარჯობა, მზად ვარ გასაუბრების დასაწყებად.")
    session_id = str(uuid.uuid4())
    sessions[session_id] = session
    return session_id, reply

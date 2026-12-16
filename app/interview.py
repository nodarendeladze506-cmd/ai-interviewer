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


GREETING = "გამარჯობა, მზად ვარ გასაუბრების დასაწყებად."

EVALUATION_REQUEST = """გასაუბრება დასრულდა (ეს იყო ხმოვანი ზარი, ტექსტი მეტყველების ამომცნობმა ჩაწერა).
ახლა დაწერე საბოლოო ანალიტიკური შეფასება ზუსტად მე-10 წესის ფორმატით. თუ კანდიდატმა ყველა კითხვას
არ უპასუხა, შეაფასე მხოლოდ ის, რაც თქვა, და ეს შეფასებაშივე აღნიშნე."""


def new_session(vacancy: str, mode: str, cv_text: str = "", live: bool = False) -> tuple[str, dict]:
    """Create and store an empty session; return (session_id, session)."""
    session = {
        "instruction": build_instruction(vacancy, mode, cv_text),
        "history": [],
        "finished": False,
        "vacancy": vacancy,
        "mode": mode,
        "cv_text": cv_text,
        "live": live,
    }
    session_id = str(uuid.uuid4())
    sessions[session_id] = session
    return session_id, session


def start_session(vacancy: str, mode: str, cv_text: str = "") -> tuple[str, str]:
    """Create a new session for the vacancy, interview type and optional CV; return (session_id, AI greeting)."""
    session_id, session = new_session(vacancy, mode, cv_text)
    try:
        reply, _ = ask(session, GREETING)
    except Exception:
        sessions.pop(session_id, None)
        raise
    return session_id, reply


def live_history(turns: list[dict]) -> list[dict]:
    """Turn [{"role": "user"/"assistant", "text"}] into Gemini history that starts with the user."""
    history = []
    for turn in turns:
        role = "model" if turn["role"] == "assistant" else "user"
        text = turn["text"].replace(END_MARKER, "").strip()
        if not text:
            continue
        if history and history[-1]["role"] == role:
            history[-1]["parts"][0]["text"] += "\n" + text
        else:
            history.append({"role": role, "parts": [{"text": text}]})
    if not history or history[0]["role"] != "user":
        history.insert(0, {"role": "user", "parts": [{"text": GREETING}]})
    return history


def reply_live(session: dict, turns: list[dict], live_rules: str) -> str:
    """Next interviewer line for the live call (END_MARKER is kept so the agent knows the call is over)."""
    history = live_history(turns)
    if history[-1]["role"] != "user":
        history.append({"role": "user", "parts": [{"text": "(კანდიდატი დუმს. გააგრძელე გასაუბრება.)"}]})
    return call_gemini(history, session["instruction"] + live_rules)


def evaluate_live(session: dict, transcript: list[dict]) -> str:
    """Rebuild the chat history from a live call transcript and ask Gemini for the final evaluation."""
    history = live_history(transcript)
    if history[-1]["role"] == "user":
        history[-1]["parts"][0]["text"] += "\n\n" + EVALUATION_REQUEST
    else:
        history.append({"role": "user", "parts": [{"text": EVALUATION_REQUEST}]})
    session["history"] = history
    evaluation = call_gemini(history, session["instruction"]).replace(END_MARKER, "").strip()
    session["history"].append({"role": "model", "parts": [{"text": evaluation}]})
    session["finished"] = True
    return evaluation

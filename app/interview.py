"""გასაუბრების სესიები და დიალოგის ლოგიკა."""

import uuid

from app.config import END_MARKER
from app.gemini import call_gemini

# session_id -> {"history": [...], "finished": bool}  (მეხსიერებაში; რესტარტზე იშლება)
sessions: dict[str, dict] = {}


def ask(session: dict, message: str) -> tuple[str, bool]:
    """ამატებს შეტყობინებას ისტორიაში და აბრუნებს (AI-ს პასუხი, დასრულდა თუ არა)."""
    session["history"].append({"role": "user", "parts": [{"text": message}]})
    try:
        text = call_gemini(session["history"])
    except Exception:
        session["history"].pop()  # წარუმატებელი მცდელობა ისტორიაში არ დარჩეს
        raise
    session["history"].append({"role": "model", "parts": [{"text": text}]})
    finished = END_MARKER in text
    return text.replace(END_MARKER, "").strip(), finished


def start_session() -> tuple[str, str]:
    """ქმნის ახალ სესიას და აბრუნებს (session_id, AI-ს მისალმება)."""
    session = {"history": [], "finished": False}
    reply, _ = ask(session, "გამარჯობა, მზად ვარ გასაუბრების დასაწყებად.")
    session_id = str(uuid.uuid4())
    sessions[session_id] = session
    return session_id, reply

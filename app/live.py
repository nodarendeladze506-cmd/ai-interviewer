"""LiveKit: access tokens for the browser and a shared secret for the voice agent (agent.py)."""

import secrets
from datetime import timedelta

from fastapi import Header, HTTPException

from app.config import END_MARKER, LIVEKIT_API_KEY, LIVEKIT_API_SECRET, LIVEKIT_URL

AGENT_NAME = "interviewer"

LIVE_RULES = f"""
=== ცოცხალი ხმოვანი ზარი (ეს წესები მთავარია) ===
- ეს არის ცოცხალი ხმოვანი საუბარი. შენი ყოველი სიტყვა ხმამაღლა წაიკითხება.
  არ გამოიყენო Markdown, ვარსკვლავები, სიები, ბრჭყალები და emoji.
- კითხვის ნომერი თქვი სიტყვებით, მაგალითად: "მეორე კითხვა ხუთიდან".
- ილაპარაკე მოკლედ: 1-3 წინადადება ერთ ჯერზე.
- თუ კანდიდატის სიტყვები გაუგებარია, თავაზიანად სთხოვე გაიმეოროს.
- მე-10 წესი აქ შეცვლილია: გასაუბრების ბოლოს შეფასება არ დაწერო და არ თქვა.
  მხოლოდ მადლობა გადაუხადე, უთხარი, რომ შეფასება ეკრანზე გამოჩნდება, დაემშვიდობე
  და ბოლოს დაწერე {END_MARKER}.
"""


def live_enabled() -> bool:
    return bool(LIVEKIT_URL and LIVEKIT_API_KEY and LIVEKIT_API_SECRET)


def candidate_identity(session_id: str) -> str:
    """The candidate's LiveKit identity; the agent listens only to this participant."""
    return f"candidate-{session_id[:8]}"


def create_token(room: str, identity: str) -> str:
    """Token that lets the browser join one room, publish only mic and camera, and asks LiveKit to send our agent there."""
    from livekit import api

    grants = api.VideoGrants(
        room_join=True,
        room=room,
        can_publish_sources=["microphone", "camera"],
        can_publish_data=False,
    )
    return (
        api.AccessToken(LIVEKIT_API_KEY, LIVEKIT_API_SECRET)
        .with_identity(identity)
        .with_name("კანდიდატი")
        .with_ttl(timedelta(hours=1))
        .with_grants(grants)
        .with_room_config(api.RoomConfiguration(agents=[api.RoomAgentDispatch(agent_name=AGENT_NAME)]))
        .to_jwt()
    )


def require_agent(x_agent_secret: str = Header(default="")) -> None:
    """Only agent.py knows LIVEKIT_API_SECRET, so only it can call the /live/agent/... endpoints."""
    if not LIVEKIT_API_SECRET:
        raise HTTPException(status_code=503, detail="LiveKit არ არის დაყენებული (.env).")
    given = x_agent_secret.encode("utf-8")
    if not given or not secrets.compare_digest(given, LIVEKIT_API_SECRET.encode("utf-8")):
        raise HTTPException(status_code=401, detail="არასწორი აგენტის გასაღები.")

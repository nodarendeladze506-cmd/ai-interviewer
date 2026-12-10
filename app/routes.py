"""API routes: /start and /chat."""

from fastapi import APIRouter, HTTPException

from app.interview import ask, sessions, start_session
from app.schemas import ChatRequest, ChatResponse, StartResponse

router = APIRouter()


@router.post("/start", response_model=StartResponse)
def start():
    session_id, reply = start_session()
    return StartResponse(session_id=session_id, reply=reply)


@router.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest):
    session = sessions.get(req.session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="სესია ვერ მოიძებნა. დაიწყეთ ახალი გასაუბრება.")
    if session["finished"]:
        raise HTTPException(status_code=400, detail="გასაუბრება უკვე დასრულებულია.")
    message = req.message.strip()
    if not message:
        raise HTTPException(status_code=400, detail="შეტყობინება ცარიელია.")

    reply, finished = ask(session, message)
    session["finished"] = finished
    return ChatResponse(reply=reply, is_finished=finished)

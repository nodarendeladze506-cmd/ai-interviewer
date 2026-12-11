"""API routes: /sample-vacancy, /start, /chat, /transcribe, /speak, /candidates, /candidates/search."""

from fastapi import APIRouter, BackgroundTasks, HTTPException, Response

from app.config import MAX_AUDIO_BYTES, SAMPLE_VACANCY
from app.cv import extract_cv_text
from app.interview import ask, sessions, start_session
from app.schemas import (
    ChatRequest,
    ChatResponse,
    SearchRequest,
    SearchResponse,
    SpeakRequest,
    StartRequest,
    StartResponse,
    TranscribeRequest,
    TranscribeResponse,
)
from app.vector_store import explain_matches, list_candidates, save_interview, search_candidates
from app.voice import synthesize, transcribe

router = APIRouter()


def get_session(session_id: str) -> dict:
    session = sessions.get(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="სესია ვერ მოიძებნა. დაიწყეთ ახალი გასაუბრება.")
    return session


def save_safely(session_id: str, session: dict, evaluation: str) -> None:
    """Save to Chroma; an error here must not break the interview."""
    try:
        save_interview(session_id, session, evaluation)
    except Exception as exc:
        print(f"[Chroma] შენახვა ვერ მოხერხდა: {exc}")


@router.get("/sample-vacancy")
def sample_vacancy():
    return {"text": SAMPLE_VACANCY}


@router.post("/start", response_model=StartResponse)
def start(req: StartRequest):
    vacancy = req.vacancy.strip()
    if len(vacancy) < 30:
        raise HTTPException(status_code=400, detail="ვაკანსიის ტექსტი ძალიან მოკლეა.")
    cv_text = extract_cv_text(req.cv.name, req.cv.data) if req.cv else ""
    session_id, reply = start_session(vacancy, req.mode, cv_text)
    return StartResponse(session_id=session_id, reply=reply)


@router.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest, background: BackgroundTasks):
    session = get_session(req.session_id)
    if session["finished"]:
        raise HTTPException(status_code=400, detail="გასაუბრება უკვე დასრულებულია.")
    message = req.message.strip()
    if not message:
        raise HTTPException(status_code=400, detail="შეტყობინება ცარიელია.")

    reply, finished = ask(session, message)
    session["finished"] = finished
    if finished:
       
        background.add_task(save_safely, req.session_id, session, reply)
    return ChatResponse(reply=reply, is_finished=finished)


@router.post("/transcribe", response_model=TranscribeResponse)
def transcribe_audio(req: TranscribeRequest):
    session = get_session(req.session_id)
    if session["finished"]:
        raise HTTPException(status_code=400, detail="გასაუბრება უკვე დასრულებულია.")
    if not req.mime_type.startswith("audio/"):
        raise HTTPException(status_code=400, detail="არასწორი აუდიო ფორმატი.")
    if not req.audio or len(req.audio) * 3 // 4 > MAX_AUDIO_BYTES:
        raise HTTPException(status_code=400, detail="ჩანაწერი ცარიელია ან ზედმეტად გრძელია.")
    return TranscribeResponse(text=transcribe(req.audio, req.mime_type))


@router.post("/speak")
def speak(req: SpeakRequest):
    get_session(req.session_id)
    text = req.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="ტექსტი ცარიელია.")
    return Response(content=synthesize(text), media_type="audio/wav")


@router.get("/candidates")
def candidates():
    return {"candidates": list_candidates()}


@router.post("/candidates/search", response_model=SearchResponse)
def search(req: SearchRequest):
    vacancy = req.vacancy.strip()
    hits = search_candidates(vacancy, req.top_k, req.mode)
    summary = explain_matches(vacancy, hits) if hits else "შესაბამისი კანდიდატი ვერ მოიძებნა (ბაზაში ჯერ დასრულებული გასაუბრება არ არის)."
    return SearchResponse(results=hits, summary=summary)

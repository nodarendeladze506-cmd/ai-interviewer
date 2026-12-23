"""API routes: /sample-vacancy, /auth/config, /start, /chat, /transcribe, /speak, /candidates, /candidates/search, /metrics, /live."""

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response

from app.auth import optional_user, require_hr
from app.consents import record_consents
from app.config import LIVEKIT_URL, MAX_AUDIO_BYTES, SAMPLE_VACANCY, SUPABASE_PUBLISHABLE_KEY, SUPABASE_URL
from app.cv import extract_cv_text
from app.interview import ask, evaluate_live, new_session, reply_live, sessions, start_session
from app.live import LIVE_RULES, candidate_identity, create_token, live_enabled, require_agent
from app.metrics import record, record_wer, summary
from app.schemas import (
    ChatRequest,
    ChatResponse,
    E2ERequest,
    FocusRequest,
    LiveFinishRequest,
    LiveFinishResponse,
    LiveMetricsRequest,
    LiveReplyRequest,
    LiveReplyResponse,
    LiveStartRequest,
    LiveStartResponse,
    SearchRequest,
    SearchResponse,
    SpeakRequest,
    StartRequest,
    StartResponse,
    TranscribeRequest,
    TranscribeResponse,
    WerRequest,
    WerResponse,
)
from app.vector_store import explain_matches, list_candidates, save_interview, search_candidates, storage_name
from app.voice import synthesize, transcribe

router = APIRouter()


def check_audio(audio: str, mime_type: str) -> None:
    if not mime_type.startswith("audio/"):
        raise HTTPException(status_code=400, detail="არასწორი აუდიო ფორმატი.")
    if not audio or len(audio) * 3 // 4 > MAX_AUDIO_BYTES:
        raise HTTPException(status_code=400, detail="ჩანაწერი ცარიელია ან ზედმეტად გრძელია.")


def get_session(session_id: str) -> dict:
    session = sessions.get(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="სესია ვერ მოიძებნა. დაიწყეთ ახალი გასაუბრება.")
    return session


def attach_candidate(session_id: str, session: dict, user: dict | None, consent: bool) -> None:
    """Keep the signed-in candidate's name and e-mail with the interview, only if they agreed."""
    if user is None:
        return
    stored = record_consents(session_id, {"contact": consent})
    if consent and stored:
        meta = user.get("user_metadata") or {}
        session["candidate"] = {
            "id": str(user.get("sub", "")),
            "name": str(meta.get("name", "")).strip()[:80],
            "email": str(user.get("email", "")).strip()[:120],
        }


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
def start(req: StartRequest, user: dict | None = Depends(optional_user)):
    vacancy = req.vacancy.strip()
    if len(vacancy) < 30:
        raise HTTPException(status_code=400, detail="ვაკანსიის ტექსტი ძალიან მოკლეა.")
    cv_text = extract_cv_text(req.cv.name, req.cv.data) if req.cv else ""
    session_id, reply = start_session(vacancy, req.mode, cv_text)
    attach_candidate(session_id, sessions[session_id], user, req.contact_consent)
    return StartResponse(session_id=session_id, reply=reply)


@router.get("/auth/config")
def auth_config():
    """Public Supabase settings for the HR sign-in in the browser (the publishable key is meant to be public)."""
    return {"enabled": bool(SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY), "url": SUPABASE_URL, "key": SUPABASE_PUBLISHABLE_KEY}


@router.post("/focus")
def focus(req: FocusRequest):
    """Remember the latest page-leave counters; they are saved together with the interview."""
    session = get_session(req.session_id)
    if req.longest > req.seconds:
        raise HTTPException(status_code=400, detail="არასწორი მონაცემები.")
    session["focus"] = {"leaves": req.leaves, "seconds": req.seconds, "longest": req.longest}
    return {"ok": True}


@router.get("/live/status")
def live_status():
    return {"enabled": live_enabled()}


@router.post("/live/start", response_model=LiveStartResponse)
def live_start(req: LiveStartRequest, user: dict | None = Depends(optional_user)):
    if not live_enabled():
        raise HTTPException(status_code=503, detail="LiveKit არ არის დაყენებული (LIVEKIT_URL, LIVEKIT_API_KEY, LIVEKIT_API_SECRET .env-ში).")
    vacancy = req.vacancy.strip()
    if len(vacancy) < 30:
        raise HTTPException(status_code=400, detail="ვაკანსიის ტექსტი ძალიან მოკლეა.")
    cv_text = extract_cv_text(req.cv.name, req.cv.data) if req.cv else ""
    session_id, session = new_session(vacancy, req.mode, cv_text, live=True)
    stored = record_consents(session_id, {"video": req.video_consent, "voice": req.voice_consent})
    session["voice_consent"] = req.voice_consent and stored
    attach_candidate(session_id, session, user, req.contact_consent)
    token = create_token(room=session_id, identity=candidate_identity(session_id))
    return LiveStartResponse(session_id=session_id, url=LIVEKIT_URL, token=token)


@router.get("/live/agent/session/{session_id}", dependencies=[Depends(require_agent)])
def live_agent_session(session_id: str):
    session = get_session(session_id)
    return {
        "instruction": session["instruction"] + LIVE_RULES,
        "finished": session["finished"],
        "candidate_identity": candidate_identity(session_id),
        "voice_consent": session.get("voice_consent", False),
    }


@router.post("/live/agent/reply", response_model=LiveReplyResponse, dependencies=[Depends(require_agent)])
def live_agent_reply(req: LiveReplyRequest):
    session = get_session(req.session_id)
    if session["finished"]:
        raise HTTPException(status_code=400, detail="გასაუბრება უკვე დასრულებულია.")
    text = reply_live(session, [m.model_dump() for m in req.messages], LIVE_RULES)
    return LiveReplyResponse(text=text)


@router.post("/live/agent/finish", response_model=LiveFinishResponse, dependencies=[Depends(require_agent)])
def live_agent_finish(req: LiveFinishRequest, background: BackgroundTasks):
    session = get_session(req.session_id)
    if session["finished"]:
        raise HTTPException(status_code=400, detail="გასაუბრება უკვე დასრულებულია.")
    evaluation = evaluate_live(session, [t.model_dump() for t in req.transcript])
    background.add_task(save_safely, req.session_id, session, evaluation)
    return LiveFinishResponse(evaluation=evaluation)


@router.post("/live/agent/metrics", dependencies=[Depends(require_agent)])
def live_agent_metrics(req: LiveMetricsRequest):
    for item in req.items:
        record(item.stage, item.ms, "LiveKit")
    return {"ok": True}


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
    check_audio(req.audio, req.mime_type)
    return TranscribeResponse(text=transcribe(req.audio, req.mime_type))


@router.post("/speak")
def speak(req: SpeakRequest):
    get_session(req.session_id)
    text = req.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="ტექსტი ცარიელია.")
    return Response(content=synthesize(text), media_type="audio/wav")


@router.get("/candidates", dependencies=[Depends(require_hr)])
def candidates():
    return {"storage": storage_name(), "candidates": list_candidates()}


@router.post("/candidates/search", response_model=SearchResponse, dependencies=[Depends(require_hr)])
def search(req: SearchRequest):
    vacancy = req.vacancy.strip()
    hits = search_candidates(vacancy, req.top_k, req.mode)
    summary = explain_matches(vacancy, hits) if hits else "შესაბამისი კანდიდატი ვერ მოიძებნა (ბაზაში ჯერ დასრულებული გასაუბრება არ არის)."
    return SearchResponse(results=hits, summary=summary)


@router.get("/metrics")
def metrics():
    return summary()


@router.post("/metrics/e2e")
def metrics_e2e(req: E2ERequest):
    record(req.stage, req.ms)
    return {"ok": True}


@router.post("/metrics/wer", response_model=WerResponse, dependencies=[Depends(require_hr)])
def metrics_wer(req: WerRequest):
    check_audio(req.audio, req.mime_type)
    hypothesis = transcribe(req.audio, req.mime_type)
    item = record_wer(req.reference, hypothesis)
    return WerResponse(**{k: item[k] for k in ("reference", "hypothesis", "errors", "words", "wer")})

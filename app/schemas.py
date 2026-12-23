"""Request and response models (Pydantic)."""

from typing import Literal

from pydantic import BaseModel, Field


class CvFile(BaseModel):
    name: str = Field(max_length=255)
    data: str


class StartRequest(BaseModel):
    vacancy: str = Field(min_length=30, max_length=10000)
    mode: Literal["technical", "intro"] = "technical"
    cv: CvFile | None = None
    contact_consent: bool = False


class StartResponse(BaseModel):
    session_id: str
    reply: str


class ChatRequest(BaseModel):
    session_id: str
    message: str


class FocusRequest(BaseModel):
    """How often and how long the candidate left the interview page (counted by the browser)."""

    session_id: str
    leaves: int = Field(ge=0, le=1000)
    seconds: int = Field(ge=0, le=36000)
    longest: int = Field(ge=0, le=36000)


class ChatResponse(BaseModel):
    reply: str
    is_finished: bool


class TranscribeRequest(BaseModel):
    session_id: str
    audio: str
    mime_type: str = "audio/wav"


class TranscribeResponse(BaseModel):
    text: str


class SpeakRequest(BaseModel):
    session_id: str
    text: str = Field(max_length=3000)


class E2ERequest(BaseModel):
    stage: Literal["e2e", "e2e_text"] = "e2e"
    ms: float = Field(ge=0, le=300000)


class WerRequest(BaseModel):
    reference: str = Field(min_length=1, max_length=500)
    audio: str
    mime_type: str = "audio/wav"


class WerResponse(BaseModel):
    reference: str
    hypothesis: str
    errors: int
    words: int
    wer: float


class SearchRequest(BaseModel):
    vacancy: str = Field(min_length=30, max_length=10000)
    top_k: int = Field(default=5, ge=1, le=10)
    mode: Literal["technical", "intro"] | None = None


class CandidateHit(BaseModel):
    id: str
    label: str
    vacancy: str
    mode: str
    score: float
    similarity: float
    created_at: str
    focus_leaves: int = 0
    focus_seconds: int = 0
    focus_longest: int = 0
    candidate_name: str = ""
    candidate_email: str = ""


class SearchResponse(BaseModel):
    results: list[CandidateHit]
    summary: str


class LiveStartRequest(StartRequest):
    """The live call also carries the candidate's consents (both off unless ticked)."""

    video_consent: bool = False
    voice_consent: bool = False


class LiveStartResponse(BaseModel):
    session_id: str
    url: str
    token: str


class LiveTurn(BaseModel):
    role: Literal["user", "assistant"]
    text: str = Field(max_length=5000)


class LiveFinishRequest(BaseModel):
    session_id: str
    transcript: list[LiveTurn] = Field(max_length=200)


class LiveReplyRequest(BaseModel):
    session_id: str
    messages: list[LiveTurn] = Field(max_length=400)


class LiveReplyResponse(BaseModel):
    text: str


class LiveFinishResponse(BaseModel):
    evaluation: str


class LiveMetric(BaseModel):
    stage: Literal["lk_eou", "lk_asr", "lk_ttft", "lk_tts", "lk_e2e"]
    ms: float = Field(ge=0, le=300000)


class LiveMetricsRequest(BaseModel):
    items: list[LiveMetric] = Field(max_length=50)

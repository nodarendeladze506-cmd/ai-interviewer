"""Request and response models (Pydantic)."""

from pydantic import BaseModel, Field


class StartResponse(BaseModel):
    session_id: str
    reply: str


class ChatRequest(BaseModel):
    session_id: str
    message: str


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

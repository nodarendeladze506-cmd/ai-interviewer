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

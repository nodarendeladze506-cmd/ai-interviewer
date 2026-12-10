"""მოთხოვნისა და პასუხის მოდელები (Pydantic)."""

from pydantic import BaseModel


class StartResponse(BaseModel):
    session_id: str
    reply: str


class ChatRequest(BaseModel):
    session_id: str
    message: str


class ChatResponse(BaseModel):
    reply: str
    is_finished: bool

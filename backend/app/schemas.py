import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(Out):
    id: uuid.UUID
    name: str
    email: str
    role: str


class UserIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+$", max_length=200)
    password: str = Field(min_length=10, max_length=128)
    role: Literal["atendente", "admin"] = "atendente"


class ChatIn(BaseModel):
    message: str = Field(min_length=3, max_length=2000)
    conversation_id: uuid.UUID | None = None


class MessageOut(Out):
    id: uuid.UUID
    role: str
    content: str
    payload: dict[str, Any] | None
    useful: bool | None = None


class ChatOut(BaseModel):
    conversation_id: uuid.UUID
    question: MessageOut
    reply: MessageOut


class ConversationOut(Out):
    id: uuid.UUID
    title: str
    updated_at: datetime


class ConversationDetail(BaseModel):
    id: uuid.UUID
    title: str
    messages: list[MessageOut]


class FeedbackIn(BaseModel):
    useful: bool
    comment: str | None = Field(default=None, max_length=1000)


class DocumentOut(BaseModel):
    id: uuid.UUID
    title: str
    source: str
    chunks: int
    created_at: datetime


class MetricsOut(BaseModel):
    questions: int
    answered_rate: float | None
    useful_rate: float | None
    feedback_count: int
    latency_p50_ms: int | None
    latency_p95_ms: int | None
    tokens: int
    cost: float
    by_category: dict[str, int]

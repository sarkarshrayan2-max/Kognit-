from typing import Any, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


class MessageItem(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=8000)


class ChatRequest(BaseModel):
    query: str = Field(min_length=1, max_length=4000)
    course_code: str = Field(min_length=1, max_length=50)
    session_id: Optional[str] = Field(
        default="default_session",
        min_length=1,
        max_length=128,
        pattern=r"^[a-zA-Z0-9._-]+$",
    )
    history: Optional[List[MessageItem]] = Field(
        default_factory=list,
        max_length=20,
    )
    top_k: Optional[int] = Field(default=3, ge=1, le=10)

    @field_validator("query", "course_code")
    @classmethod
    def strip_required(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be empty.")
        return cleaned


class Citation(BaseModel):
    source: Optional[str] = "Unknown"
    page: Optional[Any] = "?"
    score: float
    excerpt: Optional[str] = None


class ChatResponse(BaseModel):
    answer: str
    crag_decision: str
    citations: List[Citation]
    model_used: str
    standalone_query: Optional[str] = None

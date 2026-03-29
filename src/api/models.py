"""API Models — request/response schemas."""

from pydantic import BaseModel, Field
from datetime import datetime


class ChatRequest(BaseModel):
    """Chat request from Copilot Studio or a client app."""

    message: str = Field(..., description="The user's HR question", min_length=1)
    conversation_id: str | None = Field(None, description="Conversation ID")
    user_email: str | None = Field(None, description="User email address")


class ChatResponse(BaseModel):
    """HR Agent response."""

    message: str = Field(..., description="Agent's answer")
    agent: str = Field(..., description="Which agent answered")
    sources: list[str] = Field(default_factory=list, description="Source documents")
    conversation_id: str | None = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class HealthResponse(BaseModel):
    """Health check response."""

    status: str = "healthy"
    version: str = "1.0.0"

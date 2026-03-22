"""API Models - Request/response şemaları."""

from pydantic import BaseModel, Field
from datetime import datetime


class ChatRequest(BaseModel):
    """Copilot Studio veya client'tan gelen chat isteği."""

    message: str = Field(..., description="Kullanıcının İK sorusu", min_length=1)
    conversation_id: str | None = Field(None, description="Konuşma ID")
    user_email: str | None = Field(None, description="Kullanıcı e-posta adresi")


class ChatResponse(BaseModel):
    """HR Agent cevabı."""

    message: str = Field(..., description="Agent'ın cevabı")
    agent: str = Field(..., description="Hangi agent cevapladı")
    sources: list[str] = Field(default_factory=list, description="Kaynak dokümanlar")
    conversation_id: str | None = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class HealthResponse(BaseModel):
    """Health check."""

    status: str = "healthy"
    version: str = "1.0.0"

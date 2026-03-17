"""API Models - Pydantic models for request/response schemas.

These models define the contract for the REST API that integrates
with Copilot Studio custom connectors.
"""

from pydantic import BaseModel, Field
from datetime import datetime


# --- Request Models ---


class ChatRequest(BaseModel):
    """Incoming chat request from Copilot Studio or client app."""

    message: str = Field(..., description="The user's HR question", min_length=1)
    conversation_id: str | None = Field(
        None, description="Conversation ID for multi-turn context"
    )
    user_id: str | None = Field(None, description="User identifier")
    metadata: dict | None = Field(None, description="Additional request metadata")


class IndexRequest(BaseModel):
    """Request to trigger document indexing."""

    container: str | None = Field(None, description="Override storage container name")
    category_filter: str | None = Field(
        None, description="Only index documents matching this category"
    )


# --- Response Models ---


class SourceReference(BaseModel):
    """A source document reference."""

    title: str
    source_file: str = ""


class ChatResponse(BaseModel):
    """Response from the HR Agent."""

    message: str = Field(..., description="The agent's answer")
    agent: str = Field(..., description="Which agent handled the query")
    sources: list[str] = Field(
        default_factory=list, description="Source documents cited"
    )
    confidence: float = Field(0.0, description="Confidence score 0-1")
    conversation_id: str | None = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class HealthResponse(BaseModel):
    """Health check response."""

    status: str = "healthy"
    version: str = "1.0.0"
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class ErrorResponse(BaseModel):
    """Error response."""

    error: str
    detail: str | None = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)

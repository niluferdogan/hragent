"""API Models — request/response schemas."""

from pydantic import BaseModel, Field
from datetime import datetime
from typing import Literal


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


# --- Leave API models ---

class LeaveBalanceRequest(BaseModel):
    """Request leave balance for an employee."""
    user_email: str = Field(..., description="Employee email address")


class LeaveBalanceResponse(BaseModel):
    """Leave balance response."""
    user_email: str
    annual_used: int = 0
    personal_used: int = 0
    sick_used: int = 0
    annual_remaining: int = 0
    personal_remaining: int = 0
    sick_remaining: int = 0
    message: str = ""


class CreateLeaveRequest(BaseModel):
    """Create a new leave request."""
    user_email: str = Field(..., description="Employee email address")
    leave_type: Literal["annual", "personal", "sick"] = Field(..., description="Type of leave")
    start_date: str = Field(..., description="Start date in YYYY-MM-DD format")
    end_date: str = Field(..., description="End date in YYYY-MM-DD format")
    reason: str = Field(default="", description="Reason for leave")


class CreateLeaveResponse(BaseModel):
    """Create leave response."""
    success: bool
    message: str
    leave_id: str | None = None


class LeaveHistoryRequest(BaseModel):
    """Request leave history for an employee."""
    user_email: str = Field(..., description="Employee email address")


class LeaveHistoryResponse(BaseModel):
    """Leave history response."""
    user_email: str
    records: list[dict] = Field(default_factory=list)
    message: str = ""

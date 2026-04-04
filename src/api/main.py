"""FastAPI — HR Agent REST API.

For Copilot Studio custom connector or direct client integrations.

Endpoints:
- POST /api/chat            → Main chat endpoint (HR Knowledge + Leave via orchestrator)
- GET  /api/health          → Health check
- POST /api/index           → Trigger document indexing
- POST /api/leave/balance   → Get leave balance
- POST /api/leave/request   → Create leave request
- POST /api/leave/history   → Get leave history
"""

import uuid
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from src.agents.orchestrator import OrchestratorAgent
from src.agents.leave_agent import LeaveAgent
from src.api.models import (
    ChatRequest, ChatResponse, HealthResponse,
    LeaveBalanceRequest, LeaveBalanceResponse,
    CreateLeaveRequest, CreateLeaveResponse,
    LeaveHistoryRequest, LeaveHistoryResponse,
)

logger = structlog.get_logger()

orchestrator: OrchestratorAgent | None = None
leave_agent: LeaveAgent | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global orchestrator, leave_agent
    logger.info("Starting HR Agent API...")
    orchestrator = OrchestratorAgent()
    leave_agent = LeaveAgent()
    yield
    logger.info("Shutting down...")
    if orchestrator:
        await orchestrator.close()


app = FastAPI(
    title="HR Agent API",
    description="HR Agent — Copilot Studio integration",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health", response_model=HealthResponse)
async def health_check():
    return HealthResponse()


@app.post("/api/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """Main chat endpoint — routes to the Orchestrator."""
    if not orchestrator:
        raise HTTPException(status_code=503, detail="Agent not ready")

    try:
        context = {
            "conversation_id": request.conversation_id or str(uuid.uuid4()),
            "user_email": request.user_email or "",
        }

        result = await orchestrator.process(query=request.message, context=context)

        return ChatResponse(
            message=result.content,
            agent=result.agent_name,
            sources=result.sources,
            conversation_id=context["conversation_id"],
        )
    except Exception as e:
        logger.error("Chat failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/leave/balance", response_model=LeaveBalanceResponse)
async def get_leave_balance(request: LeaveBalanceRequest):
    """Get leave balance for an employee."""
    if not leave_agent:
        raise HTTPException(status_code=503, detail="Agent not ready")
    try:
        result = await leave_agent.dataverse_tool.get_leave_balance(request.user_email)
        return LeaveBalanceResponse(
            user_email=request.user_email,
            annual_used=result.get("annual_used", 0),
            personal_used=result.get("personal_used", 0),
            sick_used=result.get("sick_used", 0),
            annual_remaining=result.get("annual_remaining", 0),
            personal_remaining=result.get("personal_remaining", 0),
            sick_remaining=result.get("sick_remaining", 0),
            message=result.get("message", ""),
        )
    except Exception as e:
        logger.error("Leave balance failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/leave/request", response_model=CreateLeaveResponse)
async def create_leave_request(request: CreateLeaveRequest):
    """Create a new leave request in Dataverse."""
    if not leave_agent:
        raise HTTPException(status_code=503, detail="Agent not ready")
    try:
        result = await leave_agent.dataverse_tool.create_leave_request(
            employee_email=request.user_email,
            leave_type=request.leave_type,
            start_date=request.start_date,
            end_date=request.end_date,
            reason=request.reason,
        )
        return CreateLeaveResponse(
            success=result.get("success", False),
            message=result.get("message", ""),
            leave_id=result.get("leave_id"),
        )
    except Exception as e:
        logger.error("Create leave request failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/leave/history", response_model=LeaveHistoryResponse)
async def get_leave_history(request: LeaveHistoryRequest):
    """Get leave history for an employee."""
    if not leave_agent:
        raise HTTPException(status_code=503, detail="Agent not ready")
    try:
        result = await leave_agent.dataverse_tool.get_leave_history(request.user_email)
        return LeaveHistoryResponse(
            user_email=request.user_email,
            records=result.get("records", []),
            message=result.get("message", ""),
        )
    except Exception as e:
        logger.error("Leave history failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/index")
async def trigger_indexing():
    """Index documents from Blob Storage into AI Search."""
    try:
        from src.indexer.index_documents import index_documents
        await index_documents()
        return {"status": "success", "message": "Indexing completed"}
    except Exception as e:
        logger.error("Indexing failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))

"""FastAPI application - REST API for the HR Agent.

This API serves as the integration point for:
- Microsoft Copilot Studio (via custom connector / HTTP action)
- Azure AI Foundry (via hosted agent endpoint)
- Direct client applications

Endpoints:
- POST /api/chat - Main chat endpoint for HR queries
- GET  /api/health - Health check
- POST /api/index - Trigger document re-indexing
"""

import uuid
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from src.agents.orchestrator import OrchestratorAgent
from src.api.models import (
    ChatRequest,
    ChatResponse,
    HealthResponse,
    ErrorResponse,
)

logger = structlog.get_logger()

# Global orchestrator instance
orchestrator: OrchestratorAgent | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown lifecycle."""
    global orchestrator
    logger.info("Starting HR Agent API...")
    orchestrator = OrchestratorAgent()
    yield
    logger.info("Shutting down HR Agent API...")
    if orchestrator:
        await orchestrator.close()


app = FastAPI(
    title="HR Agent API",
    description="Enterprise HR Agent with agent-to-agent orchestration and RAG",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS middleware for Copilot Studio / Foundry integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Restrict in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint for container orchestration."""
    return HealthResponse()


@app.post(
    "/api/chat",
    response_model=ChatResponse,
    responses={500: {"model": ErrorResponse}},
)
async def chat(request: ChatRequest):
    """Process an HR query through the orchestrator agent.

    This endpoint is designed to be called from:
    - Copilot Studio custom connector (HTTP action)
    - Azure AI Foundry hosted agent
    - Any REST client

    The orchestrator will:
    1. Classify the query intent
    2. Route to the appropriate sub-agent (Policy, Benefits, Onboarding, Leave)
    3. Perform RAG search on relevant HR documents
    4. Return a cited answer
    """
    if not orchestrator:
        raise HTTPException(status_code=503, detail="Agent not initialized")

    try:
        logger.info(
            "Received chat request",
            user=request.user_id,
            conversation=request.conversation_id,
        )

        context = {
            "conversation_id": request.conversation_id or str(uuid.uuid4()),
            "user_id": request.user_id,
            "metadata": request.metadata or {},
        }

        result = await orchestrator.process(
            query=request.message,
            context=context,
        )

        return ChatResponse(
            message=result.content,
            agent=result.agent_name,
            sources=result.sources,
            confidence=result.confidence,
            conversation_id=context["conversation_id"],
        )

    except Exception as e:
        logger.error("Chat request failed", error=str(e))
        raise HTTPException(
            status_code=500,
            detail=f"Failed to process query: {str(e)}",
        )


@app.post("/api/index")
async def trigger_indexing():
    """Trigger re-indexing of HR documents from Blob Storage.

    This runs the document processing pipeline:
    1. List documents in Blob Storage
    2. Extract text from PDF/Word files
    3. Chunk and index into Azure AI Search
    """
    try:
        from src.indexer.index_documents import index_documents

        await index_documents()
        return {"status": "success", "message": "Indexing completed"}
    except Exception as e:
        logger.error("Indexing failed", error=str(e))
        raise HTTPException(
            status_code=500,
            detail=f"Indexing failed: {str(e)}",
        )

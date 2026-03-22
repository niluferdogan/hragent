"""FastAPI - HR Agent REST API.

Copilot Studio custom connector veya doğrudan client'lar için.

Endpoints:
- POST /api/chat   → Ana chat endpoint
- GET  /api/health → Health check
- POST /api/index  → Doküman indeksleme tetikle
"""

import uuid
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from src.agents.orchestrator import OrchestratorAgent
from src.api.models import ChatRequest, ChatResponse, HealthResponse

logger = structlog.get_logger()

orchestrator: OrchestratorAgent | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global orchestrator
    logger.info("Starting HR Agent API...")
    orchestrator = OrchestratorAgent()
    yield
    logger.info("Shutting down...")
    if orchestrator:
        await orchestrator.close()


app = FastAPI(
    title="HR Agent API",
    description="İK Agent — Copilot Studio entegrasyonu",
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
    """Ana chat endpoint — Orchestrator'a yönlendirir."""
    if not orchestrator:
        raise HTTPException(status_code=503, detail="Agent hazır değil")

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


@app.post("/api/index")
async def trigger_indexing():
    """Blob Storage'daki dokümanları AI Search'e indeksle."""
    try:
        from src.indexer.index_documents import index_documents
        await index_documents()
        return {"status": "success", "message": "İndeksleme tamamlandı"}
    except Exception as e:
        logger.error("Indexing failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))

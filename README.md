# 🧑‍💼 HR Agent — Copilot Studio

Python ile geliştirilmiş İK Agent'ı. **Copilot Studio** veya **Azure AI Foundry** ile entegre çalışır.

## Mimari

```
┌─────────────────────────────────────────────┐
│         Copilot Studio / Client App         │
└──────────────────┬──────────────────────────┘
                   │ POST /api/chat
┌──────────────────▼──────────────────────────┐
│          FastAPI  (Container Apps)           │
└──────────────────┬──────────────────────────┘
                   │
┌──────────────────▼──────────────────────────┐
│          🤖 Orchestrator Agent              │
│     (LLM ile intent sınıflandırma)          │
├─────────────────┬───────────────────────────┤
│                 │                           │
▼                 ▼                           │
┌──────────┐  ┌──────────────┐               │
│ 📚 HR    │  │ 🏖️ Leave     │               │
│ Knowledge│  │    Agent     │               │
│  Agent   │  │              │               │
└────┬─────┘  └──────┬───────┘               │
     │               │                       │
     ▼               ▼                       │
┌──────────┐  ┌──────────────┐               │
│ Azure AI │  │  Microsoft   │               │
│ Search   │  │  Dataverse   │               │
│ (RAG)    │  │  (İzin CRUD) │               │
└────┬─────┘  └──────────────┘               │
     │                                       │
     ▼                                       │
┌──────────┐                                 │
│ Azure    │                                 │
│ Blob     │                                 │
│ Storage  │                                 │
│ (PDF/    │                                 │
│  Word)   │                                 │
└──────────┘                                 │
```

## Özellikler

| Özellik | Açıklama |
|---------|----------|
| **Agent-to-Agent** | Orchestrator → HR Knowledge + Leave Agent |
| **RAG** | Azure AI Search ile Employee Handbook üzerinden arama |
| **Unstructured Docs** | Blob Storage'dan PDF/Word okuma ve indeksleme |
| **İzin Yönetimi** | Dataverse üzerinden izin talebi, bakiye, geçmiş |
| **Client App** | Copilot Studio custom connector uyumlu REST API |

## Gereksinimler

- Python 3.11+
- Azure aboneliği (OpenAI, AI Search, Blob Storage)
- Microsoft Dataverse ortamı (izin yönetimi için)

## Hızlı Başlangıç

```bash
# 1. Ortam kur
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 2. Environment variables ayarla
cp .env.sample .env   # .env dosyasını düzenle

# 3. Dokümanları indeksle
python -m src.indexer.index_documents

# 4. Lokal çalıştır
uvicorn src.api.main:app --reload --port 8000

# 5. Azure'a deploy
azd up
```

## Proje Yapısı

```
hragent/
├── src/
│   ├── agents/
│   │   ├── base_agent.py          # Abstract base class
│   │   ├── orchestrator.py        # Ana agent (routing)
│   │   ├── hr_knowledge_agent.py  # RAG — Employee Handbook
│   │   └── leave_agent.py         # İzin yönetimi — Dataverse
│   ├── tools/
│   │   ├── search_tool.py         # Azure AI Search
│   │   ├── document_tool.py       # Blob Storage PDF/Word
│   │   └── dataverse_tool.py      # Dataverse Web API
│   ├── indexer/
│   │   ├── document_processor.py  # Chunk + kategorileme
│   │   └── index_documents.py     # İndeksleme pipeline
│   ├── api/
│   │   ├── main.py                # FastAPI endpoints
│   │   └── models.py              # Request/response
│   └── config.py                  # Settings
├── infra/                         # Bicep IaC
├── tests/                         # Unit tests
├── data/sample/                   # Örnek dokümanlar
├── azure.yaml                     # azd config
└── Dockerfile
```

# 🧑‍💼 HR Agent for Copilot Studio

An enterprise-grade HR Agent built programmatically with Python, designed to integrate with **Microsoft Copilot Studio** and **Azure AI Foundry**. Features agent-to-agent orchestration, RAG with Azure AI Search, and unstructured document processing.

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                   Copilot Studio / Foundry              │
│                    (Client Application)                  │
└─────────────────┬───────────────────────────────────────┘
                  │  HTTP / API
┌─────────────────▼───────────────────────────────────────┐
│              FastAPI Gateway (Azure Container Apps)       │
│                    /api/chat                              │
└─────────────────┬───────────────────────────────────────┘
                  │
┌─────────────────▼───────────────────────────────────────┐
│              HR Orchestrator Agent                        │
│   Routes queries to specialized sub-agents               │
├──────────┬──────────┬──────────┬────────────────────────┤
│ Policy   │ Benefits │ Onboard  │ Leave                   │
│ Agent    │ Agent    │ Agent    │ Agent                   │
└──────────┴──────────┴──────────┴────────────────────────┘
       │                    │
       ▼                    ▼
┌──────────────┐   ┌──────────────────┐
│ Azure AI     │   │ Azure Blob       │
│ Search (RAG) │   │ Storage (Docs)   │
└──────────────┘   └──────────────────┘
```

## Features

| Feature | Description |
|---------|-------------|
| **Agent-to-Agent** | Orchestrator routes to Policy, Benefits, Onboarding, and Leave agents |
| **RAG w/ AI Search** | Retrieval-augmented generation using Azure AI Search vector index |
| **Unstructured Docs** | Process Word (.docx) and PDF files from Azure Blob Storage |
| **Client App** | REST API compatible with Copilot Studio custom connectors |
| **Git Repo** | Full CI/CD with GitHub Actions, Bicep IaC, and azd support |

## Prerequisites

- Python 3.11+
- [Azure Developer CLI (azd)](https://learn.microsoft.com/azure/developer/azure-developer-cli/install-azd)
- Azure subscription with access to:
  - Azure OpenAI (gpt-4.1 or gpt-4o)
  - Azure AI Search
  - Azure Blob Storage
  - Azure Container Apps

## Quick Start

### 1. Clone and configure
```bash
azd init
azd auth login
```

### 2. Set up Python environment
```bash
python -m venv .venv
source .venv/bin/activate  # macOS/Linux
pip install -r requirements.txt
```

### 3. Configure environment
```bash
cp .env.sample .env
# Edit .env with your Azure resource endpoints
```

### 4. Index HR documents
```bash
python -m src.indexer.index_documents
```

### 5. Run locally
```bash
uvicorn src.api.main:app --reload --port 8000
```

### 6. Deploy to Azure
```bash
azd up
```

## Environment Variables

| Variable | Description |
|----------|-------------|
| `AZURE_OPENAI_ENDPOINT` | Azure OpenAI service endpoint |
| `AZURE_OPENAI_DEPLOYMENT` | Model deployment name (e.g., gpt-4.1) |
| `AZURE_OPENAI_API_VERSION` | API version (e.g., 2024-12-01-preview) |
| `AZURE_SEARCH_ENDPOINT` | Azure AI Search endpoint |
| `AZURE_SEARCH_INDEX_NAME` | Search index name for HR documents |
| `AZURE_STORAGE_ACCOUNT_URL` | Blob Storage account URL |
| `AZURE_STORAGE_CONTAINER` | Blob container for HR documents |

## Project Structure

```
hragent/
├── .github/
│   ├── copilot-instructions.md
│   └── workflows/
│       └── ci.yml
├── infra/
│   ├── main.bicep
│   ├── main.parameters.json
│   └── modules/
│       ├── openai.bicep
│       ├── search.bicep
│       ├── storage.bicep
│       └── container-app.bicep
├── src/
│   ├── agents/
│   │   ├── __init__.py
│   │   ├── base_agent.py
│   │   ├── orchestrator.py
│   │   ├── policy_agent.py
│   │   ├── benefits_agent.py
│   │   ├── onboarding_agent.py
│   │   └── leave_agent.py
│   ├── tools/
│   │   ├── __init__.py
│   │   ├── search_tool.py
│   │   └── document_tool.py
│   ├── indexer/
│   │   ├── __init__.py
│   │   ├── index_documents.py
│   │   └── document_processor.py
│   ├── api/
│   │   ├── __init__.py
│   │   ├── main.py
│   │   └── models.py
│   └── config.py
├── data/
│   └── sample/
│       ├── hr_policy.pdf
│       └── benefits_guide.docx
├── tests/
│   ├── __init__.py
│   ├── test_orchestrator.py
│   └── test_tools.py
├── .env.sample
├── .gitignore
├── azure.yaml
├── Dockerfile
├── requirements.txt
└── README.md
```

## License
MIT

# HR Agent - Copilot Studio Agent

## Project Overview
An HR Agent built with Python and Azure AI, featuring:
- Agent-to-Agent orchestration (HR Knowledge Agent + Leave Agent)
- RAG with Azure AI Search for Employee Handbook queries
- Leave management via Microsoft Dataverse
- Unstructured document processing (Word, PDF) via Azure Blob Storage
- Client app integration with Microsoft Copilot Studio / Azure AI Foundry

## Tech Stack
- **Language**: Python 3.11+
- **AI SDK**: OpenAI Python SDK (Azure OpenAI)
- **Search**: Azure AI Search (hybrid vector + keyword)
- **Storage**: Azure Blob Storage
- **Leave Data**: Microsoft Dataverse
- **API**: FastAPI

## Project Structure
- `src/` - Main application source code
- `src/agents/` - Agent implementations (orchestrator, hr_knowledge, leave)
- `src/tools/` - Agent tools (search, document, dataverse)
- `src/indexer/` - Document indexing pipeline
- `src/api/` - FastAPI endpoints for Copilot Studio
- `data/` - Sample HR documents
- `tests/` - Unit and integration tests

## Development Rules
- Use managed identity for Azure authentication (DefaultAzureCredential)
- Never hardcode credentials; use environment variables or Key Vault
- Follow async patterns for all Azure SDK calls
- Use structured logging throughout
- All agents must implement the BaseAgent interface
- All code, comments, docstrings, and documentation must be in English

- @azure Rule - Use Azure Best Practices: When generating code for Azure, running terminal commands for Azure, or performing operations related to Azure, invoke your `azure_development-get_best_practices` tool if available.

# HR Agent - Copilot Studio Agent

## Project Overview
An HR Agent built with Python and Azure AI Foundry, featuring:
- Agent-to-Agent orchestration (Policy Agent, Benefits Agent, Onboarding Agent)
- RAG with Azure AI Search
- Unstructured document processing (Word, PDF) via Azure Blob Storage
- Client app integration with Microsoft Copilot Studio / Azure AI Foundry
- Infrastructure as Code with Bicep + Azure Developer CLI (azd)

## Tech Stack
- **Language**: Python 3.11+
- **AI SDK**: OpenAI Python SDK (Azure OpenAI)
- **Search**: Azure AI Search
- **Storage**: Azure Blob Storage
- **Document Processing**: Azure Document Intelligence
- **Infrastructure**: Bicep + azd
- **Deployment**: Azure Container Apps

## Project Structure
- `src/` - Main application source code
- `src/agents/` - Individual agent implementations
- `src/tools/` - Agent tools (search, document processing)
- `src/indexer/` - Document indexing pipeline
- `src/api/` - FastAPI endpoints for Copilot Studio
- `infra/` - Bicep infrastructure files
- `data/` - Sample HR documents
- `tests/` - Unit and integration tests

## Development Rules
- Use managed identity for Azure authentication (DefaultAzureCredential)
- Never hardcode credentials; use environment variables or Key Vault
- Follow async patterns for all Azure SDK calls
- Use structured logging throughout
- All agents must implement the BaseAgent interface

- @azure Rule - Use Azure Best Practices: When generating code for Azure, running terminal commands for Azure, or performing operations related to Azure, invoke your `azure_development-get_best_practices` tool if available.

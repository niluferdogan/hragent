"""HR Agent application configuration."""

from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Azure OpenAI
    azure_openai_endpoint: str = ""
    azure_openai_deployment: str = "gpt-41"
    azure_openai_api_version: str = "2024-12-01-preview"
    azure_openai_api_key: str = ""  # Optional: uses Managed Identity if empty

    # Azure AI Search (for RAG)
    azure_search_endpoint: str = ""
    azure_search_index_name: str = "hr-documents"
    azure_search_api_key: str = ""  # Optional: uses Managed Identity if empty

    # Azure Blob Storage (for documents)
    azure_storage_account_url: str = ""
    azure_storage_container: str = "hr-docs"

    # Microsoft Dataverse (for leave management)
    dataverse_url: str = ""  # e.g. https://org.crm.dynamics.com
    dataverse_client_id: str = ""   # Optional: App Registration client ID
    dataverse_client_secret: str = ""  # Optional: App Registration client secret
    dataverse_tenant_id: str = ""   # Optional: Azure AD tenant ID

    # Application
    log_level: str = "INFO"
    environment: str = "development"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()

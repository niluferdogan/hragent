"""HR Agent application configuration."""

from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Azure OpenAI
    azure_openai_endpoint: str = ""
    azure_openai_deployment: str = "gpt-4.1"
    azure_openai_api_version: str = "2024-12-01-preview"

    # Azure AI Search (RAG için)
    azure_search_endpoint: str = ""
    azure_search_index_name: str = "hr-documents"

    # Azure Blob Storage (dokümanlar için)
    azure_storage_account_url: str = ""
    azure_storage_container: str = "hr-docs"

    # Microsoft Dataverse (izin yönetimi için)
    dataverse_url: str = ""  # örn: https://org.crm.dynamics.com

    # Application
    log_level: str = "INFO"
    environment: str = "development"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()

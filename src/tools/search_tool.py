"""Search Tool - Azure AI Search integration for RAG.

Provides vector + keyword hybrid search over indexed HR documents.
Uses managed identity for authentication.
"""

import structlog
from azure.identity.aio import DefaultAzureCredential
from azure.search.documents.aio import SearchClient
from azure.search.documents.models import VectorizableTextQuery

from src.config import get_settings

logger = structlog.get_logger()


class SearchTool:
    """Azure AI Search tool for retrieving relevant HR documents."""

    def __init__(self):
        self.settings = get_settings()
        self._client: SearchClient | None = None
        self._credential: DefaultAzureCredential | None = None

    async def _get_client(self) -> SearchClient:
        """Lazily initialize Azure AI Search client."""
        if self._client is None:
            if self.settings.azure_search_api_key:
                from azure.core.credentials import AzureKeyCredential
                self._client = SearchClient(
                    endpoint=self.settings.azure_search_endpoint,
                    index_name=self.settings.azure_search_index_name,
                    credential=AzureKeyCredential(self.settings.azure_search_api_key),
                )
            else:
                self._credential = DefaultAzureCredential()
                self._client = SearchClient(
                    endpoint=self.settings.azure_search_endpoint,
                    index_name=self.settings.azure_search_index_name,
                    credential=self._credential,
                )
        return self._client

    async def search(
        self,
        query: str,
        filter_category: str | None = None,
        top: int = 5,
    ) -> list[dict]:
        """Perform hybrid search (vector + keyword) on HR documents.

        Args:
            query: The search query text.
            filter_category: Optional category filter (policy, benefits, onboarding, leave).
            top: Maximum number of results to return.

        Returns:
            List of search results with title, content, and metadata.
        """
        logger.info(
            "Searching HR documents",
            query=query[:100],
            category=filter_category,
            top=top,
        )

        client = await self._get_client()

        # Build hybrid search with vector query
        vector_query = VectorizableTextQuery(
            text=query,
            k_nearest_neighbors=top,
            fields="content_vector",
        )

        # Build OData filter for category
        search_filter = None
        if filter_category:
            search_filter = f"category eq '{filter_category}'"

        results = await client.search(
            search_text=query,
            vector_queries=[vector_query],
            filter=search_filter,
            top=top,
            select=["title", "content", "category", "source_file", "chunk_id"],
        )

        documents = []
        async for result in results:
            documents.append(
                {
                    "title": result.get("title", "Unknown"),
                    "content": result.get("content", ""),
                    "category": result.get("category", ""),
                    "source_file": result.get("source_file", ""),
                    "score": result.get("@search.score", 0.0),
                }
            )

        logger.info("Search completed", results_count=len(documents))
        return documents

    async def close(self):
        """Clean up async resources."""
        if self._client:
            await self._client.close()
        if self._credential:
            await self._credential.close()

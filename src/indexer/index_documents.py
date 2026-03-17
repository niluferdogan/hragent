"""Index Documents - Pipeline to process and index HR documents into AI Search.

This script:
1. Lists documents from Azure Blob Storage (PDF, Word)
2. Extracts text content
3. Chunks the text with overlap
4. Creates/updates the Azure AI Search index
5. Uploads chunks with vector embeddings

Usage:
    python -m src.indexer.index_documents
"""

import asyncio
import structlog
from azure.identity.aio import DefaultAzureCredential
from azure.search.documents.aio import SearchClient
from azure.search.documents.indexes.aio import SearchIndexClient
from azure.search.documents.indexes.models import (
    SearchIndex,
    SearchField,
    SearchFieldDataType,
    SimpleField,
    SearchableField,
    VectorSearch,
    HnswAlgorithmConfiguration,
    VectorSearchProfile,
    AzureOpenAIVectorizer,
    AzureOpenAIVectorizerParameters,
)

from src.tools.document_tool import DocumentTool
from src.indexer.document_processor import DocumentProcessor
from src.config import get_settings

logger = structlog.get_logger()


def get_index_definition(settings) -> SearchIndex:
    """Create the Azure AI Search index schema with vector search.

    The index supports hybrid search (keyword + vector) with
    integrated vectorization using Azure OpenAI embeddings.
    """
    fields = [
        SimpleField(
            name="chunk_id",
            type=SearchFieldDataType.String,
            key=True,
            filterable=True,
        ),
        SearchableField(
            name="title",
            type=SearchFieldDataType.String,
            filterable=True,
        ),
        SearchableField(
            name="content",
            type=SearchFieldDataType.String,
        ),
        SimpleField(
            name="category",
            type=SearchFieldDataType.String,
            filterable=True,
            facetable=True,
        ),
        SimpleField(
            name="source_file",
            type=SearchFieldDataType.String,
            filterable=True,
        ),
        SearchField(
            name="content_vector",
            type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
            searchable=True,
            vector_search_dimensions=1536,
            vector_search_profile_name="hr-vector-profile",
        ),
    ]

    vector_search = VectorSearch(
        algorithms=[
            HnswAlgorithmConfiguration(name="hr-hnsw-config"),
        ],
        profiles=[
            VectorSearchProfile(
                name="hr-vector-profile",
                algorithm_configuration_name="hr-hnsw-config",
                vectorizer_name="hr-vectorizer",
            ),
        ],
        vectorizers=[
            AzureOpenAIVectorizer(
                vectorizer_name="hr-vectorizer",
                parameters=AzureOpenAIVectorizerParameters(
                    resource_url=settings.azure_openai_endpoint,
                    deployment_name="text-embedding-ada-002",
                    model_name="text-embedding-ada-002",
                ),
            ),
        ],
    )

    return SearchIndex(
        name=settings.azure_search_index_name,
        fields=fields,
        vector_search=vector_search,
    )


async def create_or_update_index(settings, credential: DefaultAzureCredential):
    """Create or update the search index."""
    index_client = SearchIndexClient(
        endpoint=settings.azure_search_endpoint,
        credential=credential,
    )

    index = get_index_definition(settings)

    try:
        await index_client.create_or_update_index(index)
        logger.info("Search index created/updated", index=settings.azure_search_index_name)
    finally:
        await index_client.close()


async def index_documents():
    """Main indexing pipeline."""
    settings = get_settings()
    credential = DefaultAzureCredential()
    doc_tool = DocumentTool()
    processor = DocumentProcessor(chunk_size=1000, chunk_overlap=200)

    try:
        # Step 1: Create/update index
        logger.info("Creating/updating search index...")
        await create_or_update_index(settings, credential)

        # Step 2: List documents in Blob Storage
        logger.info("Listing documents in Blob Storage...")
        documents = await doc_tool.list_documents()
        logger.info("Found documents", count=len(documents))

        if not documents:
            logger.warning("No documents found in Blob Storage. Upload HR documents first.")
            return

        # Step 3: Process each document
        search_client = SearchClient(
            endpoint=settings.azure_search_endpoint,
            index_name=settings.azure_search_index_name,
            credential=credential,
        )

        all_chunks = []
        for doc in documents:
            try:
                logger.info("Processing document", name=doc["name"])

                # Extract text
                text = await doc_tool.extract_text(doc["name"])

                # Detect category
                category = processor.detect_category(doc["name"], text)

                # Chunk the text
                chunks = processor.chunk_text(
                    text=text,
                    title=doc["name"],
                    category=category,
                    source_file=doc["name"],
                )
                all_chunks.extend(chunks)

            except Exception as e:
                logger.error("Failed to process document", name=doc["name"], error=str(e))
                continue

        # Step 4: Upload chunks to search index
        if all_chunks:
            logger.info("Uploading chunks to search index", count=len(all_chunks))
            # Upload in batches of 100
            batch_size = 100
            for i in range(0, len(all_chunks), batch_size):
                batch = all_chunks[i : i + batch_size]
                result = await search_client.upload_documents(batch)
                succeeded = sum(1 for r in result if r.succeeded)
                logger.info(
                    "Batch uploaded",
                    batch=i // batch_size + 1,
                    succeeded=succeeded,
                    total=len(batch),
                )

        await search_client.close()
        logger.info("Indexing complete!", total_chunks=len(all_chunks))

    finally:
        await doc_tool.close()
        await credential.close()


if __name__ == "__main__":
    asyncio.run(index_documents())

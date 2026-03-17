"""Document Tool - Process unstructured documents from Azure Blob Storage.

Handles Word (.docx) and PDF files, extracting text content for
indexing into Azure AI Search.
"""

import io
import structlog
from azure.identity.aio import DefaultAzureCredential
from azure.storage.blob.aio import BlobServiceClient

from src.config import get_settings

logger = structlog.get_logger()


class DocumentTool:
    """Processes Word and PDF documents from Azure Blob Storage."""

    def __init__(self):
        self.settings = get_settings()
        self._blob_client: BlobServiceClient | None = None
        self._credential: DefaultAzureCredential | None = None

    async def _get_blob_client(self) -> BlobServiceClient:
        """Lazily initialize Blob Storage client with managed identity."""
        if self._blob_client is None:
            self._credential = DefaultAzureCredential()
            self._blob_client = BlobServiceClient(
                account_url=self.settings.azure_storage_account_url,
                credential=self._credential,
            )
        return self._blob_client

    async def list_documents(self) -> list[dict]:
        """List all documents in the HR documents container.

        Returns:
            List of blob metadata (name, size, content_type).
        """
        client = await self._get_blob_client()
        container = client.get_container_client(self.settings.azure_storage_container)

        documents = []
        async for blob in container.list_blobs():
            if blob.name.endswith((".pdf", ".docx", ".doc")):
                documents.append(
                    {
                        "name": blob.name,
                        "size": blob.size,
                        "content_type": blob.content_settings.content_type
                        if blob.content_settings
                        else None,
                        "last_modified": blob.last_modified.isoformat()
                        if blob.last_modified
                        else None,
                    }
                )

        logger.info("Listed documents", count=len(documents))
        return documents

    async def download_document(self, blob_name: str) -> bytes:
        """Download a document from Blob Storage.

        Args:
            blob_name: Name/path of the blob in the container.

        Returns:
            Raw bytes of the document.
        """
        client = await self._get_blob_client()
        container = client.get_container_client(self.settings.azure_storage_container)
        blob = container.get_blob_client(blob_name)

        stream = await blob.download_blob()
        data = await stream.readall()

        logger.info("Downloaded document", blob=blob_name, size=len(data))
        return data

    async def extract_text(self, blob_name: str) -> str:
        """Download and extract text from a Word or PDF document.

        Args:
            blob_name: Name/path of the blob.

        Returns:
            Extracted plain text content.
        """
        data = await self.download_document(blob_name)

        if blob_name.lower().endswith(".pdf"):
            return self._extract_pdf_text(data)
        elif blob_name.lower().endswith((".docx", ".doc")):
            return self._extract_docx_text(data)
        else:
            raise ValueError(f"Unsupported file type: {blob_name}")

    @staticmethod
    def _extract_pdf_text(data: bytes) -> str:
        """Extract text from PDF bytes using pypdf."""
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(data))
        text_parts = []
        for page in reader.pages:
            text = page.extract_text()
            if text:
                text_parts.append(text)

        return "\n\n".join(text_parts)

    @staticmethod
    def _extract_docx_text(data: bytes) -> str:
        """Extract text from Word document bytes using python-docx."""
        from docx import Document

        doc = Document(io.BytesIO(data))
        text_parts = []
        for paragraph in doc.paragraphs:
            if paragraph.text.strip():
                text_parts.append(paragraph.text)

        return "\n\n".join(text_parts)

    async def close(self):
        """Clean up async resources."""
        if self._blob_client:
            await self._blob_client.close()
        if self._credential:
            await self._credential.close()

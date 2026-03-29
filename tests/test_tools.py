"""Search tool and Document processor tests."""

import pytest
from src.indexer.document_processor import DocumentProcessor


class TestDocumentProcessor:
    """DocumentProcessor chunking and category tests."""

    def setup_method(self):
        self.processor = DocumentProcessor(chunk_size=100, chunk_overlap=20)

    def test_chunk_empty_text(self):
        result = self.processor.chunk_text("")
        assert result == []

    def test_chunk_short_text(self):
        result = self.processor.chunk_text(
            text="This is a short document.",
            title="Short Document",
            category="general",
            source_file="short.pdf",
        )
        assert len(result) == 1
        assert result[0]["title"] == "Short Document"
        assert result[0]["content"] == "This is a short document."

    def test_chunk_long_text_produces_multiple(self):
        paragraphs = [f"Paragraph {i} with sufficiently long content." for i in range(10)]
        text = "\n\n".join(paragraphs)
        result = self.processor.chunk_text(text=text, title="Long", source_file="long.pdf")
        assert len(result) > 1

    def test_chunk_ids_are_safe(self):
        result = self.processor.chunk_text(text="Content.", source_file="document (v2).pdf")
        for chunk in result:
            assert all(c.isalnum() or c in "_-" for c in chunk["chunk_id"])

    def test_detect_category_from_filename(self):
        assert self.processor.detect_category("employee_handbook.pdf") == "policy"
        assert self.processor.detect_category("benefits_guide.docx") == "benefits"
        assert self.processor.detect_category("onboarding_checklist.pdf") == "onboarding"
        assert self.processor.detect_category("pto_leave_request.docx") == "leave"
        assert self.processor.detect_category("random_file.pdf") == "general"

    def test_detect_category_from_content(self):
        assert self.processor.detect_category("doc.pdf", "This is about policy compliance") == "policy"
        assert self.processor.detect_category("doc.pdf", "Employee benefit insurance plan") == "benefits"

    def test_chunk_metadata_preserved(self):
        result = self.processor.chunk_text(
            text="Content here.", title="Title", category="general", source_file="file.pdf"
        )
        assert result[0]["title"] == "Title"
        assert result[0]["source_file"] == "file.pdf"

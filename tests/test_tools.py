"""Search tool ve Document processor testleri."""

import pytest
from src.indexer.document_processor import DocumentProcessor


class TestDocumentProcessor:
    """DocumentProcessor chunking ve kategori testleri."""

    def setup_method(self):
        self.processor = DocumentProcessor(chunk_size=100, chunk_overlap=20)

    def test_chunk_empty_text(self):
        result = self.processor.chunk_text("")
        assert result == []

    def test_chunk_short_text(self):
        result = self.processor.chunk_text(
            text="Bu kısa bir doküman.",
            title="Kısa Doküman",
            category="general",
            source_file="kisa.pdf",
        )
        assert len(result) == 1
        assert result[0]["title"] == "Kısa Doküman"
        assert result[0]["content"] == "Bu kısa bir doküman."

    def test_chunk_long_text_produces_multiple(self):
        paragraphs = [f"Paragraf {i} yeterince uzun bir içerik." for i in range(10)]
        text = "\n\n".join(paragraphs)
        result = self.processor.chunk_text(text=text, title="Uzun", source_file="uzun.pdf")
        assert len(result) > 1

    def test_chunk_ids_are_safe(self):
        result = self.processor.chunk_text(text="İçerik.", source_file="doküman (v2).pdf")
        for chunk in result:
            assert all(c.isalnum() or c in "_-" for c in chunk["chunk_id"])

    def test_detect_category_from_filename(self):
        assert self.processor.detect_category("employee_handbook.pdf") == "policy"
        assert self.processor.detect_category("benefits_guide.docx") == "benefits"
        assert self.processor.detect_category("onboarding_checklist.pdf") == "onboarding"
        assert self.processor.detect_category("pto_leave_request.docx") == "leave"
        assert self.processor.detect_category("random_file.pdf") == "general"

    def test_detect_category_from_content(self):
        assert self.processor.detect_category("doc.pdf", "Bu policy compliance ile ilgili") == "policy"
        assert self.processor.detect_category("doc.pdf", "Employee benefit insurance plan") == "benefits"

    def test_chunk_metadata_preserved(self):
        result = self.processor.chunk_text(
            text="İçerik burada.", title="Başlık", category="general", source_file="dosya.pdf"
        )
        assert result[0]["title"] == "Başlık"
        assert result[0]["source_file"] == "dosya.pdf"

"""Tests for the Search and Document tools."""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock

from src.indexer.document_processor import DocumentProcessor


class TestDocumentProcessor:
    """Tests for the DocumentProcessor chunking logic."""

    def setup_method(self):
        self.processor = DocumentProcessor(chunk_size=100, chunk_overlap=20)

    def test_chunk_empty_text(self):
        """Empty text should return no chunks."""
        result = self.processor.chunk_text("")
        assert result == []

    def test_chunk_short_text(self):
        """Text shorter than chunk_size should produce a single chunk."""
        result = self.processor.chunk_text(
            text="This is a short policy document.",
            title="Short Policy",
            category="policy",
            source_file="short.pdf",
        )
        assert len(result) == 1
        assert result[0]["title"] == "Short Policy"
        assert result[0]["category"] == "policy"
        assert result[0]["content"] == "This is a short policy document."

    def test_chunk_long_text_produces_multiple_chunks(self):
        """Long text should be split into multiple overlapping chunks."""
        # Create text with multiple paragraphs
        paragraphs = [f"Paragraph {i} with enough content to fill a chunk." for i in range(10)]
        text = "\n\n".join(paragraphs)

        result = self.processor.chunk_text(
            text=text,
            title="Long Doc",
            category="policy",
            source_file="long.pdf",
        )
        assert len(result) > 1

    def test_chunk_ids_are_safe(self):
        """Chunk IDs should only contain safe characters."""
        result = self.processor.chunk_text(
            text="Some text.",
            source_file="my document (v2).pdf",
        )
        for chunk in result:
            assert all(c.isalnum() or c in "_-" for c in chunk["chunk_id"])

    def test_detect_category_from_filename(self):
        """Category detection from filename keywords."""
        assert self.processor.detect_category("employee_policy_handbook.pdf") == "policy"
        assert self.processor.detect_category("benefits_guide_2026.docx") == "benefits"
        assert self.processor.detect_category("onboarding_checklist.pdf") == "onboarding"
        assert self.processor.detect_category("pto_leave_policy.docx") == "leave"
        assert self.processor.detect_category("random_document.pdf") == "general"

    def test_detect_category_from_content(self):
        """Category detection falls back to content analysis."""
        assert (
            self.processor.detect_category("doc.pdf", "This policy governs compliance...")
            == "policy"
        )
        assert (
            self.processor.detect_category(
                "doc.pdf", "Employee benefits include insurance..."
            )
            == "benefits"
        )

    def test_chunk_metadata_preserved(self):
        """All metadata should be preserved in chunks."""
        result = self.processor.chunk_text(
            text="Content here.",
            title="My Title",
            category="benefits",
            source_file="benefits.pdf",
        )
        assert result[0]["title"] == "My Title"
        assert result[0]["category"] == "benefits"
        assert result[0]["source_file"] == "benefits.pdf"

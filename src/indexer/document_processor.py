"""Document Processor - Chunks documents for indexing into AI Search."""

import re
import structlog

logger = structlog.get_logger()


class DocumentProcessor:
    """Processes and chunks documents for Azure AI Search indexing."""

    def __init__(self, chunk_size: int = 1000, chunk_overlap: int = 200):
        """Initialize the document processor.

        Args:
            chunk_size: Target size of each text chunk in characters.
            chunk_overlap: Number of overlapping characters between chunks.
        """
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def chunk_text(
        self,
        text: str,
        title: str = "",
        category: str = "",
        source_file: str = "",
    ) -> list[dict]:
        """Split text into overlapping chunks with metadata.

        Args:
            text: Full document text.
            title: Document title.
            category: Document category (policy, benefits, onboarding, leave).
            source_file: Original filename.

        Returns:
            List of chunk dictionaries ready for indexing.
        """
        # Clean text
        text = re.sub(r"\n{3,}", "\n\n", text)
        text = re.sub(r" {2,}", " ", text)
        text = text.strip()

        if not text:
            return []

        # Split into paragraphs first, then combine into chunks
        paragraphs = text.split("\n\n")
        chunks = []
        current_chunk = ""

        for paragraph in paragraphs:
            paragraph = paragraph.strip()
            if not paragraph:
                continue

            # If adding this paragraph exceeds chunk_size, save current and start new
            if len(current_chunk) + len(paragraph) > self.chunk_size and current_chunk:
                chunks.append(current_chunk.strip())
                # Keep overlap from end of current chunk
                overlap_text = current_chunk[-self.chunk_overlap :]
                current_chunk = overlap_text + "\n\n" + paragraph
            else:
                current_chunk += ("\n\n" if current_chunk else "") + paragraph

        # Don't forget the last chunk
        if current_chunk.strip():
            chunks.append(current_chunk.strip())

        # Build index documents
        documents = []
        for i, chunk in enumerate(chunks):
            chunk_id = f"{source_file}_{i}" if source_file else f"chunk_{i}"
            # Make chunk_id safe for Azure Search
            chunk_id = re.sub(r"[^a-zA-Z0-9_-]", "_", chunk_id)

            documents.append(
                {
                    "chunk_id": chunk_id,
                    "title": title,
                    "content": chunk,
                    "category": category,
                    "source_file": source_file,
                }
            )

        logger.info(
            "Chunked document",
            title=title,
            total_chunks=len(documents),
            source=source_file,
        )
        return documents

    def detect_category(self, filename: str, text: str = "") -> str:
        """Auto-detect document category based on filename and content.

        Args:
            filename: The document filename.
            text: Optional document text for content-based detection.

        Returns:
            Detected category string.
        """
        filename_lower = filename.lower()

        # Score each category by keyword matches (most matches wins)
        categories = {
            "policy": ["policy", "conduct", "compliance", "handbook"],
            "benefits": ["benefit", "insurance", "retirement", "compensation"],
            "onboarding": ["onboard", "orientation", "new_hire", "welcome"],
            "leave": ["leave", "pto", "vacation", "time_off", "sick"],
        }

        scores = {}
        for category, keywords in categories.items():
            scores[category] = sum(1 for kw in keywords if kw in filename_lower)

        best = max(scores, key=scores.get)
        if scores[best] > 0:
            # If tied, prefer the category with longer keyword match
            tied = [c for c, s in scores.items() if s == scores[best]]
            if len(tied) == 1:
                return best
            # Break tie: pick category whose first keyword appears earliest
            earliest = {}
            for c in tied:
                for kw in categories[c]:
                    pos = filename_lower.find(kw)
                    if pos >= 0:
                        earliest[c] = min(earliest.get(c, float("inf")), pos)
            if earliest:
                return min(earliest, key=earliest.get)
            return best

        # Fallback to content-based detection
        text_lower = text[:2000].lower() if text else ""
        if "policy" in text_lower or "compliance" in text_lower:
            return "policy"
        elif "benefit" in text_lower or "insurance" in text_lower:
            return "benefits"
        elif "onboarding" in text_lower or "new hire" in text_lower:
            return "onboarding"
        elif "leave" in text_lower or "time off" in text_lower:
            return "leave"

        return "general"

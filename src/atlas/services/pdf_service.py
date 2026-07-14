"""PDF download and text extraction service."""

import logging
import re
from pathlib import Path

import fitz  # PyMuPDF
import httpx

from atlas.core.config import settings
from atlas.core.errors import PDFDownloadError, PDFParseError

logger = logging.getLogger(__name__)


# Section detection patterns
SECTION_PATTERNS = [
    (r"(?i)^(?:[IVX]+\.?\s*)?(?:abstract|摘要)", "abstract"),
    (r"(?i)^(?:[IVX]+\.?\s*)?(?:introduction|引言|导论|绪论)", "introduction"),
    (r"(?i)^(?:[IVX]+\.?\s*)?(?:related\s*work|相关工作|文献综述)", "related_work"),
    (r"(?i)^(?:[IVX]+\.?\s*)?(?:method|approach|方法|方法论|proposed)", "methods"),
    (r"(?i)^(?:[IVX]+\.?\s*)?(?:experiment|实验|evaluation|评估)", "experiments"),
    (r"(?i)^(?:[IVX]+\.?\s*)?(?:result|结果|finding|发现)", "results"),
    (r"(?i)^(?:[IVX]+\.?\s*)?(?:discussion|讨论|分析|analysis)", "discussion"),
    (r"(?i)^(?:[IVX]+\.?\s*)?(?:conclusion|结论|总结|summary)", "conclusion"),
]

CHUNK_SIZE = 800  # target tokens per chunk (approximate by char count)
CHUNK_OVERLAP = 150


class PDFService:
    """Download PDFs and extract structured text."""

    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        self._client = client

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is not None:
            return self._client
        return httpx.AsyncClient(
            timeout=httpx.Timeout(120.0),
            follow_redirects=True,
            headers={"User-Agent": "ATLAS/0.1.0"},
        )

    async def download(
        self, pdf_url: str, source: str, source_id: str
    ) -> Path:
        """Download a PDF and save it to the local file store.

        Returns the local file path.
        """
        pdf_dir = Path(settings.pdf_dir) / source
        pdf_dir.mkdir(parents=True, exist_ok=True)
        file_path = pdf_dir / f"{source_id}.pdf"

        if file_path.exists():
            logger.info("PDF already exists: %s", file_path)
            return file_path

        client = await self._get_client()
        own_client = self._client is None

        try:
            logger.info("Downloading PDF from %s", pdf_url)
            response = await client.get(pdf_url)
            response.raise_for_status()

            content = response.content
            if len(content) < 1024:
                raise PDFDownloadError(f"Downloaded file too small: {len(content)} bytes")

            file_path.write_bytes(content)
            logger.info("PDF saved to %s (%d bytes)", file_path, len(content))
            return file_path

        except httpx.HTTPError as e:
            raise PDFDownloadError(f"Failed to download PDF: {e}") from e
        finally:
            if own_client:
                await client.aclose()

    def extract_text(self, file_path: Path) -> str:
        """Extract full text from a PDF file."""
        try:
            doc = fitz.open(str(file_path))
            text_parts = []
            for page in doc:
                text_parts.append(page.get_text("text"))
            doc.close()
            return "\n\n".join(text_parts)
        except Exception as e:
            raise PDFParseError(f"Failed to extract text from PDF: {e}") from e

    def identify_section(self, text: str) -> str | None:
        """Try to identify the section label from a text block heading."""
        first_line = text.strip().split("\n")[0][:100]
        for pattern, label in SECTION_PATTERNS:
            if re.match(pattern, first_line):
                return label
        return None

    def chunk_text(self, full_text: str) -> list[dict]:
        """Split extracted text into overlapping chunks with section labels.

        Returns list of dicts with keys: section_label, chunk_text, token_count.
        """
        paragraphs = full_text.split("\n\n")
        chunks = []
        current_chunk = ""
        current_section = None

        for para in paragraphs:
            para = para.strip()
            if not para:
                continue

            # Check if this paragraph starts a new section
            section = self.identify_section(para)
            if section:
                # Save current chunk if non-empty
                if current_chunk.strip():
                    chunks.append({
                        "section_label": current_section,
                        "chunk_text": current_chunk.strip(),
                        "token_count": len(current_chunk) // 4,  # rough estimate
                    })
                current_chunk = para
                current_section = section
                continue

            # If adding this para would exceed chunk size, save current and start new
            if len(current_chunk) + len(para) > CHUNK_SIZE * 4 and current_chunk:
                chunks.append({
                    "section_label": current_section,
                    "chunk_text": current_chunk.strip(),
                    "token_count": len(current_chunk) // 4,
                })
                # Overlap: keep last portion of current chunk
                overlap_text = current_chunk[-CHUNK_OVERLAP * 4:]
                current_chunk = overlap_text + para
            else:
                if current_chunk:
                    current_chunk += "\n\n" + para
                else:
                    current_chunk = para
                    current_section = self.identify_section(para)

        # Don't forget the last chunk
        if current_chunk.strip():
            chunks.append({
                "section_label": current_section,
                "chunk_text": current_chunk.strip(),
                "token_count": len(current_chunk) // 4,
            })

        return chunks


# Singleton
pdf_service = PDFService()

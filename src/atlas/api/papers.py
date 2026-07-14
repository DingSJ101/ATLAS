"""Paper management API endpoints.

CRUD operations on the local paper library, plus PDF download + indexing.
"""

import logging

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlmodel import select

from atlas.core.database import get_session
from atlas.core.models import Paper
from atlas.services.paper_service import paper_service
from atlas.services.pdf_service import pdf_service
from atlas.services.index_service import index_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/papers", tags=["papers"])


class DownloadRequest(BaseModel):
    source: str
    source_id: str
    pdf_url: str
    title: str = ""
    authors: list[str] | None = None
    abstract: str = ""
    year: int | None = None
    doi: str | None = None


@router.get("")
def list_papers(
    limit: int = 50,
    offset: int = 0,
    source: str | None = None,
    year: int | None = None,
    has_fulltext: bool | None = None,
    q: str | None = None,
):
    """List papers in the local library with optional filters."""
    with get_session() as session:
        query = select(Paper)

        if source:
            query = query.where(Paper.source == source)
        if year:
            query = query.where(Paper.year == year)
        if has_fulltext is not None:
            query = query.where(Paper.has_fulltext == has_fulltext)
        if q:
            query = query.where(
                Paper.title.contains(q) | Paper.abstract.contains(q)
            )

        total = len(session.exec(query).all())

        query = query.order_by(Paper.created_at.desc()).offset(offset).limit(limit)
        papers = session.exec(query).all()

        return {
            "papers": [
                {
                    "id": p.id,
                    "title": p.title,
                    "authors": p.authors,
                    "abstract": p.abstract,
                    "year": p.year,
                    "doi": p.doi,
                    "url": p.url,
                    "source": p.source,
                    "source_id": p.source_id,
                    "citation_count": p.citation_count,
                    "venue": p.venue,
                    "has_fulltext": p.has_fulltext,
                    "created_at": p.created_at.isoformat() if p.created_at else None,
                }
                for p in papers
            ],
            "total": total,
            "limit": limit,
            "offset": offset,
        }


@router.get("/{paper_id}")
def get_paper(paper_id: int):
    """Get a single paper by ID."""
    with get_session() as session:
        paper = session.get(Paper, paper_id)
        if not paper:
            raise HTTPException(status_code=404, detail="Paper not found")
        return {
            "id": paper.id,
            "title": paper.title,
            "authors": paper.authors,
            "abstract": paper.abstract,
            "year": paper.year,
            "doi": paper.doi,
            "url": paper.url,
            "source": paper.source,
            "source_id": paper.source_id,
            "citation_count": paper.citation_count,
            "venue": paper.venue,
            "pdf_path": paper.pdf_path,
            "has_fulltext": paper.has_fulltext,
            "created_at": paper.created_at.isoformat() if paper.created_at else None,
            "updated_at": paper.updated_at.isoformat() if paper.updated_at else None,
        }


@router.delete("/{paper_id}", status_code=204)
def delete_paper(paper_id: int):
    """Delete a paper and its associated files from the library."""
    with get_session() as session:
        paper = session.get(Paper, paper_id)
        if not paper:
            raise HTTPException(status_code=404, detail="Paper not found")

        # Delete PDF file if it exists
        if paper.pdf_path:
            from pathlib import Path
            pdf_file = Path(paper.pdf_path)
            if pdf_file.exists():
                pdf_file.unlink()

        session.delete(paper)
        session.commit()


@router.post("/download")
async def download_and_index(request: DownloadRequest):
    """Download a paper PDF and index it into the knowledge base.

    1. Download the PDF from the provided URL
    2. Extract text using PyMuPDF
    3. Chunk the text with section detection
    4. Save chunks to DB (FTS5) and ChromaDB (vector)
    5. Update paper record with pdf_path and has_fulltext=True
    """
    try:
        # Step 1: Download PDF
        file_path = await pdf_service.download(
            pdf_url=request.pdf_url,
            source=request.source,
            source_id=request.source_id,
        )

        # Step 2: Extract text
        full_text = pdf_service.extract_text(file_path)
        if not full_text.strip():
            raise HTTPException(status_code=422, detail="PDF text extraction produced empty result")

        # Step 3: Chunk
        chunks = pdf_service.chunk_text(full_text)
        if not chunks:
            raise HTTPException(status_code=422, detail="No text chunks could be created")

        # Step 4: Save paper to DB
        paper = paper_service.save_paper({
            "title": request.title or "Unknown",
            "authors": request.authors or [],
            "abstract": request.abstract or full_text[:2000],
            "year": request.year,
            "doi": request.doi,
            "source": request.source,
            "source_id": request.source_id,
            "pdf_path": str(file_path),
            "has_fulltext": True,
        })

        # Step 5: Save chunks to DB (FTS5)
        paper_service.save_chunks(paper.id, chunks)

        # Step 6: Vector index (ChromaDB)
        vector_count = index_service.vector_index_chunks(paper.id, chunks)

        logger.info(
            "Paper %d indexed: %d chunks, %d vectors",
            paper.id, len(chunks), vector_count,
        )

        return {
            "paper_id": paper.id,
            "chunks_count": len(chunks),
            "vectors_indexed": vector_count,
            "pdf_path": str(file_path),
            "has_fulltext": True,
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Download and index failed")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{paper_id}/fulltext")
def get_fulltext(paper_id: int):
    """Get full text content (chunks) for a paper."""
    with get_session() as session:
        paper = session.get(Paper, paper_id)
        if not paper:
            raise HTTPException(status_code=404, detail="Paper not found")
        if not paper.has_fulltext:
            raise HTTPException(status_code=404, detail="Paper has no full text indexed")

    chunks = paper_service.get_chunks(paper_id)
    return {
        "paper_id": paper_id,
        "title": paper.title,
        "chunks": [
            {
                "chunk_index": c.chunk_index,
                "section_label": c.section_label,
                "chunk_text": c.chunk_text,
                "token_count": c.token_count,
            }
            for c in chunks
        ],
    }

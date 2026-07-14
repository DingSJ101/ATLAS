"""Paper CRUD service for managing the local paper library."""

import logging

from sqlmodel import select

from atlas.core.database import get_session
from atlas.core.models import Paper, PaperChunk

logger = logging.getLogger(__name__)


class PaperService:
    """CRUD operations for papers."""

    def save_paper(self, data: dict) -> Paper:
        """Save a paper to the database, or update if it already exists.

        Returns the saved Paper instance.
        """
        with get_session() as session:
            # Check for existing paper by DOI or source+source_id
            paper = None
            if data.get("doi"):
                paper = session.exec(
                    select(Paper).where(Paper.doi == data["doi"])
                ).first()
            if not paper and data.get("source") and data.get("source_id"):
                paper = session.exec(
                    select(Paper)
                    .where(Paper.source == data["source"])
                    .where(Paper.source_id == data["source_id"])
                ).first()

            if paper:
                # Update existing
                for key in ("title", "abstract", "year", "citation_count",
                           "venue", "url", "pdf_path"):
                    if key in data and data[key] is not None:
                        setattr(paper, key, data[key])
                if "authors" in data and data["authors"]:
                    paper.authors = data["authors"]
                paper.has_fulltext = data.get("has_fulltext", paper.has_fulltext)
                session.add(paper)
                session.commit()
                session.refresh(paper)
                logger.info("Updated paper: %s", paper.title)
                return paper
            else:
                # Insert new
                paper = Paper(
                    title=data.get("title", ""),
                    authors=data.get("authors", []),
                    abstract=data.get("abstract", ""),
                    year=data.get("year"),
                    doi=data.get("doi"),
                    url=data.get("url", ""),
                    source=data.get("source", ""),
                    source_id=data.get("source_id", ""),
                    citation_count=data.get("citation_count"),
                    venue=data.get("venue"),
                    pdf_path=data.get("pdf_path"),
                    has_fulltext=data.get("has_fulltext", False),
                )
                session.add(paper)
                session.commit()
                session.refresh(paper)
                logger.info("Saved new paper: %s", paper.title)
                return paper

    def save_chunks(self, paper_id: int, chunks: list[dict]) -> list[PaperChunk]:
        """Save text chunks for a paper. Replaces existing chunks and updates FTS index."""
        # Ensure FTS table exists
        from atlas.services.index_service import index_service
        index_service.ensure_fts()

        with get_session() as session:
            conn = session.connection()

            # Delete existing chunks
            existing = session.exec(
                select(PaperChunk).where(PaperChunk.paper_id == paper_id)
            ).all()
            for chunk in existing:
                # Also remove from FTS
                conn.exec_driver_sql(
                    "DELETE FROM paper_chunks_fts WHERE chunk_id = ?",
                    (chunk.id,),
                )
                session.delete(chunk)

            # Insert new chunks
            saved = []
            for i, chunk_data in enumerate(chunks):
                chunk = PaperChunk(
                    paper_id=paper_id,
                    chunk_index=i,
                    section_label=chunk_data.get("section_label"),
                    chunk_text=chunk_data.get("chunk_text", ""),
                    token_count=chunk_data.get("token_count", 0),
                )
                session.add(chunk)
                session.flush()  # Get the chunk ID

                # Insert into FTS
                conn.exec_driver_sql(
                    "INSERT INTO paper_chunks_fts(chunk_text, section_label, paper_id, chunk_id) "
                    "VALUES (?, ?, ?, ?)",
                    (
                        chunk.chunk_text,
                        chunk.section_label or "",
                        paper_id,
                        chunk.id,
                    ),
                )
                saved.append(chunk)

            session.commit()
            logger.info("Saved %d chunks for paper %d", len(saved), paper_id)
            return saved

    def get_chunks(self, paper_id: int) -> list[PaperChunk]:
        """Get all text chunks for a paper."""
        with get_session() as session:
            return list(session.exec(
                select(PaperChunk)
                .where(PaperChunk.paper_id == paper_id)
                .order_by(PaperChunk.chunk_index)
            ).all())


# Singleton
paper_service = PaperService()

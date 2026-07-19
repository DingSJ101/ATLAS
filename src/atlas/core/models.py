"""SQLModel table definitions for ATLAS."""

from datetime import datetime, timezone
from typing import Optional

from sqlmodel import JSON, Column, Field, Relationship, SQLModel


def _now_utc() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


# ── Papers ────────────────────────────────────────────────────────

class Paper(SQLModel, table=True):
    __tablename__ = "papers"

    id: int = Field(default=None, primary_key=True)
    title: str = Field(index=True, max_length=1024)
    authors: list[str] = Field(sa_column=Column(JSON))
    abstract: str = Field(default="", max_length=32768)
    year: int | None = Field(default=None, index=True)
    doi: str | None = Field(default=None, index=True, max_length=256)
    url: str = Field(default="", max_length=2048)
    source: str = Field(index=True, max_length=64)
    source_id: str = Field(index=True, max_length=256)
    citation_count: int | None = Field(default=None)
    venue: str | None = Field(default=None, max_length=512)
    pdf_path: str | None = Field(default=None, max_length=1024)
    has_fulltext: bool = Field(default=False)
    alternative_pdf_urls: list[str] = Field(sa_column=Column(JSON), default_factory=list)
    metadata_sources: list[str] = Field(sa_column=Column(JSON), default_factory=list)
    created_at: datetime = Field(default_factory=_now_utc)
    updated_at: datetime = Field(default_factory=_now_utc)

    chunks: list["PaperChunk"] = Relationship(back_populates="paper")


# ── Paper Chunks ──────────────────────────────────────────────────

class PaperChunk(SQLModel, table=True):
    __tablename__ = "paper_chunks"

    id: int = Field(default=None, primary_key=True)
    paper_id: int = Field(foreign_key="papers.id", ondelete="CASCADE", index=True)
    chunk_index: int
    section_label: str | None = Field(default=None, max_length=256)
    chunk_text: str = Field(max_length=32768)
    token_count: int = Field(default=0)

    paper: Paper = Relationship(back_populates="chunks")


# ── Keywords ──────────────────────────────────────────────────────

class Keyword(SQLModel, table=True):
    __tablename__ = "keywords"

    id: int = Field(default=None, primary_key=True)
    original_keyword: str = Field(index=True, max_length=1024)
    expanded_keywords: list[str] = Field(sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=_now_utc)


# ── Search Log ────────────────────────────────────────────────────

class SearchLog(SQLModel, table=True):
    __tablename__ = "search_log"

    id: int = Field(default=None, primary_key=True)
    keyword_id: int | None = Field(
        default=None, foreign_key="keywords.id", ondelete="SET NULL"
    )
    source: str = Field(max_length=64)
    query_text: str = Field(max_length=2048)
    result_count: int = Field(default=0)
    created_at: datetime = Field(default_factory=_now_utc)


# ── Paper Cross-References ─────────────────────────────────────────

class PaperCrossReference(SQLModel, table=True):
    """Links the same paper across different sources for fallback resolution."""

    __tablename__ = "paper_crossrefs"

    id: int = Field(default=None, primary_key=True)
    paper_id: int = Field(foreign_key="papers.id", ondelete="CASCADE", index=True)
    source: str = Field(max_length=64)
    source_id: str = Field(max_length=256)
    alternative_pdf_url: str | None = Field(default=None, max_length=2048)
    created_at: datetime = Field(default_factory=_now_utc)


# ── Processing Pipeline Runs ──────────────────────────────────────

class ProcessingPipelineRun(SQLModel, table=True):
    """Tracks post-processing pipeline executions for papers."""

    __tablename__ = "pipeline_runs"

    id: int = Field(default=None, primary_key=True)
    paper_id: int = Field(foreign_key="papers.id", ondelete="CASCADE", index=True)
    status: str = Field(default="pending", max_length=32)  # pending, running, completed, failed
    current_stage: str | None = Field(default=None, max_length=128)
    error_message: str | None = Field(default=None, max_length=4096)
    started_at: datetime | None = Field(default=None)
    completed_at: datetime | None = Field(default=None)
    created_at: datetime = Field(default_factory=_now_utc)


# ── Download Attempts ─────────────────────────────────────────────

class DownloadAttempt(SQLModel, table=True):
    """Audit log for each PDF download try."""

    __tablename__ = "download_attempts"

    id: int = Field(default=None, primary_key=True)
    paper_id: int | None = Field(default=None, foreign_key="papers.id", ondelete="SET NULL", index=True)
    url: str = Field(max_length=2048)
    source: str = Field(max_length=64)
    attempt_number: int = Field(default=1)
    status: str = Field(default="pending", max_length=32)  # pending, success, failed
    error_message: str | None = Field(default=None, max_length=2048)
    file_size: int | None = Field(default=None)
    created_at: datetime = Field(default_factory=_now_utc)


# ── Schema Version ────────────────────────────────────────────────

class SchemaVersion(SQLModel, table=True):
    __tablename__ = "schema_version"

    version: int = Field(default=1, primary_key=True)
    applied_at: datetime = Field(default_factory=_now_utc)

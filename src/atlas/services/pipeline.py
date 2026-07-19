"""Post-processing pipeline framework for ATLAS.

Provides an extensible pipeline that runs asynchronously after PDF download,
replacing the hardcoded extract->chunk->index steps.
"""

import asyncio
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from atlas.core.database import get_session
from atlas.core.models import ProcessingPipelineRun
from atlas.services.index_service import index_service
from atlas.services.paper_service import paper_service
from atlas.services.pdf_service import pdf_service

logger = logging.getLogger(__name__)


def _now_utc() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


# ---------------------------------------------------------------------------
# Pipeline Context
# ---------------------------------------------------------------------------


@dataclass
class PipelineContext:
    """Mutable context that flows through pipeline stages.

    Each stage reads from and writes to this context, progressively
    enriching it as the paper moves through the pipeline.
    """

    paper_id: int
    file_path: Path | None = None
    full_text: str | None = None
    chunks: list[dict] | None = None
    fts_indexed: int = 0
    vector_indexed: int = 0
    errors: list[str] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)
    _run_id: int | None = None


# ---------------------------------------------------------------------------
# Pipeline Stages
# ---------------------------------------------------------------------------


class PipelineStage(ABC):
    """Abstract base class for a single pipeline stage."""

    name: str = ""

    @abstractmethod
    async def process(self, ctx: PipelineContext) -> PipelineContext:
        """Process the context and return it (potentially enriched)."""
        ...


class TextExtractionStage(PipelineStage):
    """Extract full text from a PDF file using PyMuPDF.

    Runs extraction in a thread via ``asyncio.to_thread`` since PyMuPDF is
    synchronous and CPU-bound.
    """

    name: str = "text_extraction"

    async def process(self, ctx: PipelineContext) -> PipelineContext:
        if ctx.file_path is None:
            raise ValueError("file_path is required for text extraction")
        logger.info("Extracting text from %s", ctx.file_path)
        ctx.full_text = await asyncio.to_thread(
            pdf_service.extract_text, ctx.file_path
        )
        logger.info(
            "Extracted %d characters of text for paper %d",
            len(ctx.full_text),
            ctx.paper_id,
        )
        return ctx


class ChunkingStage(PipelineStage):
    """Split extracted text into overlapping chunks with section labels."""

    name: str = "chunking"

    async def process(self, ctx: PipelineContext) -> PipelineContext:
        if ctx.full_text is None:
            raise ValueError("full_text is required for chunking")
        logger.info("Chunking text for paper %d", ctx.paper_id)
        ctx.chunks = pdf_service.chunk_text(ctx.full_text)
        logger.info(
            "Created %d chunks for paper %d", len(ctx.chunks), ctx.paper_id
        )
        return ctx


class FTSIndexingStage(PipelineStage):
    """Save chunks to the database and populate the FTS5 full-text index."""

    name: str = "fts_indexing"

    async def process(self, ctx: PipelineContext) -> PipelineContext:
        if ctx.chunks is None:
            raise ValueError("chunks is required for FTS indexing")
        logger.info(
            "FTS-indexing %d chunks for paper %d",
            len(ctx.chunks),
            ctx.paper_id,
        )
        paper_service.save_chunks(ctx.paper_id, ctx.chunks)
        ctx.fts_indexed = len(ctx.chunks)
        return ctx


class VectorIndexingStage(PipelineStage):
    """Index chunks in ChromaDB for semantic / vector search."""

    name: str = "vector_indexing"

    async def process(self, ctx: PipelineContext) -> PipelineContext:
        if ctx.chunks is None:
            raise ValueError("chunks is required for vector indexing")
        logger.info(
            "Vector-indexing %d chunks for paper %d",
            len(ctx.chunks),
            ctx.paper_id,
        )
        count = index_service.vector_index_chunks(ctx.paper_id, ctx.chunks)
        ctx.vector_indexed = count
        logger.info(
            "Vector-indexed %d chunks for paper %d", count, ctx.paper_id
        )
        return ctx


# ---------------------------------------------------------------------------
# Pipeline Runner
# ---------------------------------------------------------------------------


class Pipeline:
    """Orchestrates a sequence of pipeline stages for a paper.

    Usage::

        ctx = PipelineContext(paper_id=42, file_path=Path("/tmp/paper.pdf"))
        pipeline = Pipeline()
        ctx = await pipeline.run(ctx)
        if ctx.errors:
            print("Pipeline errors:", ctx.errors)
    """

    def __init__(self, stages: list[PipelineStage] | None = None):
        self.stages = stages or Pipeline.default_stages()

    @staticmethod
    def default_stages() -> list[PipelineStage]:
        return [
            TextExtractionStage(),
            ChunkingStage(),
            FTSIndexingStage(),
            VectorIndexingStage(),
        ]

    async def run(self, ctx: PipelineContext) -> PipelineContext:
        """Run all stages sequentially.

        Errors per-stage are caught and recorded in ``ctx.errors``.
        If a ``_run_id`` is set, the corresponding
        ``ProcessingPipelineRun`` record is updated with progress.
        """
        for stage in self.stages:
            if ctx._run_id is not None:
                self._update_run_status(ctx, "running", stage.name)
            try:
                logger.info(
                    "Pipeline stage '%s' starting for paper %d",
                    stage.name,
                    ctx.paper_id,
                )
                ctx = await stage.process(ctx)
                logger.info(
                    "Pipeline stage '%s' completed for paper %d",
                    stage.name,
                    ctx.paper_id,
                )
            except Exception as e:
                logger.error(
                    "Pipeline stage '%s' failed for paper %d: %s",
                    stage.name,
                    ctx.paper_id,
                    e,
                )
                ctx.errors.append(f"{stage.name}: {e}")
                if ctx._run_id is not None:
                    self._update_run_status(
                        ctx, "failed", stage.name, str(e)
                    )
                return ctx

        if ctx._run_id is not None:
            self._update_run_status(ctx, "completed")
        logger.info("Pipeline completed for paper %d", ctx.paper_id)
        return ctx

    def _update_run_status(
        self,
        ctx: PipelineContext,
        status: str,
        stage: str | None = None,
        error: str | None = None,
    ):
        """Update the ProcessingPipelineRun record."""
        try:
            with get_session() as session:
                run = session.get(ProcessingPipelineRun, ctx._run_id)
                if run:
                    run.status = status
                    if stage:
                        run.current_stage = stage
                    if error:
                        run.error_message = error
                    if status == "running" and run.started_at is None:
                        run.started_at = _now_utc()
                    if status in ("completed", "failed"):
                        run.completed_at = _now_utc()
                    session.commit()
        except Exception as e:
            logger.warning("Failed to update pipeline run status: %s", e)

"""Knowledge base API endpoints — full-text and semantic search."""

import logging

from fastapi import APIRouter, HTTPException, Query

from atlas.services.index_service import index_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/knowledge", tags=["knowledge"])


@router.get("/search")
def search_knowledge(
    q: str = Query(..., description="Search query for full-text search"),
    limit: int = Query(default=10, ge=1, le=50),
):
    """Full-text search across indexed paper content using FTS5."""
    try:
        results = index_service.fulltext_search(q, limit=limit)
        return {
            "query": q,
            "results": results,
            "total": len(results),
            "search_type": "fulltext",
        }
    except Exception as e:
        logger.exception("Full-text search failed")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/semantic")
def semantic_search(
    q: str = Query(..., description="Natural language query for semantic search"),
    limit: int = Query(default=5, ge=1, le=20),
):
    """Semantic search using vector embeddings (ChromaDB)."""
    try:
        results = index_service.vector_search(q, limit=limit)
        return {
            "query": q,
            "results": results,
            "total": len(results),
            "search_type": "semantic",
        }
    except Exception as e:
        logger.exception("Semantic search failed")
        raise HTTPException(status_code=500, detail=str(e))

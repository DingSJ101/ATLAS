"""Search API endpoints."""

import logging

from fastapi import APIRouter, HTTPException, Query

from atlas.services.search_service import SearchService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["search"])
_search_service = SearchService()


@router.get("/search")
async def search_papers(
    q: str = Query(..., description="Search query / keywords"),
    sources: str = Query(default="", description="Comma-separated source keys"),
    max: int = Query(default=20, ge=1, le=100, description="Max results per source"),
    expand: bool = Query(default=True, description="Enable LLM keyword expansion"),
):
    """Search for academic papers across multiple sources.

    The search pipeline:
    1. Optionally expands the query into related keywords via LLM
    2. Concurrently searches all specified sources
    3. Deduplicates results by DOI and title similarity
    4. Returns ranked results
    """
    source_list = None
    if sources:
        source_list = [s.strip() for s in sources.split(",") if s.strip()]

    try:
        result = await _search_service.search(
            query=q,
            sources=source_list,
            max_results=max,
            expand_keywords=expand,
        )
        return result
    except Exception as e:
        logger.exception("Search failed for query '%s'", q)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/keywords/suggest")
async def suggest_keywords(
    q: str = Query(..., description="Query to expand into related keywords"),
):
    """Get LLM keyword expansion suggestions for a query."""
    try:
        keywords = await _search_service.llm.expand_keywords(q)
        return {"query": q, "keywords": keywords}
    except Exception as e:
        logger.exception("Keyword suggestion failed for '%s'", q)
        raise HTTPException(status_code=500, detail=str(e))

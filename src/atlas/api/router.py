"""Main API router that aggregates all sub-routers."""

from fastapi import APIRouter

from atlas.api.knowledge import router as knowledge_router
from atlas.api.papers import router as papers_router
from atlas.api.search import router as search_router

api_router = APIRouter()
api_router.include_router(search_router)
api_router.include_router(papers_router)
api_router.include_router(knowledge_router)

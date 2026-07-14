"""ATLAS FastAPI application entry point.

Usage:
    uv run uvicorn atlas.main:app --reload
"""

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from atlas.api.router import api_router
from atlas.core.config import settings
from atlas.core.database import dispose_engine, init_db

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown lifecycle."""
    logger.info("Initializing database...")
    settings.ensure_dirs()
    init_db()
    logger.info("ATLAS is ready.")
    yield
    logger.info("Shutting down ATLAS...")
    dispose_engine()
    logger.info("ATLAS stopped.")


app = FastAPI(
    title="ATLAS",
    description="Autonomous Tracker for Literature Analysis & Synthesis",
    version="0.1.0",
    lifespan=lifespan,
)

# API routes
app.include_router(api_router)

# Static web frontend
static_dir = Path(__file__).parent / "web" / "static"
if static_dir.exists():
    app.mount("/", StaticFiles(directory=str(static_dir), html=True), name="web")
    logger.info("Serving static files from %s", static_dir)
else:
    logger.warning("Static files directory not found: %s", static_dir)

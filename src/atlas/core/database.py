"""Database engine, session management, and schema initialization.

Design notes for SQLite reliability:
- busy_timeout=5000ms: concurrent readers wait instead of failing with SQLITE_BUSY
- wal_autocheckpoint=1000: WAL auto-merges back to main DB, preventing unbounded growth
- journal_mode=WAL: allows concurrent reads + one writer without table-level locks
- dispose_engine() on shutdown: final checkpoint + release, no stale WAL files left behind
"""

import logging
from collections.abc import Generator
from contextlib import contextmanager

from sqlmodel import Session, SQLModel, create_engine

from atlas.core.config import settings

logger = logging.getLogger(__name__)

_engine = None

# ---------------------------------------------------------------------------
# Pragmas applied to every new connection
# ---------------------------------------------------------------------------
_WAL_PRAGMAS = [
    "PRAGMA journal_mode=WAL;",
    "PRAGMA wal_autocheckpoint=1000;",
]

_DELETE_PRAGMAS = [
    "PRAGMA journal_mode=DELETE;",
    "PRAGMA synchronous=NORMAL;",
]

_COMMON_PRAGMAS = [
    "PRAGMA foreign_keys=ON;",
    "PRAGMA busy_timeout=5000;",
]


def _apply_pragmas(conn, _record):
    """SQLAlchemy event handler: apply pragmas to every raw connection.

    Tries WAL mode first.  If it fails (e.g. the database lives on a network
    filesystem that doesn't support shared-memory / mmap, like WSL2's
    /mnt/c/), falls back to DELETE journal mode.
    """
    journal_mode = "unknown"

    # Try WAL first
    try:
        for pragma in _WAL_PRAGMAS:
            conn.execute(pragma)
        journal_mode = "WAL"
    except Exception:
        logger.warning(
            "WAL mode unavailable on this filesystem, falling back to DELETE mode"
        )
        for pragma in _DELETE_PRAGMAS:
            conn.execute(pragma)
        journal_mode = "DELETE"

    for pragma in _COMMON_PRAGMAS:
        conn.execute(pragma)

    logger.debug("Connection established (journal_mode=%s)", journal_mode)


def get_engine():
    """Get or create the SQLAlchemy engine (lazy singleton)."""
    global _engine
    if _engine is None:
        import os
        os.makedirs(os.path.dirname(settings.db_path), exist_ok=True)

        _engine = create_engine(
            f"sqlite:///{settings.db_path}",
            connect_args={"check_same_thread": False},
            echo=False,
            # Pool settings for SQLite: single-writer, few concurrent readers
            pool_size=1,
            max_overflow=3,
            pool_pre_ping=True,
        )

        # Apply pragmas via event hook — fires on every new connection
        from sqlalchemy import event
        event.listen(_engine, "connect", _apply_pragmas)

        logger.info(
            "SQLite engine created: %s (WAL, busy_timeout=5s, autocheckpoint=1000)",
            settings.db_path,
        )
    return _engine


def dispose_engine() -> None:
    """Gracefully dispose the engine: checkpoint + close all connections.

    Call this on application shutdown so no stale journal files remain.
    """
    global _engine
    if _engine is None:
        return

    logger.info("Disposing database engine...")
    try:
        with _engine.connect() as conn:
            # Check current journal mode and checkpoint if WAL
            mode = conn.exec_driver_sql("PRAGMA journal_mode;").fetchone()[0]
            if mode.upper() == "WAL":
                conn.exec_driver_sql("PRAGMA wal_checkpoint(TRUNCATE);")
                conn.commit()
        _engine.dispose()
        logger.info("Database engine disposed cleanly (journal_mode=%s).", mode)
    except Exception as exc:
        logger.warning("Error during engine disposal: %s", exc)
    finally:
        _engine = None


def init_db() -> None:
    """Create all tables and run schema migrations."""
    engine = get_engine()
    SQLModel.metadata.create_all(engine)

    # Ensure schema_version table has a row
    from sqlmodel import text
    with engine.connect() as conn:
        conn.execute(text(
            "INSERT OR IGNORE INTO schema_version (version) VALUES (1)"
        ))
        conn.execute(text(
            "INSERT OR IGNORE INTO schema_version (version) VALUES (2)"
        ))
        conn.commit()

    # ── Schema migrations for v2 ──────────────────────────────────
    # SQLite does not support ADD COLUMN IF NOT EXISTS, so we catch
    # "duplicate column" errors for backward-compatible upgrades.
    _run_migrations(engine)


def _run_migrations(engine) -> None:
    """Apply additive schema migrations for existing databases."""
    from sqlmodel import text

    migrations = [
        # v2: Paper model extensions
        "ALTER TABLE papers ADD COLUMN alternative_pdf_urls TEXT DEFAULT '[]'",
        "ALTER TABLE papers ADD COLUMN metadata_sources TEXT DEFAULT '[]'",
    ]

    with engine.connect() as conn:
        for sql in migrations:
            try:
                conn.execute(text(sql))
                conn.commit()
                logger.info("Migration applied: %s", sql[:60])
            except Exception as exc:
                # "duplicate column" → already migrated, ignore
                err_msg = str(exc).lower()
                if "duplicate column" in err_msg or "already exists" in err_msg:
                    logger.debug("Migration skipped (already applied): %s", sql[:60])
                else:
                    logger.warning("Migration failed: %s — %s", sql[:60], exc)


@contextmanager
def get_session() -> Generator[Session, None, None]:
    """Context manager providing a database session.

    Always rollback on exception, always close on exit — no connection leaks.
    """
    engine = get_engine()
    session = Session(engine, expire_on_commit=False)
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()

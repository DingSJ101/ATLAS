"""Knowledge base indexing service.

Provides dual indexing:
1. FTS5 full-text search via SQLite
2. Vector search via ChromaDB (optional, requires sentence-transformers)
"""

import logging

from atlas.core.database import get_session
from atlas.core.models import PaperChunk

logger = logging.getLogger(__name__)


class IndexService:
    """Manages full-text and vector indexing of paper content."""

    def __init__(self) -> None:
        self._chroma_client = None
        self._collection = None
        self._fts_initialized = False

    def ensure_fts(self) -> None:
        """Ensure FTS5 virtual table exists."""
        if self._fts_initialized:
            return

        with get_session() as session:
            conn = session.connection()
            # Create FTS5 table as a standalone content table (not external content)
            # This is simpler and avoids column mapping issues
            conn.exec_driver_sql("""
                CREATE VIRTUAL TABLE IF NOT EXISTS paper_chunks_fts USING fts5(
                    chunk_text,
                    section_label,
                    paper_id UNINDEXED,
                    chunk_id UNINDEXED
                );
            """)

        self._fts_initialized = True
        logger.info("FTS5 index initialized")

    def fulltext_search(self, query: str, limit: int = 10) -> list[dict]:
        """Search paper content using FTS5 full-text index.

        Returns list of dicts with: paper_id, title, chunk_id, section_label,
        chunk_text (snippet), rank.
        """
        self.ensure_fts()

        with get_session() as session:
            conn = session.connection()
            # FTS5 search with snippet highlighting
            result = conn.exec_driver_sql("""
                SELECT
                    fts.paper_id,
                    p.title,
                    p.source_id,
                    fts.chunk_id,
                    fts.section_label,
                    snippet(paper_chunks_fts, 0, '<mark>', '</mark>', '...', 40) as snippet,
                    rank
                FROM paper_chunks_fts fts
                JOIN papers p ON p.id = fts.paper_id
                WHERE paper_chunks_fts MATCH :query
                ORDER BY rank
                LIMIT :limit
            """, {"query": query, "limit": limit})

            results = []
            for row in result:
                results.append({
                    "paper_id": row[0],
                    "title": row[1],
                    "source_id": row[2],
                    "chunk_id": row[3],
                    "section_label": row[4] or "正文",
                    "chunk_text": row[5],  # already with <mark> tags
                    "rank": row[6],
                })
            return results

    def get_chroma_collection(self):
        """Get or create ChromaDB collection for vector search."""
        if self._collection is not None:
            return self._collection

        try:
            import chromadb
            from chromadb.utils import embedding_functions

            self._chroma_client = chromadb.PersistentClient(
                path=self._get_chroma_path()
            )
            self._collection = self._chroma_client.get_or_create_collection(
                name="paper_chunks",
                embedding_function=embedding_functions.SentenceTransformerEmbeddingFunction(
                    model_name="all-MiniLM-L6-v2"
                ),
                metadata={"hnsw:space": "cosine"},
            )
            logger.info("ChromaDB collection initialized")
            return self._collection
        except ImportError:
            logger.warning("chromadb not available, vector search disabled")
            return None
        except Exception as e:
            logger.error("Failed to initialize ChromaDB: %s", e)
            return None

    def _get_chroma_path(self) -> str:
        from atlas.core.config import settings
        return settings.chroma_dir

    def vector_index_chunks(self, paper_id: int, chunks: list[dict]) -> int:
        """Index paper chunks in ChromaDB for semantic search.

        Returns number of chunks indexed.
        """
        collection = self.get_chroma_collection()
        if collection is None:
            return 0

        try:
            documents = []
            metadatas = []
            ids = []

            for i, chunk in enumerate(chunks):
                chunk_id = f"paper_{paper_id}_chunk_{i}"
                documents.append(chunk.get("chunk_text", ""))
                metadatas.append({
                    "paper_id": paper_id,
                    "chunk_index": i,
                    "section_label": chunk.get("section_label", ""),
                })
                ids.append(chunk_id)

            if documents:
                collection.add(
                    documents=documents,
                    metadatas=metadatas,
                    ids=ids,
                )
                logger.info("Vector indexed %d chunks for paper %d", len(documents), paper_id)
            return len(documents)
        except Exception as e:
            logger.error("Vector indexing failed for paper %d: %s", paper_id, e)
            return 0

    def vector_search(
        self, query: str, limit: int = 5, paper_ids: list[int] | None = None
    ) -> list[dict]:
        """Search using semantic similarity via ChromaDB."""
        collection = self.get_chroma_collection()
        if collection is None:
            return []

        try:
            where_filter = None
            if paper_ids:
                where_filter = {"paper_id": {"$in": paper_ids}}

            results = collection.query(
                query_texts=[query],
                n_results=limit,
                where=where_filter,
            )

            output = []
            if results["ids"] and results["ids"][0]:
                for i, doc_id in enumerate(results["ids"][0]):
                    metadata = results["metadatas"][0][i]
                    output.append({
                        "paper_id": metadata.get("paper_id"),
                        "chunk_index": metadata.get("chunk_index"),
                        "section_label": metadata.get("section_label", ""),
                        "chunk_text": results["documents"][0][i],
                        "distance": results.get("distances", [[0]])[0][i],
                    })
            return output
        except Exception as e:
            logger.error("Vector search failed: %s", e)
            return []


# Singleton
index_service = IndexService()

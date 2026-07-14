"""Search orchestration service.

Coordinates the full search pipeline:
1. LLM keyword expansion
2. Concurrent multi-source search
3. Deduplication (DOI exact match → title fuzzy match)
4. Ranking and normalization
5. Persistence to database (paper_service)
"""

import asyncio
import logging
from datetime import datetime

from rapidfuzz import fuzz

from atlas.core.config import settings
from atlas.core.database import get_session
from atlas.core.models import Keyword, SearchLog
from atlas.services.llm_service import LLMService
from atlas.sources.base import SearchResult
from atlas.sources.registry import registry

logger = logging.getLogger(__name__)


class SearchService:
    """Orchestrates search across multiple academic sources."""

    def __init__(self, llm_service: LLMService | None = None) -> None:
        self.llm = llm_service or LLMService()

    async def search(
        self,
        query: str,
        sources: list[str] | None = None,
        max_results: int | None = None,
        expand_keywords: bool = True,
    ) -> dict:
        """Execute a full search pipeline.

        Args:
            query: The user's search query.
            sources: List of source keys (default: all registered).
            max_results: Max results per source (default: from config).
            expand_keywords: Whether to use LLM keyword expansion.

        Returns:
            Dict with keys: papers, keywords, sources_searched, total_count.
        """
        if sources is None:
            sources = settings.default_sources
        if max_results is None:
            max_results = settings.max_search_results

        # Step 1: Expand keywords
        if expand_keywords:
            try:
                expanded = await self.llm.expand_keywords(query)
            except Exception as e:
                logger.warning("Keyword expansion failed, using original query: %s", e)
                expanded = [query]
        else:
            expanded = [query]

        # Step 2: Fan-out search across keywords × sources
        tasks = []
        for keyword in expanded[:5]:  # limit to 5 keywords to avoid too many requests
            for source_key in sources:
                try:
                    source = registry.get(source_key)
                    tasks.append(source.search(keyword, max_results=max_results))
                except KeyError:
                    logger.warning("Skipping unknown source: %s", source_key)

        all_results: list[SearchResult] = []
        results_per_query: dict[str, int] = {}

        if tasks:
            raw_results = await asyncio.gather(*tasks, return_exceptions=True)
            for (keyword, source_key), result in zip(
                [(kw, sk) for kw in expanded[:5] for sk in sources if sk in registry.list_keys()],
                raw_results,
            ):
                if isinstance(result, Exception):
                    logger.error("Search failed for '%s' on %s: %s", keyword, source_key, result)
                    continue
                results_per_query[f"{keyword}@{source_key}"] = len(result)
                all_results.extend(result)

        # Step 3: Deduplicate
        deduped = self._deduplicate(all_results)

        # Step 4: Sort by relevance (citation count + year)
        deduped.sort(
            key=lambda r: (r.citation_count or 0, r.year or 0),
            reverse=True,
        )

        # Step 5: Persist keyword and search log
        self._save_search_history(query, expanded, results_per_query)

        return {
            "papers": [
                {
                    "title": r.title,
                    "authors": r.authors,
                    "abstract": r.abstract,
                    "year": r.year,
                    "doi": r.doi,
                    "url": r.url,
                    "source": r.source,
                    "source_id": r.source_id,
                    "citation_count": r.citation_count,
                    "venue": r.venue,
                    "pdf_url": r.pdf_url,
                }
                for r in deduped
            ],
            "keywords": expanded,
            "sources_searched": sources,
            "total_count": len(deduped),
        }

    def _deduplicate(
        self, results: list[SearchResult], title_threshold: int = 85
    ) -> list[SearchResult]:
        """Deduplicate results by DOI (exact) then title (fuzzy).

        Within each duplicate group, keep the most complete record.
        """
        if not results:
            return []

        # Pass 1: Group by DOI
        doi_groups: dict[str, list[SearchResult]] = {}
        no_doi: list[SearchResult] = []

        for r in results:
            if r.doi:
                doi_groups.setdefault(r.doi.lower(), []).append(r)
            else:
                no_doi.append(r)

        # Merge each DOI group
        merged: list[SearchResult] = []
        seen_dois: set[str] = set()

        for doi, group in doi_groups.items():
            seen_dois.add(doi)
            merged.append(self._merge_group(group))

        # Pass 2: Fuzzy match no-DOI results against merged and each other
        for r in no_doi:
            is_dup = False
            for existing in merged:
                if existing.title and r.title:
                    score = fuzz.ratio(
                        existing.title.lower(), r.title.lower()
                    )
                    if score >= title_threshold:
                        # Merge into existing
                        self._merge_into(existing, r)
                        is_dup = True
                        break
            if not is_dup:
                # Also check against other no-DOI results already added
                for other in merged:
                    if other.doi in seen_dois:
                        continue
                    if other.title and r.title:
                        score = fuzz.ratio(
                            other.title.lower(), r.title.lower()
                        )
                        if score >= title_threshold:
                            self._merge_into(other, r)
                            is_dup = True
                            break
            if not is_dup:
                merged.append(r)

        return merged

    def _merge_group(self, group: list[SearchResult]) -> SearchResult:
        """Merge a group of duplicate results, keeping the richest metadata."""
        best = group[0]
        for other in group[1:]:
            self._merge_into(best, other)
        return best

    @staticmethod
    def _merge_into(target: SearchResult, source: SearchResult) -> None:
        """Merge source into target, filling in missing fields."""
        if not target.abstract and source.abstract:
            target.abstract = source.abstract
        if not target.doi and source.doi:
            target.doi = source.doi
        if target.citation_count is None and source.citation_count is not None:
            target.citation_count = source.citation_count
        elif source.citation_count is not None:
            target.citation_count = max(
                target.citation_count or 0, source.citation_count
            )
        if not target.venue and source.venue:
            target.venue = source.venue
        if not target.pdf_url and source.pdf_url:
            target.pdf_url = source.pdf_url
        if not target.year and source.year:
            target.year = source.year
        if target.citation_count is None and source.citation_count is not None:
            target.citation_count = source.citation_count

    def _save_search_history(
        self,
        query: str,
        expanded: list[str],
        results_per_query: dict[str, int],
    ) -> None:
        """Persist keyword expansion and search log to database."""
        try:
            with get_session() as session:
                keyword = Keyword(
                    original_keyword=query,
                    expanded_keywords=expanded,
                )
                session.add(keyword)
                session.flush()

                for key, count in results_per_query.items():
                    log = SearchLog(
                        keyword_id=keyword.id,
                        source=key,
                        query_text=query,
                        result_count=count,
                    )
                    session.add(log)

                session.commit()
        except Exception as e:
            logger.warning("Failed to save search history: %s", e)

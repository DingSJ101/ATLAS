"""arXiv API data source using the official arxiv Python package."""

import asyncio

import arxiv

from atlas.sources.base import AbstractSource, SearchResult


class ArxivSource(AbstractSource):
    """arXiv academic paper source."""

    name = "arXiv"
    key = "arxiv"

    def __init__(self) -> None:
        self._client = arxiv.Client(
            page_size=50,
            delay_seconds=3.0,
            num_retries=3,
        )

    def _to_result(self, paper: arxiv.Result) -> SearchResult:
        """Convert an arxiv.Result to a normalized SearchResult."""
        return SearchResult(
            title=paper.title or "",
            authors=[a.name for a in paper.authors] if paper.authors else [],
            abstract=paper.summary or "",
            year=paper.published.year if paper.published else None,
            doi=paper.doi,
            url=paper.entry_id or "",
            source=self.key,
            source_id=paper.get_short_id(),
            venue=paper.journal_ref,
            pdf_url=paper.pdf_url,
        )

    async def search(self, query: str, max_results: int = 20) -> list[SearchResult]:
        """Search arXiv for papers matching the query."""
        search = arxiv.Search(
            query=query,
            max_results=min(max_results, 50),
            sort_by=arxiv.SortCriterion.Relevance,
        )

        results = await asyncio.to_thread(
            lambda: list(self._client.results(search))
        )
        return [self._to_result(r) for r in results]

    async def fetch_by_id(self, source_id: str) -> SearchResult | None:
        """Fetch a paper by its arXiv ID."""
        search = arxiv.Search(id_list=[source_id])
        results = await asyncio.to_thread(
            lambda: list(self._client.results(search))
        )
        if results:
            return self._to_result(results[0])
        return None

    async def fetch_pdf_url(self, source_id: str) -> str | None:
        """Return the PDF URL for an arXiv paper."""
        result = await self.fetch_by_id(source_id)
        return result.pdf_url if result else None

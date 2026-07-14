"""Semantic Scholar API data source."""

import httpx

from atlas.sources.base import AbstractSource, SearchResult

SEMANTIC_SCHOLAR_API = "https://api.semanticscholar.org/graph/v1"


class SemanticScholarSource(AbstractSource):
    """Semantic Scholar academic paper source (free tier, no API key required)."""

    name = "Semantic Scholar"
    key = "semantic_scholar"

    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        self._client = client

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is not None:
            return self._client
        return httpx.AsyncClient(
            base_url=SEMANTIC_SCHOLAR_API,
            timeout=httpx.Timeout(30.0),
            headers={"User-Agent": "ATLAS/0.1.0"},
        )

    async def search(self, query: str, max_results: int = 20) -> list[SearchResult]:
        """Search Semantic Scholar for papers matching the query."""
        client = await self._get_client()
        own_client = self._client is None

        try:
            response = await client.get(
                "/paper/search",
                params={
                    "query": query,
                    "limit": min(max_results, 100),
                    "fields": (
                        "title,authors,abstract,year,externalIds,"
                        "url,citationCount,venue,openAccessPdf"
                    ),
                },
            )
            response.raise_for_status()
            data = response.json()

            results = []
            for paper in data.get("data", []):
                authors = [
                    a.get("name", "")
                    for a in paper.get("authors", [])
                ]
                external_ids = paper.get("externalIds") or {}
                open_access = paper.get("openAccessPdf") or {}

                results.append(SearchResult(
                    title=paper.get("title", ""),
                    authors=authors,
                    abstract=paper.get("abstract", ""),
                    year=paper.get("year"),
                    doi=external_ids.get("DOI"),
                    url=paper.get("url", ""),
                    source=self.key,
                    source_id=paper.get("paperId", ""),
                    citation_count=paper.get("citationCount"),
                    venue=paper.get("venue"),
                    pdf_url=open_access.get("url"),
                ))
            return results
        finally:
            if own_client:
                await client.aclose()

    async def fetch_by_id(self, source_id: str) -> SearchResult | None:
        """Fetch a paper by its Semantic Scholar ID."""
        client = await self._get_client()
        own_client = self._client is None

        try:
            response = await client.get(
                f"/paper/{source_id}",
                params={
                    "fields": (
                        "title,authors,abstract,year,externalIds,"
                        "url,citationCount,venue,openAccessPdf"
                    ),
                },
            )
            if response.status_code == 404:
                return None
            response.raise_for_status()
            paper = response.json()

            authors = [
                a.get("name", "")
                for a in paper.get("authors", [])
            ]
            external_ids = paper.get("externalIds") or {}
            open_access = paper.get("openAccessPdf") or {}

            return SearchResult(
                title=paper.get("title", ""),
                authors=authors,
                abstract=paper.get("abstract", ""),
                year=paper.get("year"),
                doi=external_ids.get("DOI"),
                url=paper.get("url", ""),
                source=self.key,
                source_id=paper.get("paperId", ""),
                citation_count=paper.get("citationCount"),
                venue=paper.get("venue"),
                pdf_url=open_access.get("url"),
            )
        finally:
            if own_client:
                await client.aclose()

    async def fetch_pdf_url(self, source_id: str) -> str | None:
        """Return open-access PDF URL if available."""
        result = await self.fetch_by_id(source_id)
        return result.pdf_url if result else None

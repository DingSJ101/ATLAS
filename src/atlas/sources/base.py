"""Abstract base class and dataclass for data sources."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class SearchResult:
    """Normalized search result from any data source."""

    title: str
    authors: list[str] = field(default_factory=list)
    abstract: str = ""
    year: int | None = None
    doi: str | None = None
    url: str = ""
    source: str = ""
    source_id: str = ""
    citation_count: int | None = None
    venue: str | None = None
    pdf_url: str | None = None


class AbstractSource(ABC):
    """Contract that every data source must implement."""

    name: str = ""
    key: str = ""

    @abstractmethod
    async def search(self, query: str, max_results: int = 20) -> list[SearchResult]:
        """Search this source and return normalized results."""

    @abstractmethod
    async def fetch_by_id(self, source_id: str) -> SearchResult | None:
        """Fetch a single paper by its native identifier."""

    async def fetch_pdf_url(self, source_id: str) -> str | None:
        """Return direct PDF download URL, or None if unavailable."""
        return None

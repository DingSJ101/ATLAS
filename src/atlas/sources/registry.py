"""Source registry for discovery and dispatch."""

from atlas.sources.base import AbstractSource
from atlas.sources.arxiv import ArxivSource
from atlas.sources.semantic_scholar import SemanticScholarSource


class SourceRegistry:
    """Registry of available data sources."""

    def __init__(self) -> None:
        self._sources: dict[str, AbstractSource] = {}
        self._register_defaults()

    def _register_defaults(self) -> None:
        """Register built-in sources."""
        self.register(ArxivSource())
        self.register(SemanticScholarSource())

    def register(self, source: AbstractSource) -> None:
        """Register a data source."""
        self._sources[source.key] = source

    def get(self, key: str) -> AbstractSource:
        """Get a source by key. Raises KeyError if not found."""
        if key not in self._sources:
            raise KeyError(f"Unknown source: {key}. Available: {list(self._sources)}")
        return self._sources[key]

    def get_all(self) -> list[AbstractSource]:
        """Get all registered sources."""
        return list(self._sources.values())

    def get_by_keys(self, keys: list[str]) -> list[AbstractSource]:
        """Get multiple sources by their keys."""
        return [self.get(k) for k in keys]

    def list_keys(self) -> list[str]:
        """List all registered source keys."""
        return list(self._sources.keys())


# Global instance
registry = SourceRegistry()

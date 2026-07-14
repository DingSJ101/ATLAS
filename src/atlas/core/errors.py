"""Custom exception hierarchy for ATLAS."""


class AtlasError(Exception):
    """Base exception for all ATLAS errors."""


class ConfigError(AtlasError):
    """Configuration-related errors."""


class SourceError(AtlasError):
    """Base error for data source operations."""


class SourceAuthError(SourceError):
    """Authentication error with a data source."""


class SourceRateLimitError(SourceError):
    """Rate limit hit on a data source."""


class PaperNotFoundError(AtlasError):
    """Paper not found in local database."""


class PDFDownloadError(AtlasError):
    """PDF download failed."""


class PDFParseError(AtlasError):
    """PDF text extraction failed."""


class LLMError(AtlasError):
    """LLM API call failed."""


class IndexError(AtlasError):
    """Knowledge base indexing failed."""


class SearchError(AtlasError):
    """Search operation failed."""

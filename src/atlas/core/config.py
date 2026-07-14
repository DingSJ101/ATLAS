"""Application configuration via pydantic-settings."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """ATLAS configuration loaded from environment variables and .env file.

    All settings prefixed with ATLAS_.
    """

    model_config = SettingsConfigDict(
        env_prefix="ATLAS_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Data storage
    db_path: str = str(Path.home() / ".atlas" / "atlas.db")
    pdf_dir: str = str(Path.home() / ".atlas" / "pdfs")
    chroma_dir: str = str(Path.home() / ".atlas" / "chroma")

    # LLM
    anthropic_api_key: str = ""
    default_model: str = "claude-sonnet-4-6-20250514"

    # Search defaults
    max_search_results: int = 20
    default_sources: list[str] = ["arxiv", "semantic_scholar"]

    # Logging
    log_level: str = "INFO"

    def ensure_dirs(self) -> None:
        """Create data directories if they don't exist."""
        for path_str in [self.db_path, self.pdf_dir, self.chroma_dir]:
            path = Path(path_str)
            if path.suffix:
                path.parent.mkdir(parents=True, exist_ok=True)
            else:
                path.mkdir(parents=True, exist_ok=True)


settings = Settings()

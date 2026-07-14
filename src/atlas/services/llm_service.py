"""Claude API wrapper for LLM operations.

Responsibilities:
- Keyword expansion (generate related search terms)
- Paper summarization (future)
- Structured extraction (future)
"""

import json
import logging

import anthropic

from atlas.core.config import settings
from atlas.core.errors import LLMError

logger = logging.getLogger(__name__)

KEYWORD_EXPANSION_PROMPT = """You are a research librarian helping with literature search.

Given a research topic or keyword, generate 5-10 related search keywords or phrases that would help find relevant academic papers.

Rules:
- Include the original keyword
- Include broader and narrower terms
- Include synonyms and alternative phrasings
- Include English translations if the input is not in English
- Make each keyword specific enough for academic search
- Return ONLY a JSON array of strings, no other text

Example:
Input: "transformer attention mechanism"
Output: ["transformer attention mechanism", "self-attention", "multi-head attention", "scaled dot-product attention", "cross-attention", "transformer architecture", "positional encoding transformer", "attention is all you need"]"""


class LLMService:
    """Thin wrapper around Anthropic Claude API."""

    def __init__(self, client: anthropic.Anthropic | None = None) -> None:
        self._client = client

    @property
    def client(self) -> anthropic.Anthropic:
        if self._client is None:
            if not settings.anthropic_api_key:
                raise LLMError(
                    "ANTHROPIC_API_KEY not configured. "
                    "Set ATLAS_ANTHROPIC_API_KEY env var or add it to .env file."
                )
            self._client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
        return self._client

    async def expand_keywords(
        self, query: str, model: str | None = None
    ) -> list[str]:
        """Expand a research query into related search keywords.

        Args:
            query: The user's research topic or keyword.
            model: Claude model override (default from settings).

        Returns:
            List of expanded keywords (always includes the original query).
        """
        try:
            response = self.client.messages.create(
                model=model or settings.default_model,
                max_tokens=512,
                temperature=0.7,
                system=KEYWORD_EXPANSION_PROMPT,
                messages=[
                    {"role": "user", "content": f"Query: {query}"}
                ],
            )

            text = response.content[0].text.strip()
            # Parse the JSON array from response
            # Handle potential markdown code fences
            if text.startswith("```"):
                text = text.split("\n", 1)[1]
                if text.endswith("```"):
                    text = text[:-3]
            keywords = json.loads(text)
            logger.info("Expanded '%s' → %d keywords", query, len(keywords))
            return keywords

        except json.JSONDecodeError as e:
            logger.warning("Failed to parse keyword expansion response: %s", e)
            # Fallback: return just the original query
            return [query]
        except anthropic.APIError as e:
            raise LLMError(f"Claude API error: {e}") from e

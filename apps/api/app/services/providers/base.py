from abc import ABC, abstractmethod


class EmbeddingProvider(ABC):
    """Provider abstraction for text embeddings."""

    name: str = "base"

    @abstractmethod
    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Embed a batch of texts. Returns one vector per input text."""


class LLMProvider(ABC):
    """Provider abstraction for report/summary generation."""

    name: str = "base"

    @abstractmethod
    def generate(self, prompt: str, *, max_output_tokens: int = 4096) -> str:
        """Generate text for a prompt."""

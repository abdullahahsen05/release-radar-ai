import hashlib
import json
import math

from app.core.config import get_settings
from app.services.providers.base import EmbeddingProvider, LLMProvider


class MockEmbeddingProvider(EmbeddingProvider):
    """Deterministic hash-based embeddings for tests and offline development."""

    name = "mock"

    def __init__(self, dimensions: int | None = None) -> None:
        self._dimensions = dimensions or get_settings().embedding_dimensions

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(text) for text in texts]

    def _embed(self, text: str) -> list[float]:
        # Derive a stable pseudo-random unit vector from the text hash so the
        # same text always maps to the same vector.
        values: list[float] = []
        counter = 0
        while len(values) < self._dimensions:
            digest = hashlib.sha256(f"{counter}:{text}".encode()).digest()
            values.extend(byte / 255.0 - 0.5 for byte in digest)
            counter += 1
        vector = values[: self._dimensions]
        norm = math.sqrt(sum(v * v for v in vector)) or 1.0
        return [v / norm for v in vector]


class MockLLMProvider(LLMProvider):
    """Canned LLM responses for tests: echoes a structured stub report."""

    name = "mock"

    def __init__(self, response: str | None = None) -> None:
        self._response = response

    def generate(self, prompt: str, *, max_output_tokens: int = 4096) -> str:
        if self._response is not None:
            return self._response
        return json.dumps(
            {
                "executive_summary": "Mock report generated for testing.",
                "note": "This is a deterministic mock response.",
                "prompt_length": len(prompt),
            }
        )

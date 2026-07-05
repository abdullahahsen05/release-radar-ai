import time
from typing import Any

import httpx
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential

from app.core.config import get_settings
from app.core.errors import ExternalServiceError
from app.core.http import create_http_client
from app.core.logging import get_logger
from app.services.providers.base import EmbeddingProvider, LLMProvider

logger = get_logger(__name__)

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta"
EMBEDDING_MODEL = "gemini-embedding-001"
# Alias that always points at the current lowest-cost Flash-Lite model.
GENERATION_MODEL = "gemini-flash-lite-latest"

_EMBED_BATCH_SIZE = 100
_EMBED_BATCH_PAUSE_SECONDS = 2.0


def _is_retryable(exc: BaseException) -> bool:
    if isinstance(exc, httpx.TransportError):
        return True
    return isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code in (
        429,
        500,
        502,
        503,
        504,
    )


_retry_policy = retry(
    retry=retry_if_exception(_is_retryable),
    stop=stop_after_attempt(4),
    wait=wait_exponential(multiplier=2, min=2, max=60),
    reraise=True,
)

# Embedding runs in large batches against per-minute free-tier quotas; waiting
# out a full quota window is cheaper than failing the whole scan.
_embed_retry_policy = retry(
    retry=retry_if_exception(_is_retryable),
    stop=stop_after_attempt(7),
    wait=wait_exponential(multiplier=5, min=5, max=90),
    reraise=True,
)


class GeminiEmbeddingProvider(EmbeddingProvider):
    name = "gemini"

    def __init__(self, api_key: str | None = None, model: str = EMBEDDING_MODEL) -> None:
        settings = get_settings()
        self._api_key = api_key or settings.gemini_api_key
        if not self._api_key:
            raise ExternalServiceError("GEMINI_API_KEY is not configured")
        self._model = model
        self._dimensions = settings.embedding_dimensions
        self._client = create_http_client(
            base_url=GEMINI_API_BASE,
            timeout=settings.external_api_timeout_seconds,
            headers={"x-goog-api-key": self._api_key},
        )

    @_embed_retry_policy
    def _post(self, path: str, payload: dict[str, Any]) -> httpx.Response:
        response = self._client.post(path, json=payload)
        response.raise_for_status()
        return response

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for start in range(0, len(texts), _EMBED_BATCH_SIZE):
            if start > 0:
                time.sleep(_EMBED_BATCH_PAUSE_SECONDS)  # stay under per-minute quota
            batch = texts[start : start + _EMBED_BATCH_SIZE]
            payload = {
                "requests": [
                    {
                        "model": f"models/{self._model}",
                        "content": {"parts": [{"text": text}]},
                        "outputDimensionality": self._dimensions,
                    }
                    for text in batch
                ]
            }
            try:
                data = self._post(f"/models/{self._model}:batchEmbedContents", payload).json()
            except httpx.HTTPError as exc:
                raise ExternalServiceError(
                    "Gemini embedding request failed", details={"batch_size": len(batch)}
                ) from exc
            embeddings = data.get("embeddings")
            if not isinstance(embeddings, list) or len(embeddings) != len(batch):
                raise ExternalServiceError("Gemini embedding response malformed")
            vectors.extend(item["values"] for item in embeddings)
        return vectors


class GeminiLLMProvider(LLMProvider):
    name = "gemini"

    def __init__(self, api_key: str | None = None, model: str = GENERATION_MODEL) -> None:
        settings = get_settings()
        self._api_key = api_key or settings.gemini_api_key
        if not self._api_key:
            raise ExternalServiceError("GEMINI_API_KEY is not configured")
        self._model = model
        self._client = create_http_client(
            base_url=GEMINI_API_BASE,
            timeout=max(settings.external_api_timeout_seconds, 60.0),
            headers={"x-goog-api-key": self._api_key},
        )

    @_retry_policy
    def _post(self, path: str, payload: dict[str, Any]) -> httpx.Response:
        response = self._client.post(path, json=payload)
        response.raise_for_status()
        return response

    def generate(self, prompt: str, *, max_output_tokens: int = 4096) -> str:
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "maxOutputTokens": max_output_tokens,
                "temperature": 0.2,
            },
        }
        try:
            data = self._post(f"/models/{self._model}:generateContent", payload).json()
        except httpx.HTTPError as exc:
            raise ExternalServiceError("Gemini generation request failed") from exc
        try:
            parts = data["candidates"][0]["content"]["parts"]
            return "".join(part.get("text", "") for part in parts)
        except (KeyError, IndexError, TypeError) as exc:
            raise ExternalServiceError(
                "Gemini generation response malformed",
                details={"keys": sorted(data.keys()) if isinstance(data, dict) else []},
            ) from exc

import json

import pytest
import respx

from app.core.config import get_settings
from app.core.errors import ExternalServiceError
from app.services.providers.gemini import GeminiEmbeddingProvider, GeminiLLMProvider
from app.services.providers.mock import MockEmbeddingProvider, MockLLMProvider


def test_mock_embeddings_are_deterministic_and_normalized() -> None:
    provider = MockEmbeddingProvider()
    first = provider.embed_texts(["hello", "world"])
    second = provider.embed_texts(["hello", "world"])
    assert first == second
    assert first[0] != first[1]
    assert len(first[0]) == get_settings().embedding_dimensions
    norm = sum(v * v for v in first[0])
    assert abs(norm - 1.0) < 1e-6


def test_mock_llm_returns_json() -> None:
    provider = MockLLMProvider()
    result = json.loads(provider.generate("prompt"))
    assert "executive_summary" in result


def test_mock_llm_custom_response() -> None:
    provider = MockLLMProvider(response="custom")
    assert provider.generate("anything") == "custom"


@respx.mock
def test_gemini_embeddings_batch() -> None:
    dims = get_settings().embedding_dimensions
    route = respx.post(
        "https://generativelanguage.googleapis.com/v1beta/models/"
        "gemini-embedding-001:batchEmbedContents"
    ).respond(json={"embeddings": [{"values": [0.1] * dims}, {"values": [0.2] * dims}]})
    provider = GeminiEmbeddingProvider(api_key="test-key")
    vectors = provider.embed_texts(["a", "b"])
    assert len(vectors) == 2
    assert route.call_count == 1


@respx.mock
def test_gemini_generate() -> None:
    respx.post(
        "https://generativelanguage.googleapis.com/v1beta/models/"
        "gemini-flash-lite-latest:generateContent"
    ).respond(json={"candidates": [{"content": {"parts": [{"text": "generated report"}]}}]})
    provider = GeminiLLMProvider(api_key="test-key")
    assert provider.generate("write a report") == "generated report"


def test_gemini_requires_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    get_settings.cache_clear()
    if get_settings().gemini_api_key:
        pytest.skip("GEMINI_API_KEY configured in environment")
    with pytest.raises(ExternalServiceError):
        GeminiEmbeddingProvider()

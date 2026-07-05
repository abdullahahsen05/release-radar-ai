from app.core.config import get_settings
from app.core.errors import ExternalServiceError
from app.services.providers.base import EmbeddingProvider, LLMProvider
from app.services.providers.gemini import GeminiEmbeddingProvider, GeminiLLMProvider
from app.services.providers.mock import MockEmbeddingProvider, MockLLMProvider


def get_embedding_provider() -> EmbeddingProvider:
    provider = get_settings().embedding_provider
    if provider == "gemini":
        return GeminiEmbeddingProvider()
    if provider == "mock":
        return MockEmbeddingProvider()
    raise ExternalServiceError(f"Embedding provider not implemented: {provider}")


def get_llm_provider() -> LLMProvider:
    provider = get_settings().llm_provider
    if provider == "gemini":
        return GeminiLLMProvider()
    if provider == "mock":
        return MockLLMProvider()
    raise ExternalServiceError(f"LLM provider not implemented: {provider}")

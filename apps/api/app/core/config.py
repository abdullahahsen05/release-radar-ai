from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

APP_VERSION = "0.1.0"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: Literal["development", "test", "production"] = "development"
    app_name: str = "Release Radar"
    api_base_url: str = "http://localhost:8000"

    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/release_radar"
    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""

    github_token: str = ""
    gemini_api_key: str = ""
    openai_api_key: str = ""

    llm_provider: Literal["gemini", "openai", "mock"] = "gemini"
    embedding_provider: Literal["gemini", "openai", "mock"] = "gemini"
    embedding_dimensions: int = 768

    log_level: str = "INFO"
    cors_origins: str = "http://localhost:3000"

    # Bind outgoing HTTP sockets to IPv4. Enable on networks with a broken
    # IPv6 route, where requests to dual-stack hosts stall until timeout.
    force_ipv4: bool = False

    # Scan cost caps (hard limits by design; see docs/RELEASE_RADAR_ARCHITECTURE_SYSTEM.md §3.3)
    max_files_per_scan: int = Field(default=200, ge=1)
    max_file_size_bytes: int = Field(default=200_000, ge=1)
    max_total_fetch_bytes: int = Field(default=5_000_000, ge=1)
    max_dependencies_per_scan: int = Field(default=150, ge=1)
    max_release_sources_per_dependency: int = Field(default=5, ge=1)
    max_evidence_chunks_per_dependency: int = Field(default=20, ge=1)
    max_evidence_chunks_per_scan: int = Field(default=800, ge=1)
    external_api_timeout_seconds: float = Field(default=20.0, gt=0)

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()

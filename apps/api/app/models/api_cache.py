from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, Index, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin


class ApiCache(Base, UUIDPrimaryKeyMixin, CreatedAtMixin):
    """TTL cache for external API responses (npm, GitHub releases, OSV)."""

    __tablename__ = "api_cache"
    __table_args__ = (Index("ix_api_cache_expires_at", "expires_at"),)

    cache_key: Mapped[str] = mapped_column(String(500), unique=True, nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

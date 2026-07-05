import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CreatedAtMixin, TimestampMixin, UUIDPrimaryKeyMixin


class Repo(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "repos"
    __table_args__ = (UniqueConstraint("provider", "owner", "name"),)

    provider: Mapped[str] = mapped_column(String(50), default="github", nullable=False)
    owner: Mapped[str] = mapped_column(String(200), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    url: Mapped[str] = mapped_column(String(500), nullable=False)
    default_branch: Mapped[str | None] = mapped_column(String(200))
    last_scanned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class RepoFile(Base, UUIDPrimaryKeyMixin, CreatedAtMixin):
    __tablename__ = "repo_files"
    __table_args__ = (Index("ix_repo_files_scan_id", "scan_id"),)

    scan_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("scan_jobs.id", ondelete="CASCADE"), nullable=False
    )
    path: Mapped[str] = mapped_column(String(1000), nullable=False)
    file_type: Mapped[str] = mapped_column(String(50), nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    content_excerpt: Mapped[str | None] = mapped_column(Text)

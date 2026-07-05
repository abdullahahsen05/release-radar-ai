import uuid
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import ForeignKey, Index, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin

EMBEDDING_DIMENSIONS = 768


class EvidenceChunk(Base, UUIDPrimaryKeyMixin, CreatedAtMixin):
    __tablename__ = "evidence_chunks"
    __table_args__ = (
        Index("ix_evidence_chunks_scan_id", "scan_id"),
        Index("ix_evidence_chunks_dependency_id", "dependency_id"),
        Index("ix_evidence_chunks_chunk_hash", "chunk_hash"),
    )

    scan_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("scan_jobs.id", ondelete="CASCADE"), nullable=False
    )
    dependency_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("dependencies.id", ondelete="CASCADE")
    )
    source_type: Mapped[str] = mapped_column(String(50), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(1000))
    chunk_text: Mapped[str] = mapped_column(Text, nullable=False)
    chunk_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    embedding: Mapped[Any | None] = mapped_column(
        Vector(EMBEDDING_DIMENSIONS)  # type: ignore[no-untyped-call]
    )
    extra: Mapped[dict[str, Any] | None] = mapped_column("metadata", JSONB)

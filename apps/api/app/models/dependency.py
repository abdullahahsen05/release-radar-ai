import uuid

from sqlalchemy import ForeignKey, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin


class Dependency(Base, UUIDPrimaryKeyMixin, CreatedAtMixin):
    __tablename__ = "dependencies"
    __table_args__ = (
        Index("ix_dependencies_scan_id", "scan_id"),
        Index("ix_dependencies_package_name", "package_name"),
    )

    scan_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("scan_jobs.id", ondelete="CASCADE"), nullable=False
    )
    package_name: Mapped[str] = mapped_column(String(300), nullable=False)
    current_version: Mapped[str | None] = mapped_column(String(100))
    latest_version: Mapped[str | None] = mapped_column(String(100))
    ecosystem: Mapped[str] = mapped_column(String(50), default="npm", nullable=False)
    dependency_type: Mapped[str] = mapped_column(String(50), default="dependencies", nullable=False)
    category: Mapped[str | None] = mapped_column(String(50))
    source_file: Mapped[str | None] = mapped_column(String(1000))


class DependencyUsage(Base, UUIDPrimaryKeyMixin, CreatedAtMixin):
    __tablename__ = "dependency_usages"
    __table_args__ = (Index("ix_dependency_usages_dependency_id", "dependency_id"),)

    dependency_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("dependencies.id", ondelete="CASCADE"), nullable=False
    )
    file_path: Mapped[str] = mapped_column(String(1000), nullable=False)
    line_start: Mapped[int | None] = mapped_column(Integer)
    line_end: Mapped[int | None] = mapped_column(Integer)
    snippet: Mapped[str | None] = mapped_column(Text)
    usage_type: Mapped[str] = mapped_column(String(50), default="import", nullable=False)

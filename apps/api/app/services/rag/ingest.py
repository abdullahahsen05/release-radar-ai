import uuid
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import get_logger
from app.models.evidence import EvidenceChunk
from app.services.intel import EnrichedDependency
from app.services.providers.base import EmbeddingProvider
from app.services.rag.chunker import chunk_text
from app.services.scanner.usage_scanner import UsageRecord

logger = get_logger(__name__)


@dataclass
class _PendingChunk:
    dependency_id: uuid.UUID | None
    source_type: str
    source_url: str | None
    text: str
    chunk_hash: str
    extra: dict[str, Any] = field(default_factory=dict)


def _build_pending_chunks(
    enriched: list[EnrichedDependency],
    usages: list[UsageRecord],
    dependency_ids: dict[str, uuid.UUID],
    *,
    max_per_dependency: int,
) -> list[_PendingChunk]:
    pending: list[_PendingChunk] = []

    for item in enriched:
        package = item.dependency.package_name
        dep_id = dependency_ids.get(package)
        count = 0

        if item.npm_info is not None and item.npm_info.description:
            summary = (
                f"{package}: {item.npm_info.description} "
                f"(latest version {item.npm_info.latest_version or 'unknown'})"
            )
            for chunk in chunk_text(summary):
                pending.append(
                    _PendingChunk(
                        dependency_id=dep_id,
                        source_type="npm_metadata",
                        source_url=item.npm_info.homepage,
                        text=chunk.text,
                        chunk_hash=chunk.chunk_hash,
                        extra={"package": package},
                    )
                )
                count += 1

        for release in item.releases:
            if count >= max_per_dependency:
                break
            release_text = f"{package} release {release.tag}"
            if release.name and release.name != release.tag:
                release_text += f" ({release.name})"
            if release.body:
                release_text += f"\n\n{release.body}"
            for chunk in chunk_text(release_text):
                if count >= max_per_dependency:
                    break
                pending.append(
                    _PendingChunk(
                        dependency_id=dep_id,
                        source_type="release_note",
                        source_url=release.url,
                        text=chunk.text,
                        chunk_hash=chunk.chunk_hash,
                        extra={"package": package, "version": release.tag},
                    )
                )
                count += 1

        for vuln in item.vulnerabilities:
            if count >= max_per_dependency:
                break
            vuln_text = (
                f"Security advisory {vuln.osv_id} for {package}: {vuln.summary or 'no summary'}."
            )
            if vuln.affected_range:
                vuln_text += f" Affected versions: {vuln.affected_range}."
            if vuln.fixed_version:
                vuln_text += f" Fixed in {vuln.fixed_version}."
            url = None
            if vuln.references:
                url = vuln.references[0].get("url")
            for chunk in chunk_text(vuln_text):
                if count >= max_per_dependency:
                    break
                pending.append(
                    _PendingChunk(
                        dependency_id=dep_id,
                        source_type="osv_advisory",
                        source_url=url,
                        text=chunk.text,
                        chunk_hash=chunk.chunk_hash,
                        extra={"package": package, "severity": vuln.severity},
                    )
                )
                count += 1

    usage_counts: dict[str, int] = {}
    for usage in usages:
        dep_id = dependency_ids.get(usage.package_name)
        usage_counts[usage.package_name] = usage_counts.get(usage.package_name, 0) + 1
        if usage_counts[usage.package_name] > 5:  # a few examples per package suffice
            continue
        text = (
            f"{usage.package_name} is used in {usage.file_path} "
            f"(line {usage.line_start}, {usage.usage_type}): {usage.snippet}"
        )
        for chunk in chunk_text(text):
            pending.append(
                _PendingChunk(
                    dependency_id=dep_id,
                    source_type="usage_snippet",
                    source_url=None,
                    text=chunk.text,
                    chunk_hash=chunk.chunk_hash,
                    extra={
                        "package": usage.package_name,
                        "file_path": usage.file_path,
                        "line_start": usage.line_start,
                        "usage_type": usage.usage_type,
                    },
                )
            )
    return pending


def ingest_evidence(
    session: Session,
    scan_id: uuid.UUID,
    enriched: list[EnrichedDependency],
    usages: list[UsageRecord],
    dependency_ids: dict[str, uuid.UUID],
    embedding_provider: EmbeddingProvider,
) -> list[EvidenceChunk]:
    """Chunk, dedupe, embed, and store evidence for a scan."""
    settings = get_settings()

    pending = _build_pending_chunks(
        enriched,
        usages,
        dependency_ids,
        max_per_dependency=settings.max_evidence_chunks_per_dependency,
    )

    # global dedupe + scan cap
    seen_hashes: set[str] = set()
    unique: list[_PendingChunk] = []
    for chunk in pending:
        if chunk.chunk_hash in seen_hashes:
            continue
        seen_hashes.add(chunk.chunk_hash)
        unique.append(chunk)
        if len(unique) >= settings.max_evidence_chunks_per_scan:
            logger.warning("evidence_chunk_cap_reached", cap=settings.max_evidence_chunks_per_scan)
            break

    vectors = embedding_provider.embed_texts([c.text for c in unique]) if unique else []

    records: list[EvidenceChunk] = []
    for chunk, vector in zip(unique, vectors, strict=True):
        record = EvidenceChunk(
            scan_id=scan_id,
            dependency_id=chunk.dependency_id,
            source_type=chunk.source_type,
            source_url=chunk.source_url,
            chunk_text=chunk.text,
            chunk_hash=chunk.chunk_hash,
            embedding=vector,
            extra=chunk.extra,
        )
        session.add(record)
        records.append(record)
    session.flush()

    logger.info("evidence_ingested", scan_id=str(scan_id), chunks=len(records))
    return records

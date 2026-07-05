import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.evidence import EvidenceChunk
from app.services.providers.base import EmbeddingProvider


def retrieve_evidence(
    session: Session,
    scan_id: uuid.UUID,
    *,
    dependency_id: uuid.UUID | None = None,
    query: str | None = None,
    embedding_provider: EmbeddingProvider | None = None,
    limit: int = 8,
) -> list[EvidenceChunk]:
    """Hybrid evidence retrieval for a scan.

    1. Filter by scan (and dependency when given) — the keyword stage.
    2. Rank by vector similarity when a query and provider are available.
    3. Fall back to newest-first ordering otherwise.
    """
    stmt = select(EvidenceChunk).where(EvidenceChunk.scan_id == scan_id)
    if dependency_id is not None:
        stmt = stmt.where(EvidenceChunk.dependency_id == dependency_id)

    if query and embedding_provider is not None:
        query_vector = embedding_provider.embed_texts([query])[0]
        stmt = stmt.where(EvidenceChunk.embedding.isnot(None)).order_by(
            EvidenceChunk.embedding.cosine_distance(query_vector)
        )
    else:
        stmt = stmt.order_by(EvidenceChunk.created_at.desc())

    return list(session.execute(stmt.limit(limit)).scalars())

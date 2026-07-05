from sqlalchemy.orm import Session

from app.models import Dependency, Repo, ScanJob
from app.services.intel import EnrichedDependency
from app.services.npm.client import NpmPackageInfo
from app.services.providers.mock import MockEmbeddingProvider
from app.services.rag.ingest import ingest_evidence
from app.services.rag.retriever import retrieve_evidence
from app.services.releases.github_releases import ReleaseInfo
from app.services.scanner.dependencies import ParsedDependency
from app.services.scanner.usage_scanner import UsageRecord
from app.tests.integration.conftest import requires_database


def _setup_scan(db_session: Session) -> tuple[ScanJob, Dependency]:
    repo = Repo(owner="example", name="rag-test", url="https://github.com/example/rag-test")
    db_session.add(repo)
    db_session.flush()
    job = ScanJob(repo_id=repo.id)
    db_session.add(job)
    db_session.flush()
    dep = Dependency(scan_id=job.id, package_name="next", current_version="13.4.0")
    db_session.add(dep)
    db_session.flush()
    return job, dep


def _enriched_next() -> EnrichedDependency:
    parsed = ParsedDependency(
        package_name="next",
        current_version="13.4.0",
        spec="^13.4.0",
        dependency_type="dependencies",
        category="framework",
        source_file="package.json",
    )
    return EnrichedDependency(
        dependency=parsed,
        npm_info=NpmPackageInfo(
            name="next",
            latest_version="15.3.1",
            repository_url="git+https://github.com/vercel/next.js.git",
            homepage="https://nextjs.org",
            description="The React Framework",
            latest_published_at=None,
        ),
        releases=[
            ReleaseInfo(
                tag="v15.0.0",
                name="Next.js 15",
                body="## Breaking changes\nThe minimum React version is now 19. "
                "Middleware API signatures changed and must be migrated carefully.",
                url="https://github.com/vercel/next.js/releases/tag/v15.0.0",
                published_at="2026-01-01T00:00:00Z",
            )
        ],
        vulnerabilities=[],
    )


@requires_database
def test_ingest_and_retrieve_evidence(db_session: Session) -> None:
    job, dep = _setup_scan(db_session)
    provider = MockEmbeddingProvider()
    usages = [
        UsageRecord(
            package_name="next",
            file_path="middleware.ts",
            line_start=1,
            line_end=1,
            snippet="export function middleware() {}",
            usage_type="next_middleware",
        )
    ]

    records = ingest_evidence(
        db_session, job.id, [_enriched_next()], usages, {"next": dep.id}, provider
    )
    assert len(records) >= 3  # npm metadata + release + usage
    source_types = {r.source_type for r in records}
    assert {"npm_metadata", "release_note", "usage_snippet"} <= source_types
    assert all(r.embedding is not None for r in records)

    results = retrieve_evidence(
        db_session,
        job.id,
        dependency_id=dep.id,
        query="breaking changes in middleware",
        embedding_provider=provider,
        limit=5,
    )
    assert results
    assert all(r.dependency_id == dep.id for r in results)

    fallback = retrieve_evidence(db_session, job.id, limit=3)
    assert len(fallback) <= 3
    assert fallback


@requires_database
def test_ingest_dedupes_identical_chunks(db_session: Session) -> None:
    job, dep = _setup_scan(db_session)
    provider = MockEmbeddingProvider()
    enriched = _enriched_next()

    records = ingest_evidence(
        db_session, job.id, [enriched, enriched], [], {"next": dep.id}, provider
    )
    hashes = [r.chunk_hash for r in records]
    assert len(hashes) == len(set(hashes))

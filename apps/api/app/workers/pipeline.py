"""Scan pipeline: the ordered, deterministic steps a worker runs for one scan.

Steps write to the database incrementally and update job progress so the API
can report scan status while the pipeline runs.
"""

import uuid
from dataclasses import dataclass, field

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.core.logging import get_logger
from app.models import (
    Dependency,
    DependencyUsage,
    ReleaseSource,
    Repo,
    RepoFile,
    RiskFinding,
    ScanJob,
    Vulnerability,
)
from app.models.evidence import EvidenceChunk
from app.services.github.client import GitHubClient
from app.services.github.fetcher import RepoSnapshot, fetch_repo_snapshot
from app.services.intel import EnrichedDependency, enrich_dependencies
from app.services.npm.client import NpmClient
from app.services.osv.client import OsvClient
from app.services.providers.base import EmbeddingProvider, LLMProvider
from app.services.rag.ingest import ingest_evidence
from app.services.reports.generator import generate_report
from app.services.risk.scoring import assess_all
from app.services.scanner.dependencies import DependencyScanResult, scan_dependencies
from app.services.scanner.detectors import detect_special_usages
from app.services.scanner.usage_scanner import UsageRecord, scan_usages

logger = get_logger(__name__)

PIPELINE_STEPS = [
    "fetch_repo",
    "parse_dependencies",
    "enrich_dependencies",
    "scan_usage",
    "ingest_evidence",
    "score_risk",
    "generate_report",
    "run_eval_checks",
]

_EXCERPT_CHARS = 2000


@dataclass
class PipelineContext:
    session: Session
    scan: ScanJob
    repo: Repo
    github: GitHubClient
    npm: NpmClient
    osv: OsvClient
    embedding_provider: EmbeddingProvider
    llm_provider: LLMProvider

    snapshot: RepoSnapshot | None = None
    scan_result: DependencyScanResult | None = None
    enriched: list[EnrichedDependency] = field(default_factory=list)
    usages: list[UsageRecord] = field(default_factory=list)
    dependency_ids: dict[str, uuid.UUID] = field(default_factory=dict)


def _clear_previous_results(session: Session, scan_id: uuid.UUID) -> None:
    """Idempotency guard: a retried scan starts from a clean slate."""
    dep_ids = select(Dependency.id).where(Dependency.scan_id == scan_id).scalar_subquery()
    session.execute(delete(DependencyUsage).where(DependencyUsage.dependency_id.in_(dep_ids)))
    session.execute(delete(ReleaseSource).where(ReleaseSource.dependency_id.in_(dep_ids)))
    session.execute(delete(Vulnerability).where(Vulnerability.dependency_id.in_(dep_ids)))
    session.execute(delete(EvidenceChunk).where(EvidenceChunk.scan_id == scan_id))
    session.execute(delete(RiskFinding).where(RiskFinding.scan_id == scan_id))
    session.execute(delete(RepoFile).where(RepoFile.scan_id == scan_id))
    session.execute(delete(Dependency).where(Dependency.scan_id == scan_id))
    session.flush()


def _step_fetch_repo(ctx: PipelineContext) -> None:
    snapshot = fetch_repo_snapshot(ctx.github, ctx.repo.owner, ctx.repo.name, ctx.scan.branch)
    ctx.snapshot = snapshot
    ctx.repo.default_branch = snapshot.metadata.default_branch
    for file in snapshot.files:
        ctx.session.add(
            RepoFile(
                scan_id=ctx.scan.id,
                path=file.path,
                file_type=file.file_type,
                content_hash=file.content_hash,
                content_excerpt=file.content[:_EXCERPT_CHARS],
            )
        )
    ctx.session.flush()


def _step_parse_dependencies(ctx: PipelineContext) -> None:
    assert ctx.snapshot is not None
    ctx.scan_result = scan_dependencies(ctx.snapshot.files)
    for parsed in ctx.scan_result.dependencies:
        record = Dependency(
            scan_id=ctx.scan.id,
            package_name=parsed.package_name,
            current_version=parsed.current_version,
            ecosystem=parsed.ecosystem,
            dependency_type=parsed.dependency_type,
            category=parsed.category,
            source_file=parsed.source_file,
        )
        ctx.session.add(record)
        ctx.session.flush()
        ctx.dependency_ids[parsed.package_name] = record.id


def _step_enrich_dependencies(ctx: PipelineContext) -> None:
    assert ctx.scan_result is not None
    ctx.enriched = enrich_dependencies(
        ctx.session,
        ctx.scan_result.dependencies,
        npm=ctx.npm,
        github=ctx.github,
        osv=ctx.osv,
    )
    for item in ctx.enriched:
        dep_id = ctx.dependency_ids.get(item.dependency.package_name)
        if dep_id is None:
            continue
        record = ctx.session.get(Dependency, dep_id)
        if record is not None and item.latest_version:
            record.latest_version = item.latest_version
        for release in item.releases:
            ctx.session.add(
                ReleaseSource(
                    dependency_id=dep_id,
                    source_type="github_release",
                    title=release.name or release.tag,
                    url=release.url,
                    version=release.tag,
                    raw_text=release.body,
                )
            )
        for vuln in item.vulnerabilities:
            ctx.session.add(
                Vulnerability(
                    dependency_id=dep_id,
                    osv_id=vuln.osv_id,
                    summary=vuln.summary,
                    severity=vuln.severity,
                    affected_range=vuln.affected_range,
                    fixed_version=vuln.fixed_version,
                    references=vuln.references,
                )
            )
    ctx.session.flush()


def _step_scan_usage(ctx: PipelineContext) -> None:
    assert ctx.snapshot is not None
    known = set(ctx.dependency_ids)
    ctx.usages = scan_usages(ctx.snapshot.files, known) + detect_special_usages(
        ctx.snapshot.files, known
    )
    for usage in ctx.usages:
        dep_id = ctx.dependency_ids.get(usage.package_name)
        if dep_id is None:
            continue
        ctx.session.add(
            DependencyUsage(
                dependency_id=dep_id,
                file_path=usage.file_path,
                line_start=usage.line_start,
                line_end=usage.line_end,
                snippet=usage.snippet,
                usage_type=usage.usage_type,
            )
        )
    ctx.session.flush()


def _step_ingest_evidence(ctx: PipelineContext) -> None:
    ingest_evidence(
        ctx.session,
        ctx.scan.id,
        ctx.enriched,
        ctx.usages,
        ctx.dependency_ids,
        ctx.embedding_provider,
    )


def _step_score_risk(ctx: PipelineContext) -> None:
    assessments = assess_all(ctx.enriched, ctx.usages)
    for assessment in assessments:
        ctx.session.add(
            RiskFinding(
                scan_id=ctx.scan.id,
                dependency_id=ctx.dependency_ids.get(assessment.package_name),
                risk_level=assessment.risk_level,
                risk_score=assessment.risk_score,
                finding_type=assessment.finding_type,
                title=assessment.title,
                summary=assessment.summary,
                recommended_action=assessment.recommended_action,
                confidence=assessment.confidence,
                scoring_details=assessment.scoring_details,
            )
        )
    ctx.session.flush()


def _step_generate_report(ctx: PipelineContext) -> None:
    generate_report(ctx.session, ctx.scan, ctx.llm_provider)


def _step_run_eval_checks(ctx: PipelineContext) -> None:
    # Full eval harness lands in the evals service; import lazily so the
    # pipeline module has no hard dependency during partial builds.
    try:
        from app.services.evals.runner import run_scan_evals
    except ImportError:  # pragma: no cover
        logger.warning("eval_runner_unavailable")
        return
    run_scan_evals(ctx.session, ctx.scan.id)


_STEP_FUNCTIONS = {
    "fetch_repo": _step_fetch_repo,
    "parse_dependencies": _step_parse_dependencies,
    "enrich_dependencies": _step_enrich_dependencies,
    "scan_usage": _step_scan_usage,
    "ingest_evidence": _step_ingest_evidence,
    "score_risk": _step_score_risk,
    "generate_report": _step_generate_report,
    "run_eval_checks": _step_run_eval_checks,
}


def run_pipeline(
    session: Session,
    scan_id: uuid.UUID,
    *,
    github: GitHubClient,
    npm: NpmClient,
    osv: OsvClient,
    embedding_provider: EmbeddingProvider,
    llm_provider: LLMProvider,
) -> ScanJob:
    """Run all scan steps for a claimed job. Raises on failure."""
    scan = session.get(ScanJob, scan_id)
    if scan is None:
        raise NotFoundError("Scan not found", details={"scan_id": str(scan_id)})
    repo = session.get(Repo, scan.repo_id)
    if repo is None:
        raise NotFoundError("Repo not found", details={"repo_id": str(scan.repo_id)})

    _clear_previous_results(session, scan.id)

    ctx = PipelineContext(
        session=session,
        scan=scan,
        repo=repo,
        github=github,
        npm=npm,
        osv=osv,
        embedding_provider=embedding_provider,
        llm_provider=llm_provider,
    )

    scan.total_steps = len(PIPELINE_STEPS)
    for index, step_name in enumerate(PIPELINE_STEPS):
        scan.current_step = step_name
        scan.completed_steps = index
        session.commit()
        logger.info("pipeline_step_started", scan_id=str(scan.id), step=step_name)
        _STEP_FUNCTIONS[step_name](ctx)

    scan.completed_steps = len(PIPELINE_STEPS)
    scan.current_step = None
    session.commit()
    return scan

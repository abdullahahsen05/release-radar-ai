import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.models import Repo, Report, RiskFinding, ScanJob
from app.models.evidence import EvidenceChunk
from app.models.scan_job import ScanStatus
from app.services.github.parser import parse_github_url


def create_scan(session: Session, repo_url: str, branch: str | None) -> ScanJob:
    """Validate the repo URL, upsert the repo record, and enqueue a scan job."""
    ref = parse_github_url(repo_url)

    repo = session.execute(
        select(Repo).where(
            Repo.provider == "github", Repo.owner == ref.owner, Repo.name == ref.name
        )
    ).scalar_one_or_none()
    if repo is None:
        repo = Repo(provider="github", owner=ref.owner, name=ref.name, url=ref.url)
        session.add(repo)
        session.flush()

    job = ScanJob(repo_id=repo.id, status=ScanStatus.QUEUED, trigger_type="manual", branch=branch)
    session.add(job)
    session.commit()
    return job


def get_scan(session: Session, scan_id: uuid.UUID) -> ScanJob:
    job = session.get(ScanJob, scan_id)
    if job is None:
        raise NotFoundError("Scan not found", details={"scan_id": str(scan_id)})
    return job


def get_findings(session: Session, scan_id: uuid.UUID) -> list[RiskFinding]:
    get_scan(session, scan_id)
    return list(
        session.execute(
            select(RiskFinding)
            .where(RiskFinding.scan_id == scan_id)
            .order_by(RiskFinding.risk_score.desc())
        ).scalars()
    )


def get_evidence(session: Session, scan_id: uuid.UUID) -> list[EvidenceChunk]:
    get_scan(session, scan_id)
    return list(
        session.execute(
            select(EvidenceChunk)
            .where(EvidenceChunk.scan_id == scan_id)
            .order_by(EvidenceChunk.created_at)
        ).scalars()
    )


def get_report(session: Session, scan_id: uuid.UUID) -> Report:
    job = get_scan(session, scan_id)
    report = (
        session.execute(
            select(Report).where(Report.scan_id == scan_id).order_by(Report.created_at.desc())
        )
        .scalars()
        .first()
    )
    if report is None:
        raise NotFoundError(
            "Report not available yet",
            details={"scan_id": str(scan_id), "scan_status": job.status},
        )
    return report

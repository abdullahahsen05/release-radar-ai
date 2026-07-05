"""Scan worker: claims queued jobs from Postgres and runs the scan pipeline.

Run locally with:

    python -m app.workers.scan_worker            # poll forever
    python -m app.workers.scan_worker --once     # process at most one job
"""

import argparse
import time
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.logging import configure_logging, get_logger
from app.db.base import utcnow
from app.db.session import get_session_factory
from app.models import ScanJob
from app.models.scan_job import ScanStatus
from app.services.github.client import GitHubClient
from app.services.npm.client import NpmClient
from app.services.osv.client import OsvClient
from app.services.providers.factory import get_embedding_provider, get_llm_provider
from app.workers.pipeline import run_pipeline

logger = get_logger(__name__)

POLL_INTERVAL_SECONDS = 3.0


def claim_next_job(session: Session) -> uuid.UUID | None:
    """Atomically claim the oldest queued job (FOR UPDATE SKIP LOCKED)."""
    job = session.execute(
        select(ScanJob)
        .where(ScanJob.status == ScanStatus.QUEUED)
        .order_by(ScanJob.created_at)
        .limit(1)
        .with_for_update(skip_locked=True)
    ).scalar_one_or_none()
    if job is None:
        session.rollback()
        return None
    job.status = ScanStatus.RUNNING
    job.started_at = utcnow()
    job.error_message = None
    session.commit()
    return job.id


def process_job(session: Session, job_id: uuid.UUID) -> bool:
    """Run the pipeline for a claimed job. Returns True on success."""
    embedding_provider = get_embedding_provider()
    llm_provider = get_llm_provider()

    try:
        with GitHubClient() as github, NpmClient() as npm, OsvClient() as osv:
            run_pipeline(
                session,
                job_id,
                github=github,
                npm=npm,
                osv=osv,
                embedding_provider=embedding_provider,
                llm_provider=llm_provider,
            )
    except Exception as exc:
        session.rollback()
        job = session.get(ScanJob, job_id)
        if job is not None:
            job.status = ScanStatus.FAILED
            job.finished_at = utcnow()
            job.error_message = f"{type(exc).__name__}: {exc}"[:2000]
            session.commit()
        logger.error("scan_failed", scan_id=str(job_id), exc_info=exc)
        return False

    job = session.get(ScanJob, job_id)
    if job is not None:
        job.status = ScanStatus.SUCCEEDED
        job.finished_at = utcnow()
        session.commit()
    logger.info("scan_succeeded", scan_id=str(job_id))
    return True


def run_worker(*, once: bool = False) -> None:
    configure_logging()
    logger.info("scan_worker_started", once=once)
    session_factory = get_session_factory()

    while True:
        session = session_factory()
        try:
            job_id = claim_next_job(session)
            if job_id is not None:
                logger.info("job_claimed", scan_id=str(job_id))
                process_job(session, job_id)
                if once:
                    return
            elif once:
                logger.info("no_queued_jobs")
                return
            else:
                time.sleep(POLL_INTERVAL_SECONDS)
        finally:
            session.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Release Radar scan worker")
    parser.add_argument("--once", action="store_true", help="process at most one job, then exit")
    args = parser.parse_args()
    run_worker(once=args.once)


if __name__ == "__main__":
    main()

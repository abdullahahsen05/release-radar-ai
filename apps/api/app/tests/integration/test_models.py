from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Dependency, Repo, ScanJob
from app.models.scan_job import ScanStatus
from app.tests.integration.conftest import requires_database


@requires_database
def test_repo_and_scan_job_roundtrip(db_session: Session) -> None:
    repo = Repo(
        provider="github",
        owner="example",
        name="demo-repo",
        url="https://github.com/example/demo-repo",
        default_branch="main",
    )
    db_session.add(repo)
    db_session.flush()

    job = ScanJob(repo_id=repo.id, status=ScanStatus.QUEUED, branch="main")
    db_session.add(job)
    db_session.flush()

    fetched = db_session.execute(select(ScanJob).where(ScanJob.id == job.id)).scalar_one()
    assert fetched.repo_id == repo.id
    assert fetched.status == "queued"
    assert fetched.completed_steps == 0
    assert fetched.total_steps == 8
    assert fetched.created_at is not None


@requires_database
def test_dependency_insert(db_session: Session) -> None:
    repo = Repo(owner="example", name="deps", url="https://github.com/example/deps")
    db_session.add(repo)
    db_session.flush()
    job = ScanJob(repo_id=repo.id)
    db_session.add(job)
    db_session.flush()

    dep = Dependency(
        scan_id=job.id,
        package_name="next",
        current_version="13.4.0",
        latest_version="15.3.1",
        dependency_type="dependencies",
        category="framework",
        source_file="package.json",
    )
    db_session.add(dep)
    db_session.flush()

    fetched = db_session.execute(
        select(Dependency).where(Dependency.scan_id == job.id)
    ).scalar_one()
    assert fetched.package_name == "next"
    assert fetched.ecosystem == "npm"

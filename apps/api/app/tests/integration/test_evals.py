from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Dependency, EvalRun, Repo, RiskFinding, ScanJob, Vulnerability
from app.models.evidence import EvidenceChunk
from app.services.evals.runner import run_scan_evals
from app.services.providers.mock import MockLLMProvider
from app.services.reports.generator import generate_report
from app.tests.integration.conftest import requires_database


def _seed_complete_scan(db_session: Session, *, with_evidence: bool = True) -> ScanJob:
    repo = Repo(owner="example", name="evals-repo", url="https://github.com/example/evals-repo")
    db_session.add(repo)
    db_session.flush()
    scan = ScanJob(repo_id=repo.id, branch="main", status="running")
    db_session.add(scan)
    db_session.flush()

    dep = Dependency(
        scan_id=scan.id,
        package_name="lodash",
        current_version="4.17.20",
        latest_version="4.17.21",
    )
    db_session.add(dep)
    db_session.flush()

    db_session.add(
        Vulnerability(
            dependency_id=dep.id,
            osv_id="GHSA-lodash",
            summary="Command injection in lodash",
            severity="high",
            fixed_version="4.17.21",
        )
    )
    if with_evidence:
        db_session.add(
            EvidenceChunk(
                scan_id=scan.id,
                dependency_id=dep.id,
                source_type="osv_advisory",
                source_url="https://github.com/advisories/GHSA-lodash",
                chunk_text="Command injection vulnerability fixed in 4.17.21.",
                chunk_hash="b" * 64,
            )
        )
    db_session.add(
        RiskFinding(
            scan_id=scan.id,
            dependency_id=dep.id,
            risk_level="medium",
            risk_score=40.0,
            finding_type="vulnerability",
            title="lodash: known high vulnerability in installed version",
            summary="lodash 4.17.20 has a known advisory.",
            recommended_action="Upgrade lodash to at least 4.17.21.",
            confidence=0.9,
        )
    )
    db_session.flush()
    generate_report(db_session, scan, MockLLMProvider())
    return scan


@requires_database
def test_run_scan_evals_all_pass(db_session: Session) -> None:
    scan = _seed_complete_scan(db_session)
    summary = run_scan_evals(db_session, scan.id)

    assert summary["all_passed"] is True
    assert summary["overall_score"] == 1.0
    eval_types = {r["eval_type"] for r in summary["results"]}
    assert eval_types == {
        "evidence_coverage",
        "unsupported_claims",
        "report_completeness",
        "risk_consistency",
        "vulnerability_recall",
    }

    stored = list(db_session.execute(select(EvalRun).where(EvalRun.scan_id == scan.id)).scalars())
    assert len(stored) == 5


@requires_database
def test_evidence_coverage_fails_without_evidence(db_session: Session) -> None:
    scan = _seed_complete_scan(db_session, with_evidence=False)
    # bump the finding to high so it requires evidence
    finding = db_session.execute(
        select(RiskFinding).where(RiskFinding.scan_id == scan.id)
    ).scalar_one()
    finding.risk_level = "high"
    finding.risk_score = 70.0
    db_session.flush()

    summary = run_scan_evals(db_session, scan.id)
    coverage = next(r for r in summary["results"] if r["eval_type"] == "evidence_coverage")
    assert coverage["passed"] is False
    assert summary["all_passed"] is False


@requires_database
def test_risk_consistency_detects_mismatch(db_session: Session) -> None:
    scan = _seed_complete_scan(db_session)
    finding = db_session.execute(
        select(RiskFinding).where(RiskFinding.scan_id == scan.id)
    ).scalar_one()
    finding.risk_level = "critical"  # score is 40 => should be medium
    db_session.flush()
    # regenerate report so unsupported_claims still passes
    summary = run_scan_evals(db_session, scan.id)
    consistency = next(r for r in summary["results"] if r["eval_type"] == "risk_consistency")
    assert consistency["passed"] is False
    assert consistency["details"]["mismatched"]


@requires_database
def test_evals_endpoint(api_client: TestClient, db_session: Session) -> None:
    scan = _seed_complete_scan(db_session)
    response = api_client.post("/api/v1/evals/run", json={"scan_id": str(scan.id)})
    assert response.status_code == 200
    body = response.json()
    assert body["scan_id"] == str(scan.id)
    assert len(body["results"]) == 5


@requires_database
def test_evals_endpoint_missing_scan(api_client: TestClient) -> None:
    import uuid

    response = api_client.post("/api/v1/evals/run", json={"scan_id": str(uuid.uuid4())})
    assert response.status_code == 404

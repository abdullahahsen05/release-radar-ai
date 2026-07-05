import json

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Dependency, DependencyUsage, Repo, RiskFinding, ScanJob
from app.models.evidence import EvidenceChunk
from app.services.providers.mock import MockLLMProvider
from app.services.reports.generator import generate_report
from app.tests.integration.conftest import requires_database


def _seed_scan(db_session: Session) -> ScanJob:
    repo = Repo(owner="example", name="report-repo", url="https://github.com/example/report-repo")
    db_session.add(repo)
    db_session.flush()
    scan = ScanJob(repo_id=repo.id, branch="main", status="running")
    db_session.add(scan)
    db_session.flush()

    dep = Dependency(
        scan_id=scan.id,
        package_name="next",
        current_version="13.4.0",
        latest_version="15.3.1",
        category="framework",
    )
    db_session.add(dep)
    db_session.flush()

    db_session.add(
        DependencyUsage(
            dependency_id=dep.id,
            file_path="middleware.ts",
            line_start=1,
            line_end=1,
            snippet="export function middleware() {}",
            usage_type="next_middleware",
        )
    )
    db_session.add(
        EvidenceChunk(
            scan_id=scan.id,
            dependency_id=dep.id,
            source_type="release_note",
            source_url="https://github.com/vercel/next.js/releases/tag/v15.0.0",
            chunk_text="Breaking changes: middleware API signatures changed.",
            chunk_hash="a" * 64,
        )
    )
    db_session.add(
        RiskFinding(
            scan_id=scan.id,
            dependency_id=dep.id,
            risk_level="high",
            risk_score=75.0,
            finding_type="outdated_dependency",
            title="next: major upgrade available (13.4.0 -> 15.3.1)",
            summary="next is two major versions behind.",
            recommended_action="Plan a staged major upgrade.",
            confidence=0.9,
            scoring_details={
                "signals": [{"signal": "major_update_available", "points": 20, "detail": "13->15"}]
            },
        )
    )
    db_session.flush()
    return scan


@requires_database
def test_generate_report_with_mock_llm(db_session: Session) -> None:
    scan = _seed_scan(db_session)
    llm = MockLLMProvider(
        response=json.dumps(
            {
                "executive_summary": "One high-risk framework upgrade requires attention.",
                "package_notes": {
                    "next": "middleware.ts uses the changed middleware API; test before upgrading."
                },
            }
        )
    )

    report = generate_report(db_session, scan, llm)

    assert report.executive_summary == "One high-risk framework upgrade requires attention."
    markdown = report.markdown_report or ""
    assert "next: major upgrade available" in markdown
    assert "middleware.ts" in markdown
    assert "Breaking changes: middleware API signatures changed." in markdown
    assert "Recommended action" in markdown

    json_report = report.json_report or {}
    assert json_report["totals"]["findings"] == 1
    finding = json_report["findings"][0]
    assert finding["package"] == "next"
    assert finding["affected_files"] == ["middleware.ts"]
    assert finding["evidence"][0]["source_url"].startswith("https://github.com")
    assert finding["ai_note"].startswith("middleware.ts uses")


@requires_database
def test_generate_report_survives_malformed_llm_output(db_session: Session) -> None:
    scan = _seed_scan(db_session)
    report = generate_report(db_session, scan, MockLLMProvider(response="not json at all"))
    assert "not json at all" in (report.executive_summary or "")
    assert report.markdown_report


@requires_database
def test_report_endpoints_return_markdown(api_client: TestClient, db_session: Session) -> None:
    scan = _seed_scan(db_session)
    generate_report(db_session, scan, MockLLMProvider())

    response = api_client.get(f"/api/v1/scans/{scan.id}/report")
    assert response.status_code == 200
    assert response.json()["scan_id"] == str(scan.id)

    markdown_response = api_client.get(f"/api/v1/scans/{scan.id}/report.md")
    assert markdown_response.status_code == 200
    assert markdown_response.text.startswith("# Release risk report")

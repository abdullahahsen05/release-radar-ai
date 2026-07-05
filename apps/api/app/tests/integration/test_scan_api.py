import uuid

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Repo, ScanJob
from app.tests.integration.conftest import requires_database


@requires_database
def test_create_scan_creates_repo_and_job(api_client: TestClient, db_session: Session) -> None:
    response = api_client.post(
        "/api/v1/scans",
        json={"repo_url": "https://github.com/example/scan-me", "branch": "main"},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "queued"

    repo = db_session.execute(
        select(Repo).where(Repo.owner == "example", Repo.name == "scan-me")
    ).scalar_one()
    assert str(repo.id) == body["repo_id"]

    job = db_session.get(ScanJob, uuid.UUID(body["scan_id"]))
    assert job is not None
    assert job.status == "queued"
    assert job.branch == "main"


@requires_database
def test_create_scan_reuses_existing_repo(api_client: TestClient, db_session: Session) -> None:
    first = api_client.post("/api/v1/scans", json={"repo_url": "https://github.com/example/dup"})
    second = api_client.post("/api/v1/scans", json={"repo_url": "https://github.com/example/dup"})
    assert first.json()["repo_id"] == second.json()["repo_id"]
    assert first.json()["scan_id"] != second.json()["scan_id"]


@requires_database
def test_create_scan_rejects_invalid_url(api_client: TestClient) -> None:
    response = api_client.post("/api/v1/scans", json={"repo_url": "https://gitlab.com/a/b"})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_repo_url"


@requires_database
def test_get_scan_status(api_client: TestClient) -> None:
    created = api_client.post(
        "/api/v1/scans", json={"repo_url": "https://github.com/example/status"}
    )
    scan_id = created.json()["scan_id"]

    response = api_client.get(f"/api/v1/scans/{scan_id}")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "queued"
    assert body["progress"]["completed_steps"] == 0
    assert body["progress"]["total_steps"] == 8


@requires_database
def test_get_missing_scan_returns_404(api_client: TestClient) -> None:
    response = api_client.get(f"/api/v1/scans/{uuid.uuid4()}")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


@requires_database
def test_report_not_ready_returns_404_with_status(api_client: TestClient) -> None:
    created = api_client.post(
        "/api/v1/scans", json={"repo_url": "https://github.com/example/no-report"}
    )
    scan_id = created.json()["scan_id"]

    response = api_client.get(f"/api/v1/scans/{scan_id}/report")
    assert response.status_code == 404
    assert response.json()["error"]["details"]["scan_status"] == "queued"


@requires_database
def test_findings_and_evidence_empty_for_new_scan(api_client: TestClient) -> None:
    created = api_client.post(
        "/api/v1/scans", json={"repo_url": "https://github.com/example/empty"}
    )
    scan_id = created.json()["scan_id"]

    assert api_client.get(f"/api/v1/scans/{scan_id}/findings").json() == []
    assert api_client.get(f"/api/v1/scans/{scan_id}/evidence").json() == []

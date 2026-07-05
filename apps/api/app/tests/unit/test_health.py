from fastapi.testclient import TestClient

from app.core.config import APP_VERSION


def test_health(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ready(client: TestClient) -> None:
    response = client.get("/ready")
    assert response.status_code in (200, 503)
    assert response.json()["status"] in ("ready", "unavailable")


def test_version(client: TestClient) -> None:
    response = client.get("/version")
    assert response.status_code == 200
    body = response.json()
    assert body["version"] == APP_VERSION
    assert body["environment"] == "test"


def test_request_id_header(client: TestClient) -> None:
    response = client.get("/health")
    assert response.headers.get("X-Request-ID")

    echoed = client.get("/health", headers={"X-Request-ID": "test-id-123"})
    assert echoed.headers["X-Request-ID"] == "test-id-123"

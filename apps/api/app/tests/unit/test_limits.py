from fastapi.testclient import TestClient

from app.core.limits import MAX_REQUEST_BODY_BYTES


def test_oversized_request_rejected(client: TestClient) -> None:
    response = client.post(
        "/api/v1/scans",
        content=b"x",
        headers={
            "Content-Length": str(MAX_REQUEST_BODY_BYTES + 1),
            "Content-Type": "application/json",
        },
    )
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "request_too_large"


def test_normal_request_passes_size_limit(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200

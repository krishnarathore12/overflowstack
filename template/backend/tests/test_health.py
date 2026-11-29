from fastapi.testclient import TestClient


def test_health_reports_ok(offline_client: TestClient) -> None:
    response = offline_client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_unsupported_method_lists_every_allowed_method(offline_client: TestClient) -> None:
    response = offline_client.delete("/api/notes")

    assert response.status_code == 405
    assert response.headers["allow"] == "GET, POST"
    assert response.json() == {"detail": "Method Not Allowed"}

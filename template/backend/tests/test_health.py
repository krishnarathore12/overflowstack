from fastapi.testclient import TestClient

from app.main import create_app


def test_health_reports_ok(offline_client: TestClient) -> None:
    response = offline_client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_unsupported_method_lists_every_allowed_method() -> None:
    application = create_app()

    @application.get("/api/things")
    def read_things() -> None:
        return None

    @application.post("/api/things")
    def create_thing() -> None:
        return None

    response = TestClient(application).delete("/api/things")

    assert response.status_code == 405
    assert response.headers["allow"] == "GET, POST"
    assert response.json() == {"detail": "Method Not Allowed"}

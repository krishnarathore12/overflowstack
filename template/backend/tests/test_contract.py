from fastapi.testclient import TestClient


def test_openapi_describes_the_notes_contract(offline_client: TestClient) -> None:
    document = offline_client.get("/api/openapi.json").json()

    assert set(document["paths"]) >= {"/api/health", "/api/notes"}
    assert set(document["paths"]["/api/notes"]) == {"get", "post"}
    assert set(document["components"]["schemas"]) >= {"NoteCreate", "NotePage", "NoteRead"}
    assert set(document["components"]["schemas"]["NoteRead"]["required"]) == {
        "id",
        "title",
        "created_at",
    }
    assert document["components"]["schemas"]["NoteCreate"]["required"] == ["title"]

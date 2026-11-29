from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

pytestmark = pytest.mark.db


def test_list_is_empty_before_any_note_exists(client: TestClient) -> None:
    response = client.get("/api/notes")

    assert response.status_code == 200
    assert response.json() == []


def test_create_returns_201_and_the_stored_note(client: TestClient) -> None:
    before = datetime.now(UTC) - timedelta(minutes=1)

    response = client.post("/api/notes", json={"title": "Buy milk"})

    assert response.status_code == 201
    body = response.json()
    assert set(body) == {"id", "title", "created_at"}
    assert body["title"] == "Buy milk"
    assert isinstance(body["id"], int)
    created_at = datetime.fromisoformat(body["created_at"])
    assert created_at.tzinfo is not None
    assert before <= created_at <= datetime.now(UTC) + timedelta(minutes=1)
    assert client.get("/api/notes").json() == [body]


def test_list_returns_newest_first(client: TestClient) -> None:
    for title in ["first", "second", "third"]:
        assert client.post("/api/notes", json={"title": title}).status_code == 201

    titles = [note["title"] for note in client.get("/api/notes").json()]

    assert titles == ["third", "second", "first"]


def test_title_of_exactly_200_characters_is_accepted(client: TestClient) -> None:
    response = client.post("/api/notes", json={"title": "a" * 200})

    assert response.status_code == 201
    assert response.json()["title"] == "a" * 200


@pytest.mark.parametrize(
    "payload",
    [
        {"title": ""},
        {"title": "   "},
        {"title": "a" * 201},
        {"title": 123},
        {},
        {"title": "ok", "colour": "red"},
    ],
    ids=["empty", "blank", "201-characters", "number", "missing", "unknown-field"],
)
def test_invalid_payload_returns_422_and_stores_nothing(
    client: TestClient, payload: dict[str, object]
) -> None:
    response = client.post("/api/notes", json=payload)

    assert response.status_code == 422
    assert client.get("/api/notes").json() == []

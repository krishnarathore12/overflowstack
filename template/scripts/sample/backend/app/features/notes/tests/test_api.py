from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

pytestmark = pytest.mark.db


def add_notes(client: TestClient, *titles: str) -> None:
    for title in titles:
        assert client.post("/api/notes", json={"title": title}).status_code == 201


def listed_titles(client: TestClient, **params: str) -> list[str]:
    return [note["title"] for note in client.get("/api/notes", params=params).json()["items"]]


def id_of(client: TestClient, title: str) -> int:
    [note] = [note for note in client.get("/api/notes").json()["items"] if note["title"] == title]
    return int(note["id"])


def test_list_is_empty_before_any_note_exists(client: TestClient) -> None:
    response = client.get("/api/notes")

    assert response.status_code == 200
    assert response.json() == {"items": [], "pages": 0}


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
    assert client.get("/api/notes").json() == {"items": [body], "pages": 1}


def test_list_returns_newest_first(client: TestClient) -> None:
    add_notes(client, "first", "second", "third")

    assert listed_titles(client) == ["third", "second", "first"]


def test_a_page_holds_20_notes_and_the_next_page_holds_the_rest(client: TestClient) -> None:
    add_notes(client, *[f"note {number}" for number in range(1, 22)])

    first, second = (client.get("/api/notes", params={"page": page}).json() for page in (1, 2))

    assert [note["title"] for note in first["items"]] == [f"note {n}" for n in range(21, 1, -1)]
    assert [note["title"] for note in second["items"]] == ["note 1"]
    assert first["pages"] == second["pages"] == 2


def test_exactly_20_notes_fill_one_page(client: TestClient) -> None:
    add_notes(client, *["note"] * 20)

    assert client.get("/api/notes").json()["pages"] == 1


def test_a_page_past_the_end_is_empty(client: TestClient) -> None:
    add_notes(client, "only")

    assert client.get("/api/notes", params={"page": 9}).json() == {"items": [], "pages": 1}


def test_filter_matches_part_of_the_title_in_any_case(client: TestClient) -> None:
    add_notes(client, "Buy milk", "Call Sam", "MILKSHAKE")

    assert listed_titles(client, q="milk") == ["MILKSHAKE", "Buy milk"]


def test_filter_treats_wildcards_as_plain_text(client: TestClient) -> None:
    add_notes(client, "100% done", "100 done", "snake_case", "snakeXcase")

    assert listed_titles(client, q="0%") == ["100% done"]
    assert listed_titles(client, q="e_c") == ["snake_case"]


@pytest.mark.parametrize(
    "params",
    [{"page": "0"}, {"page": "10001"}, {"page": "two"}, {"q": "a" * 201}, {"q": "nul\x00"}],
    ids=["page-zero", "page-too-high", "page-not-a-number", "filter-too-long", "filter-with-nul"],
)
def test_invalid_page_or_filter_returns_422(client: TestClient, params: dict[str, str]) -> None:
    assert client.get("/api/notes", params=params).status_code == 422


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
    assert client.get("/api/notes").json()["items"] == []


def test_a_removed_note_leaves_the_list(client: TestClient) -> None:
    add_notes(client, "Buy milk", "Call Sam")

    response = client.delete(f"/api/notes/{id_of(client, 'Buy milk')}")

    assert response.status_code == 204
    assert response.content == b""
    assert listed_titles(client) == ["Call Sam"]


def test_a_restored_note_comes_back_in_its_place(client: TestClient) -> None:
    add_notes(client, "first", "second", "third")
    second = id_of(client, "second")
    assert client.delete(f"/api/notes/{second}").status_code == 204

    response = client.post(f"/api/notes/{second}/restore")

    assert response.status_code == 200
    assert response.json()["title"] == "second"
    assert set(response.json()) == {"id", "title", "created_at"}
    assert listed_titles(client) == ["third", "second", "first"]


def test_removing_or_restoring_twice_changes_nothing_more(client: TestClient) -> None:
    add_notes(client, "Buy milk")
    note = id_of(client, "Buy milk")

    assert client.post(f"/api/notes/{note}/restore").status_code == 200
    assert client.delete(f"/api/notes/{note}").status_code == 204
    assert client.delete(f"/api/notes/{note}").status_code == 204
    assert listed_titles(client) == []
    assert client.post(f"/api/notes/{note}/restore").status_code == 200
    assert listed_titles(client) == ["Buy milk"]


def test_removed_notes_are_not_counted_in_the_pages(client: TestClient) -> None:
    add_notes(client, *[f"note {number}" for number in range(1, 22)])

    assert client.delete(f"/api/notes/{id_of(client, 'note 21')}").status_code == 204

    assert client.get("/api/notes").json()["pages"] == 1
    assert len(listed_titles(client)) == 20


def test_the_filter_leaves_out_removed_notes(client: TestClient) -> None:
    add_notes(client, "Buy milk", "MILKSHAKE")

    assert client.delete(f"/api/notes/{id_of(client, 'MILKSHAKE')}").status_code == 204

    assert listed_titles(client, q="milk") == ["Buy milk"]


@pytest.mark.parametrize(
    ("method", "ending"), [("DELETE", ""), ("POST", "/restore")], ids=["remove", "restore"]
)
def test_a_note_that_does_not_exist_answers_404(
    client: TestClient, method: str, ending: str
) -> None:
    add_notes(client, "Buy milk")
    missing = id_of(client, "Buy milk") + 1

    response = client.request(method, f"/api/notes/{missing}{ending}")

    assert response.status_code == 404
    assert response.json() == {"detail": "There is no note with this id."}
    assert listed_titles(client) == ["Buy milk"]


@pytest.mark.parametrize("note_id", ["0", "-1", "2147483648", "one"])
@pytest.mark.parametrize(("method", "ending"), [("DELETE", ""), ("POST", "/restore")])
def test_an_id_that_cannot_exist_returns_422(
    client: TestClient, note_id: str, method: str, ending: str
) -> None:
    assert client.request(method, f"/api/notes/{note_id}{ending}").status_code == 422

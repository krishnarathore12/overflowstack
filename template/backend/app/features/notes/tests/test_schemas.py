import pytest
from pydantic import ValidationError

from app.features.notes.schemas import NoteCreate


@pytest.mark.parametrize(
    "title",
    ["Buy milk", "x", "a" * 200, "\U0001f600" * 200, "  padded  ", "\ufeff", "\u180e"],
)
def test_valid_titles_are_accepted(title: str) -> None:
    assert NoteCreate.model_validate({"title": title}).title == title


@pytest.mark.parametrize(
    "payload",
    [
        {"title": ""},
        {"title": "   "},
        {"title": "\t\n"},
        {"title": "\u0085"},
        {"title": "\u00a0\u3000"},
        {"title": "a" * 201},
        {"title": "nul\x00inside"},
        {"title": 123},
        {"title": None},
        {},
        {"title": "ok", "colour": "red"},
    ],
    ids=[
        "empty",
        "spaces-only",
        "whitespace-only",
        "next-line-character",
        "wide-spaces",
        "201-characters",
        "nul-character",
        "number",
        "null",
        "missing",
        "unknown-field",
    ],
)
def test_invalid_payloads_are_rejected(payload: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        NoteCreate.model_validate(payload)

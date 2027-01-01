import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.features.notes.models import Note

pytestmark = pytest.mark.db


@pytest.mark.parametrize("title", ["", "   ", "a" * 201], ids=["empty", "blank", "201-characters"])
def test_database_rejects_titles_the_api_would_reject(session: Session, title: str) -> None:
    session.add(Note(title=title))

    with pytest.raises(IntegrityError):
        session.commit()


def test_database_rejects_a_missing_title(session: Session) -> None:
    with pytest.raises(IntegrityError):
        session.execute(text("INSERT INTO notes (title) VALUES (NULL)"))


def test_database_fills_created_at(session: Session) -> None:
    note = Note(title="Buy milk")
    session.add(note)
    session.commit()
    session.refresh(note)

    assert note.created_at.tzinfo is not None
    assert note.removed_at is None

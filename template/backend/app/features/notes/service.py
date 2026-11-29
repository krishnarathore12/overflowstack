from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.features.notes.models import Note
from app.features.notes.schemas import NoteCreate


def list_notes(session: Session) -> Sequence[Note]:
    statement = select(Note).order_by(Note.created_at.desc(), Note.id.desc())
    return session.scalars(statement).all()


def create_note(session: Session, data: NoteCreate) -> Note:
    note = Note(title=data.title)
    session.add(note)
    session.commit()
    session.refresh(note)
    return note

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.pages import Page, paginate
from app.features.notes.models import Note
from app.features.notes.schemas import NoteCreate


def list_notes(session: Session, page: int, title_contains: str) -> Page[Note]:
    statement = select(Note).order_by(Note.created_at.desc(), Note.id.desc())
    if title_contains:
        statement = statement.where(Note.title.icontains(title_contains, autoescape=True))
    return paginate(session, statement, page)


def create_note(session: Session, data: NoteCreate) -> Note:
    note = Note(title=data.title)
    session.add(note)
    session.commit()
    session.refresh(note)
    return note

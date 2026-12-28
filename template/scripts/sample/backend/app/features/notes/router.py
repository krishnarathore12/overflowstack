from fastapi import APIRouter, status

from app.core.db import SessionDep
from app.core.errors import MALFORMED_BODY
from app.core.pages import PageNumber
from app.features.notes import service
from app.features.notes.schemas import NoteCreate, NotePage, NoteRead, TitleFilter

router = APIRouter(prefix="/notes", tags=["notes"])


@router.get("")
def list_notes(session: SessionDep, page: PageNumber = 1, q: TitleFilter = "") -> NotePage:
    """List notes, newest first, optionally only those whose title contains `q`."""
    return NotePage.model_validate(service.list_notes(session, page, q))


@router.post("", status_code=status.HTTP_201_CREATED, responses=MALFORMED_BODY)
def create_note(data: NoteCreate, session: SessionDep) -> NoteRead:
    """Create a note."""
    return NoteRead.model_validate(service.create_note(session, data))

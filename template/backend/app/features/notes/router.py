from fastapi import APIRouter, status

from app.core.db import SessionDep
from app.core.errors import MALFORMED_BODY
from app.features.notes import service
from app.features.notes.schemas import NoteCreate, NoteRead

router = APIRouter(prefix="/notes", tags=["notes"])


@router.get("")
def list_notes(session: SessionDep) -> list[NoteRead]:
    """List every note, newest first."""
    return [NoteRead.model_validate(note) for note in service.list_notes(session)]


@router.post("", status_code=status.HTTP_201_CREATED, responses=MALFORMED_BODY)
def create_note(data: NoteCreate, session: SessionDep) -> NoteRead:
    """Create a note."""
    return NoteRead.model_validate(service.create_note(session, data))

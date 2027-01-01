from fastapi import APIRouter, HTTPException, status

from app.core.db import SessionDep
from app.core.errors import MALFORMED_BODY, NOT_FOUND
from app.core.pages import PageNumber
from app.features.notes import service
from app.features.notes.schemas import NoteCreate, NoteId, NotePage, NoteRead, TitleFilter

router = APIRouter(prefix="/notes", tags=["notes"])
MISSING = "There is no note with this id."


@router.get("")
def list_notes(session: SessionDep, page: PageNumber = 1, q: TitleFilter = "") -> NotePage:
    """List notes, newest first, optionally only those whose title contains `q`."""
    return NotePage.model_validate(service.list_notes(session, page, q))


@router.post("", status_code=status.HTTP_201_CREATED, responses=MALFORMED_BODY)
def create_note(data: NoteCreate, session: SessionDep) -> NoteRead:
    """Create a note."""
    return NoteRead.model_validate(service.create_note(session, data))


@router.delete("/{note_id}", status_code=status.HTTP_204_NO_CONTENT, responses=NOT_FOUND)
def remove_note(note_id: NoteId, session: SessionDep) -> None:
    """Remove a note. It leaves the list, and stays in the database until it is restored."""
    if service.remove_note(session, note_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=MISSING)


@router.post("/{note_id}/restore", responses=NOT_FOUND)
def restore_note(note_id: NoteId, session: SessionDep) -> NoteRead:
    """Bring back a removed note, in the place it had."""
    note = service.restore_note(session, note_id)
    if note is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=MISSING)
    return NoteRead.model_validate(note)

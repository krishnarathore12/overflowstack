from typing import Annotated

from fastapi import Path, Query
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from app.features.notes.models import TITLE_MAX_LENGTH

NOT_BLANK_AND_NO_NUL = r"^[^\x00]*[^\s\x00][^\x00]*$"
NO_NUL = r"^[^\x00]*$"
LARGEST_ID = 2_147_483_647

TitleFilter = Annotated[str, Query(max_length=TITLE_MAX_LENGTH, pattern=NO_NUL)]
NoteId = Annotated[int, Path(ge=1, le=LARGEST_ID)]


class NoteCreate(BaseModel):
    """The fields a client sends to create a note."""

    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)

    title: Annotated[
        str, Field(min_length=1, max_length=TITLE_MAX_LENGTH, pattern=NOT_BLANK_AND_NO_NUL)
    ]


class NoteRead(BaseModel):
    """A stored note."""

    model_config = ConfigDict(strict=True, from_attributes=True, frozen=True)

    id: int
    title: str
    created_at: AwareDatetime


class NotePage(BaseModel):
    """One page of notes, and how many pages there are."""

    model_config = ConfigDict(strict=True, from_attributes=True, frozen=True)

    items: list[NoteRead]
    pages: int

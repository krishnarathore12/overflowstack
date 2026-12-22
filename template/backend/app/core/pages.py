from collections.abc import Sequence
from dataclasses import dataclass
from typing import Annotated

from fastapi import Query
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

PAGE_SIZE = 20
LAST_PAGE_ALLOWED = 10_000

PageNumber = Annotated[int, Query(ge=1, le=LAST_PAGE_ALLOWED)]


@dataclass(frozen=True)
class Page[Item]:
    items: Sequence[Item]
    pages: int


def paginate[Item](session: Session, statement: Select[Item], page: int) -> Page[Item]:
    matching = select(func.count()).select_from(statement.order_by(None).subquery())
    total = session.scalars(matching).one()
    items = session.scalars(statement.limit(PAGE_SIZE).offset((page - 1) * PAGE_SIZE)).all()
    return Page(items=items, pages=-(-total // PAGE_SIZE))

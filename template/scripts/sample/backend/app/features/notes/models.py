from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.base import Base

TITLE_MAX_LENGTH = 200


class Note(Base):
    __tablename__ = "notes"
    __table_args__ = (
        CheckConstraint(f"char_length(title) <= {TITLE_MAX_LENGTH}", name="title_max_length"),
        CheckConstraint(r"title ~ '\S'", name="title_not_blank"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

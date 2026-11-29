from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict


class Health(BaseModel):
    """Liveness status of the API process."""

    model_config = ConfigDict(strict=True, frozen=True)

    status: Literal["ok"]


router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> Health:
    """Report that the API process is running."""
    return Health(status="ok")

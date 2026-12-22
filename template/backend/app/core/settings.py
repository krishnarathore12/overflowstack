from functools import lru_cache
from pathlib import Path

from pydantic import ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        frozen=True, extra="ignore", env_file=ENV_FILE, env_ignore_empty=True
    )

    database_url: str
    log_file: Path | None = None


@lru_cache
def get_settings() -> Settings:
    try:
        return Settings()
    except ValidationError as problem:
        names = ", ".join(str(error["loc"][0]).upper() for error in problem.errors())
        message = f"Missing or invalid: {names}. Run `make setup`, which writes .env, or set it."
        raise RuntimeError(message) from None

import json
from pathlib import Path

import pytest
from sqlalchemy import Engine, text

from app.core.db import get_engine, get_session
from app.core.settings import Settings, get_settings
from app.openapi import render


@pytest.fixture
def clean_settings_cache() -> None:
    get_settings.cache_clear()
    get_engine.cache_clear()


@pytest.fixture
def env_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    path = tmp_path / ".env"
    monkeypatch.setitem(Settings.model_config, "env_file", path)
    return path


def test_there_is_no_default_database(env_file: Path, clean_settings_cache: None) -> None:
    assert not env_file.exists()
    with pytest.raises(RuntimeError, match=r"DATABASE_URL\. Run `make setup`"):
        get_settings()


def test_database_url_is_read_from_the_env_file(env_file: Path, clean_settings_cache: None) -> None:
    env_file.write_text("DATABASE_URL=postgresql+psycopg://from-file/app\nWEB_PORT=1\n")

    assert get_settings().database_url == "postgresql+psycopg://from-file/app"
    get_settings.cache_clear()


def test_the_environment_wins_over_the_env_file(
    monkeypatch: pytest.MonkeyPatch, env_file: Path, clean_settings_cache: None
) -> None:
    env_file.write_text("DATABASE_URL=postgresql+psycopg://from-file/app\n")
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@db.example:5432/other")

    assert get_settings().database_url == "postgresql+psycopg://u:p@db.example:5432/other"
    get_settings.cache_clear()


@pytest.mark.db
def test_sessions_connect_to_the_configured_database(
    monkeypatch: pytest.MonkeyPatch, clean_settings_cache: None, migrated_engine: Engine
) -> None:
    monkeypatch.setenv("DATABASE_URL", migrated_engine.url.render_as_string(hide_password=False))

    database_names = [
        session.execute(text("SELECT current_database()")).scalar_one() for session in get_session()
    ]
    get_engine().dispose()
    get_engine.cache_clear()
    get_settings.cache_clear()

    assert database_names == [migrated_engine.url.database]


def test_openapi_export_is_sorted_json_ending_in_a_newline() -> None:
    rendered = render()

    assert rendered.endswith("}\n")
    assert json.loads(rendered)["info"]["title"] == "API"
    assert (
        rendered
        == json.dumps(json.loads(rendered), indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    )

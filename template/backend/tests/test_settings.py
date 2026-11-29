import json

import pytest
from sqlalchemy import Engine, text

from app.core.db import get_engine, get_session
from app.core.settings import DEFAULT_DATABASE_URL, get_settings
from app.openapi import render


@pytest.fixture
def clean_settings_cache() -> None:
    get_settings.cache_clear()
    get_engine.cache_clear()


def test_database_url_defaults_to_the_local_dev_database(
    monkeypatch: pytest.MonkeyPatch, clean_settings_cache: None
) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)

    assert get_settings().database_url == DEFAULT_DATABASE_URL
    get_settings.cache_clear()


def test_database_url_is_read_from_the_environment(
    monkeypatch: pytest.MonkeyPatch, clean_settings_cache: None
) -> None:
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

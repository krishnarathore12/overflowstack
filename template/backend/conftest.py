import secrets
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import URL, Engine, create_engine, make_url, text
from sqlalchemy.orm import Session
from sqlalchemy.pool import NullPool

from app.core.base import Base
from app.core.db import get_session
from app.core.settings import get_settings
from app.main import create_app

ALEMBIC_INI = Path(__file__).resolve().parent / "alembic.ini"


@contextmanager
def throwaway_database() -> Iterator[URL]:
    server = make_url(get_settings().database_url)
    name = f"{server.database or 'app'}_test_{secrets.token_hex(4)}"
    admin = create_engine(
        server.set(database="postgres"), isolation_level="AUTOCOMMIT", poolclass=NullPool
    )
    with admin.connect() as connection:
        connection.execute(text(f'CREATE DATABASE "{name}"'))
    try:
        yield server.set(database=name)
    finally:
        with admin.connect() as connection:
            connection.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        admin.dispose()


def alembic_config_for(engine: Engine) -> Config:
    config = Config(str(ALEMBIC_INI))
    config.attributes["connection"] = engine
    config.attributes["configure_logger"] = False
    return config


@pytest.fixture(scope="session")
def migrated_engine() -> Iterator[Engine]:
    with throwaway_database() as url:
        engine = create_engine(url)
        try:
            command.upgrade(alembic_config_for(engine), "head")
            yield engine
        finally:
            engine.dispose()


@pytest.fixture
def engine(migrated_engine: Engine) -> Iterator[Engine]:
    yield migrated_engine
    with migrated_engine.begin() as connection:
        for table in reversed(Base.metadata.sorted_tables):
            connection.execute(table.delete())


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    with Session(engine) as database_session:
        yield database_session


@pytest.fixture
def client(engine: Engine) -> Iterator[TestClient]:
    application = create_app()

    def session_on_test_database() -> Iterator[Session]:
        with Session(engine) as database_session:
            yield database_session

    application.dependency_overrides[get_session] = session_on_test_database
    with TestClient(application) as test_client:
        yield test_client


@pytest.fixture
def offline_client() -> Iterator[TestClient]:
    with TestClient(create_app()) as test_client:
        yield test_client


@pytest.fixture
def alembic_engine() -> Iterator[Engine]:
    with throwaway_database() as url:
        empty_engine = create_engine(url, poolclass=NullPool)
        yield empty_engine
        empty_engine.dispose()


@pytest.fixture
def alembic_config() -> Config:
    config = Config(str(ALEMBIC_INI))
    config.attributes["configure_logger"] = False
    return config

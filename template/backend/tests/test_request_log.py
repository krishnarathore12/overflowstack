import json
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
import structlog
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.db import SessionDep
from app.core.logs import configure_logging
from app.main import create_app

ReadLog = Callable[[], list[dict[str, Any]]]


@pytest.fixture
def read_log(tmp_path: Path) -> Iterator[ReadLog]:
    path = tmp_path / "logs" / "api.jsonl"
    remove = configure_logging(path)

    def read() -> list[dict[str, Any]]:
        lines = [json.loads(line) for line in path.read_text().splitlines()]
        return [line for line in lines if line["logger"].startswith("app.")]

    yield read
    remove()


@pytest.fixture
def failing_app() -> FastAPI:
    application = create_app()

    @application.get("/api/broken/{item}")
    def broken(item: int) -> None:
        structlog.stdlib.get_logger("app.broken").info("about_to_fail", item=item)
        message = "planted"
        raise RuntimeError(message)

    return application


def test_each_request_logs_one_line_with_the_id_the_client_received(
    read_log: ReadLog, offline_client: TestClient
) -> None:
    response = offline_client.get("/api/health")

    [line] = read_log()
    assert line["request_id"] == response.headers["x-request-id"]
    assert line["event"] == "request"
    assert (line["method"], line["path"], line["status"]) == ("GET", "/api/health", 200)
    assert line["route"] == "/api/health"
    assert line["queries"] == 0
    assert line["duration_ms"] >= 0


def test_every_request_gets_its_own_id(offline_client: TestClient) -> None:
    ids = {offline_client.get("/api/health").headers["x-request-id"] for _ in range(3)}

    assert len(ids) == 3


def test_a_crash_returns_500_and_logs_the_traceback_under_the_same_id(
    read_log: ReadLog, failing_app: FastAPI
) -> None:
    response = TestClient(failing_app).get("/api/broken/7")

    assert response.status_code == 500
    assert response.json() == {"detail": "Internal Server Error"}
    before, error, request = read_log()
    ids = {line["request_id"] for line in (before, error, request)}
    assert ids == {response.headers["x-request-id"]}
    assert (before["event"], before["item"]) == ("about_to_fail", 7)
    assert error["level"] == "error"
    assert error["exception"].endswith("RuntimeError: planted")
    assert (request["route"], request["status"]) == ("/api/broken/{item}", 500)
    assert request["level"] == "error"


def test_an_unknown_path_is_logged_without_a_route(
    read_log: ReadLog, offline_client: TestClient
) -> None:
    assert offline_client.get("/api/nothing").status_code == 404

    [line] = read_log()
    assert (line["path"], line["route"], line["status"]) == ("/api/nothing", None, 404)


@pytest.mark.db
def test_the_request_line_counts_database_queries(read_log: ReadLog, client: TestClient) -> None:
    assert isinstance(client.app, FastAPI)

    @client.app.get("/api/twice")
    def ask_twice(session: SessionDep) -> None:
        session.execute(text("SELECT 1"))
        session.execute(text("SELECT 2"))

    client.get("/api/twice")

    [line] = read_log()
    assert (line["route"], line["queries"]) == ("/api/twice", 2)

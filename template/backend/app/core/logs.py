import logging
import sys
from collections.abc import Callable
from logging.handlers import RotatingFileHandler
from pathlib import Path

import structlog
from structlog.typing import EventDict, Processor, WrappedLogger

LOG_FILE_MAX_BYTES = 5_000_000
SERVER_LOGGERS = ("uvicorn", "uvicorn.error", "uvicorn.access")

SHARED_PROCESSORS: tuple[Processor, ...] = (
    structlog.contextvars.merge_contextvars,
    structlog.stdlib.add_log_level,
    structlog.stdlib.add_logger_name,
    structlog.processors.TimeStamper(fmt="iso", utc=True),
)


def drop_uvicorn_colours(_: WrappedLogger, __: str, event: EventDict) -> EventDict:
    event.pop("color_message", None)
    return event


def formatter(*renderers: Processor) -> logging.Formatter:
    return structlog.stdlib.ProcessorFormatter(
        foreign_pre_chain=[*SHARED_PROCESSORS, structlog.stdlib.ExtraAdder(), drop_uvicorn_colours],
        processors=[structlog.stdlib.ProcessorFormatter.remove_processors_meta, *renderers],
    )


def json_formatter() -> logging.Formatter:
    return formatter(
        structlog.processors.format_exc_info, structlog.processors.JSONRenderer(default=str)
    )


def readable_formatter() -> logging.Formatter:
    return formatter(
        structlog.dev.ConsoleRenderer(exception_formatter=structlog.dev.plain_traceback)
    )


def terminal_handler() -> logging.Handler:
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(readable_formatter() if sys.stderr.isatty() else json_formatter())
    return handler


def file_handler(path: Path) -> logging.Handler:
    path.parent.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(
        path, maxBytes=LOG_FILE_MAX_BYTES, backupCount=1, encoding="utf-8", delay=True
    )
    handler.setFormatter(json_formatter())
    return handler


def send_server_logs_to_the_root_logger() -> None:
    for name in SERVER_LOGGERS:
        server_logger = logging.getLogger(name)
        server_logger.handlers.clear()
        server_logger.propagate = name != "uvicorn.access"


def configure_logging(log_file: Path | None) -> Callable[[], None]:
    handlers = [file_handler(log_file)] if log_file else []
    if not handlers or sys.stderr.isatty():
        handlers.append(terminal_handler())
    root = logging.getLogger()
    for handler in handlers:
        root.addHandler(handler)
    root.setLevel(logging.INFO)
    send_server_logs_to_the_root_logger()
    structlog.configure(
        processors=[*SHARED_PROCESSORS, structlog.stdlib.ProcessorFormatter.wrap_for_formatter],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
    )

    def remove() -> None:
        for handler in handlers:
            root.removeHandler(handler)
            handler.close()

    return remove

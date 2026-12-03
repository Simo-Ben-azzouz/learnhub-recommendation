from __future__ import annotations

import atexit
import json
import logging
import sys
from contextvars import ContextVar
from datetime import UTC, datetime
from logging.handlers import QueueHandler, QueueListener
from queue import SimpleQueue
from typing import Any

_request_id: ContextVar[str] = ContextVar("request_id", default="-")

_EXTRA_FIELDS = (
    "user_id",
    "algo",
    "model_version",
    "duration_ms",
    "n_items",
    "cache",
    "method",
    "path",
    "status_code",
    "run_id",
    "course_id",
    "lesson_id",
    "score",
    "n_users",
    "n_items",
    "n_items_trained",
    "n_interactions",
    "n_cold_users",
    "n_cold_courses",
    "top10_share",
)


def get_request_id() -> str:
    return _request_id.get()


def set_request_id(value: str) -> None:
    _request_id.set(value)


class JsonFormatter(logging.Formatter):
    """Format JSONL stable, sans fuite d'attributs internes de `logging`."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.now(UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "event": record.getMessage(),
            "request_id": _request_id.get(),
        }
        for field in _EXTRA_FIELDS:
            value = getattr(record, field, None)
            if value is not None:
                payload[field] = value
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False, default=str)


def configure_logging(level: str = "INFO") -> None:
    """Installe un logging JSON non bloquant (QueueHandler + listener unique)."""
    root = logging.getLogger()
    if getattr(root, "_learnhub_configured", False):
        root.setLevel(level)
        return

    stream = logging.StreamHandler(sys.stdout)
    stream.setFormatter(JsonFormatter())

    queue: SimpleQueue[logging.LogRecord] = SimpleQueue()
    queue_handler = QueueHandler(queue)
    root.handlers = [queue_handler]
    root.setLevel(level)

    listener = QueueListener(queue, stream, respect_handler_level=True)
    listener.start()
    atexit.register(listener.stop)

    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        logging.getLogger(name).handlers = []
        logging.getLogger(name).propagate = True
    logging.getLogger("uvicorn.access").disabled = True

    root._learnhub_configured = True  # type: ignore[attr-defined]

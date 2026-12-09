"""Structured logging configuration."""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from .middleware import get_request_id


class RequestIDFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = get_request_id()
        return True


class JsonFormatter(logging.Formatter):
    """One JSON object per line; never formats secrets unless they were logged."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "time": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": getattr(record, "request_id", "-"),
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False, default=str)


class PlainFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        base = super().format(record)
        return f"{base} [rid={getattr(record, 'request_id', '-')}]"


def build_logging(log_dir: Path, debug: bool, json_output: bool) -> dict[str, Any]:
    log_path = Path(log_dir) / "app.log"
    formatter = "json" if json_output else "plain"
    return {
        "version": 1,
        "disable_existing_loggers": False,
        "filters": {
            "request_id": {
                "()": "apps.core.logging_config.RequestIDFilter",
            }
        },
        "formatters": {
            "json": {"()": "apps.core.logging_config.JsonFormatter"},
            "plain": {
                "()": "apps.core.logging_config.PlainFormatter",
                "format": "%(asctime)s %(levelname)s %(name)s %(message)s",
            },
        },
        "handlers": {
            "console": {
                "class": "logging.StreamHandler",
                "formatter": formatter,
                "filters": ["request_id"],
            },
            "file": {
                "class": "logging.handlers.RotatingFileHandler",
                "filename": str(log_path),
                "maxBytes": 5_000_000,
                "backupCount": 5,
                "formatter": formatter,
                "filters": ["request_id"],
            },
        },
        "root": {
            "handlers": ["console", "file"],
            "level": "DEBUG" if debug else "INFO",
        },
        "loggers": {
            "django": {
                "handlers": ["console", "file"],
                "level": "INFO",
                "propagate": False,
            },
            "apps": {
                "handlers": ["console", "file"],
                "level": "DEBUG" if debug else "INFO",
                "propagate": False,
            },
        },
    }

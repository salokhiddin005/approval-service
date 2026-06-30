import json
import logging
import sys
from datetime import datetime, timezone

from app.config import settings

_REDACT_KEYS = {
    "authorization",
    "cookie",
    "set-cookie",
    "token",
    "access_token",
    "refresh_token",
    "password",
    "secret",
    "api_key",
    "apikey",
    "storage_key",
    "signed_url",
}


def redact(data: dict) -> dict:
    """Strip secret-like keys before anything reaches a log line, defense in depth."""
    return {k: ("***" if k.lower() in _REDACT_KEYS else v) for k, v in data.items()}


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        extra = getattr(record, "context", None)
        if extra:
            payload.update(redact(extra))
        return json.dumps(payload)


def configure_logging() -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(settings.log_level)


def log_event(logger: logging.Logger, message: str, **context) -> None:
    logger.info(message, extra={"context": context})

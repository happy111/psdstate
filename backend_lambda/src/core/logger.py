
import json
import logging
import sys

from contextvars import ContextVar
from datetime import datetime, timezone


# Application logger namespace
LOGGER_NAME = "src"


# Request-specific context
request_id_var: ContextVar[str] = ContextVar(
    "request_id",
    default="-",
)


class JsonFormatter(logging.Formatter):
    """Convert application logs into JSON format."""

    def format(
        self,
        record: logging.LogRecord,
    ) -> str:

        log_data = {
            "timestamp": datetime.fromtimestamp(
                record.created,
                tz=timezone.utc,
            ).isoformat(),

            "level": record.levelname,
            "logger": record.name,
            "request_id": request_id_var.get(),
            "message": record.getMessage(),
        }

        fields = (
            "method",
            "route",
            "status_code",
            "duration_ms",
            "error_type",
            "job_id",
        )

        for field in fields:
            if hasattr(record, field):
                log_data[field] = getattr(record, field)

        return json.dumps(
            log_data,
            ensure_ascii=False,
            default=str,
        )


def configure_logging(
    level: str = "INFO",
) -> None:
    """Configure application-wide logging."""

    logger = logging.getLogger(LOGGER_NAME)

    logger.setLevel(level)

    logger.propagate = False

    if not any(
        isinstance(handler.formatter, JsonFormatter)
        for handler in logger.handlers
    ):

        handler = logging.StreamHandler(sys.stdout)

        handler.setFormatter(JsonFormatter())

        logger.addHandler(handler)


def get_logger(name: str) -> logging.Logger:
    """Return a named application logger."""

    return logging.getLogger(name)

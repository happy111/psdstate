
import json
import logging

import pytest

from src.core.logger import (
    JsonFormatter,
    configure_logging,
    get_logger,
    request_id_var,
)


@pytest.fixture
def app_logger():

    logger = logging.getLogger("src")

    old_handlers = [
        handler for handler in logger.handlers
        if isinstance(handler.formatter, JsonFormatter)
    ]
    old_level = logger.level
    old_propagate = logger.propagate

    for handler in old_handlers:
        logger.removeHandler(handler)

    try:
        yield logger

    finally:
        for handler in logger.handlers[:]:
            if isinstance(handler.formatter, JsonFormatter):
                logger.removeHandler(handler)
                handler.close()

        for handler in old_handlers:
            logger.addHandler(handler)
        logger.setLevel(old_level)
        logger.propagate = old_propagate


def make_record():

    return logging.LogRecord(
        "src.demo",
        logging.INFO,
        __file__,
        1,
        "Space %s",
        ("created",),
        None,
    )


def test_json_format():

    formatter = JsonFormatter()

    record = make_record()

    data = json.loads(
        formatter.format(record)
    )

    assert data["message"] == "Space created"
    assert data["level"] == "INFO"
    assert data["logger"] == "src.demo"

    assert data["timestamp"].endswith(
        "+00:00"
    )


def test_request_id():

    token = request_id_var.set("req-101")

    try:
        formatter = JsonFormatter()

        data = json.loads(
            formatter.format(make_record())
        )

        assert data["request_id"] == "req-101"

    finally:
        request_id_var.reset(token)


def test_extra_fields():

    record = make_record()

    record.status_code = 200
    record.duration_ms = 25.5
    record.secret = "not-for-logs"

    data = json.loads(
        JsonFormatter().format(record)
    )

    assert data["status_code"] == 200
    assert data["duration_ms"] == 25.5

    assert "secret" not in data


def test_configure_logging(app_logger):

    configure_logging("DEBUG")

    assert app_logger.level == logging.DEBUG

    assert app_logger.propagate is False

    assert any(
        isinstance(handler.formatter, JsonFormatter)
        for handler in app_logger.handlers
    )


def test_no_duplicate_handlers(app_logger):

    configure_logging()
    configure_logging()

    assert sum(
        isinstance(handler.formatter, JsonFormatter)
        for handler in app_logger.handlers
    ) == 1


def test_configure_logging_preserves_other_handlers(app_logger):

    other_handler = logging.NullHandler()
    app_logger.addHandler(other_handler)

    try:
        configure_logging()
        configure_logging()

        assert other_handler in app_logger.handlers
        assert sum(
            isinstance(handler.formatter, JsonFormatter)
            for handler in app_logger.handlers
        ) == 1
    finally:
        app_logger.removeHandler(other_handler)
        other_handler.close()


def test_log_level_filtering(
    app_logger,
    capsys,
):

    configure_logging("INFO")

    logger = get_logger("src.demo")

    logger.debug("Hidden")
    logger.info("Visible")

    captured = capsys.readouterr()

    data = json.loads(captured.out)

    assert data["message"] == "Visible"


def test_get_logger():

    logger = get_logger("src.demo")

    assert logger is logging.getLogger(
        "src.demo"
    )

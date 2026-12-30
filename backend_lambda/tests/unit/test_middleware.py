
import asyncio
import logging

from uuid import UUID

import httpx
import pytest

from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse
from fastapi.testclient import TestClient

from src.core.logger import request_id_var
from src.core.middleware import (
    RequestContextMiddleware,
)


@pytest.fixture
def test_app():

    app = FastAPI()

    app.add_middleware(
        RequestContextMiddleware
    )

    @app.get("/test/{item_id}")
    async def test_endpoint(
        item_id: str,
        request: Request,
    ):

        return {
            "request_id": request.state.request_id,
            "context_id": request_id_var.get(),
        }

    @app.get("/slow")
    async def slow_endpoint():

        before = request_id_var.get()

        await asyncio.sleep(0.01)

        after = request_id_var.get()

        return {
            "before": before,
            "after": after,
        }

    @app.get("/error")
    async def error_endpoint():

        raise RuntimeError(
            "Sensitive error content"
        )

    @app.get("/stream")
    async def stream_endpoint():

        async def generate():

            yield request_id_var.get() + "\n"

            await asyncio.sleep(0)

            yield request_id_var.get() + "\n"

        return StreamingResponse(
            generate(),
            media_type="text/plain",
        )

    return app


@pytest.fixture
def middleware_caplog(caplog, monkeypatch):

    app_logger = logging.getLogger("src")
    monkeypatch.setattr(app_logger, "propagate", False)
    already_attached = caplog.handler in app_logger.handlers
    app_logger.addHandler(caplog.handler)

    try:
        yield caplog
    finally:
        if not already_attached:
            app_logger.removeHandler(caplog.handler)


def test_request_id_header(test_app):

    with TestClient(test_app) as client:

        response = client.get("/test/123")

    assert response.status_code == 200

    request_id = response.headers["X-Request-ID"]

    assert UUID(request_id).version == 4


def test_unique_request_ids(test_app):

    with TestClient(test_app) as client:

        first = client.get("/test/123")

        second = client.get("/test/123")

    assert (
        first.headers["X-Request-ID"]
        != second.headers["X-Request-ID"]
    )


def test_request_context(test_app):

    with TestClient(test_app) as client:

        response = client.get("/test/123")

    data = response.json()

    assert data["request_id"] == (
        response.headers["X-Request-ID"]
    )

    assert data["context_id"] == (
        response.headers["X-Request-ID"]
    )


def test_unknown_route(test_app):

    with TestClient(test_app) as client:

        response = client.get("/unknown")

    assert response.status_code == 404

    assert "X-Request-ID" in response.headers


def test_request_logging(
    test_app,
    middleware_caplog,
):

    with middleware_caplog.at_level(
        logging.INFO,
        logger="src.core.middleware",
    ):

        with TestClient(test_app) as client:

            client.get(
                "/test/private-value",
                params={"token": "secret-value"},
            )

    records = [
        record
        for record in middleware_caplog.records
        if record.name == "src.core.middleware"
    ]

    assert len(records) == 1

    record = records[0]

    assert record.method == "GET"
    assert record.route == "/test/{item_id}"
    assert record.status_code == 200
    assert record.duration_ms >= 0

    assert "private-value" not in record.route

    assert "secret-value" not in record.getMessage()


def test_unexpected_error(
    test_app,
    middleware_caplog,
):

    with middleware_caplog.at_level(
        logging.ERROR,
        logger="src.core.middleware",
    ):

        with TestClient(
            test_app,
            raise_server_exceptions=False,
        ) as client:

            response = client.get("/error")

    assert response.status_code == 500

    records = [
        record
        for record in middleware_caplog.records
        if record.name == "src.core.middleware"
    ]

    assert len(records) == 1

    record = records[0]

    assert record.error_type == "RuntimeError"
    assert record.status_code == 500

    assert "Sensitive error content" not in (
        record.getMessage()
    )


def test_context_cleanup(test_app):

    async def run():

        transport = httpx.ASGITransport(
            app=test_app,
            raise_app_exceptions=False,
        )

        token = request_id_var.set("previous")

        try:

            async with httpx.AsyncClient(
                transport=transport,
                base_url="http://test",
            ) as client:

                await client.get("/test/123")

                assert request_id_var.get() == (
                    "previous"
                )

                await client.get("/error")

                assert request_id_var.get() == (
                    "previous"
                )

        finally:

            request_id_var.reset(token)

    asyncio.run(run())


def test_concurrent_requests(test_app):

    async def run():

        transport = httpx.ASGITransport(
            app=test_app
        )

        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://test",
        ) as client:

            first, second = await asyncio.gather(
                client.get("/slow"),
                client.get("/slow"),
            )

        for response in (first, second):

            data = response.json()

            request_id = response.headers[
                "X-Request-ID"
            ]

            assert data["before"] == request_id
            assert data["after"] == request_id

        assert (
            first.headers["X-Request-ID"]
            != second.headers["X-Request-ID"]
        )

    asyncio.run(run())


def test_streaming_context(test_app):

    with TestClient(test_app) as client:

        response = client.get("/stream")

    request_id = response.headers["X-Request-ID"]

    assert response.text.splitlines() == [
        request_id,
        request_id,
    ]


from uuid import UUID

import pytest

from botocore.exceptions import ClientError

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from pydantic import BaseModel

from src.core.exceptions import FlowError

from src.core.exception_handlers import (
    register_exception_handlers,
    INTERNAL_ERROR_MESSAGE,
    CONFLICT_MESSAGE,
)

from src.core.middleware import (
    RequestContextMiddleware,
)


class SpaceInput(BaseModel):

    name: str
    brand: str


@pytest.fixture
def client():

    app = FastAPI(debug=False)

    app.add_middleware(
        RequestContextMiddleware
    )

    register_exception_handlers(app)

    @app.get("/flow/{status_code}")
    async def flow_error(status_code: int):

        raise FlowError(
            status_code,
            "Operation not allowed",
        )

    @app.get("/preflight")
    async def preflight_error():

        raise FlowError(
            422,
            "Add the required evidence.",
            missing=["evidence"],
        )

    @app.get("/aws/{error_code}")
    async def aws_error(
        error_code: str,
        conditional: bool = False,
    ):

        response = {
            "Error": {
                "Code": error_code,
                "Message": "Sensitive AWS information",
            }
        }

        if conditional:

            response["CancellationReasons"] = [
                {"Code": "None"},
                {
                    "Code": "ConditionalCheckFailed"
                },
            ]

        raise ClientError(
            response,
            "PutItem",
        )

    @app.get("/unexpected")
    async def unexpected_error():

        raise RuntimeError(
            "Sensitive internal information"
        )

    @app.get("/http-error")
    async def http_error():

        raise HTTPException(
            status_code=401,
            detail="Authentication required",
            headers={
                "WWW-Authenticate": "Bearer"
            },
        )

    @app.post("/validate")
    async def validate_space(
        data: SpaceInput,
    ):

        return data

    with TestClient(
        app,
        raise_server_exceptions=False,
    ) as test_client:

        yield test_client


@pytest.mark.parametrize(
    "status_code",
    [400, 401, 403, 404, 409, 413, 415, 422],
)
def test_flow_error_response(
    client,
    status_code,
):

    response = client.get(
        f"/flow/{status_code}"
    )

    assert response.status_code == status_code

    assert response.json() == {
        "detail": "Operation not allowed"
    }

    assert "X-Request-ID" in response.headers


def test_preflight_error(client):

    response = client.get("/preflight")

    assert response.status_code == 422

    assert response.json() == {
        "detail": {
            "message": "Add the required evidence.",
            "missing": ["evidence"],
        }
    }


def test_conditional_failure(client):

    response = client.get(
        "/aws/ConditionalCheckFailedException"
    )

    assert response.status_code == 409

    assert response.json() == {
        "detail": CONFLICT_MESSAGE
    }


def test_transaction_conditional_failure(client):

    response = client.get(
        "/aws/TransactionCanceledException",
        params={"conditional": True},
    )

    assert response.status_code == 409

    assert response.json() == {
        "detail": CONFLICT_MESSAGE
    }


def test_transaction_other_failure(client):

    response = client.get(
        "/aws/TransactionCanceledException"
    )

    assert response.status_code == 500

    assert response.json() == {
        "detail": INTERNAL_ERROR_MESSAGE
    }


def test_aws_access_denied(client):

    response = client.get(
        "/aws/AccessDeniedException"
    )

    assert response.status_code == 500

    assert response.json() == {
        "detail": INTERNAL_ERROR_MESSAGE
    }

    assert "Sensitive AWS information" not in (
        response.text
    )


def test_unexpected_error(client):

    response = client.get("/unexpected")

    assert response.status_code == 500

    assert response.json() == {
        "detail": INTERNAL_ERROR_MESSAGE
    }

    assert "Sensitive internal information" not in (
        response.text
    )


def test_unexpected_error_request_id(client):

    response = client.get("/unexpected")

    request_id = response.headers[
        "X-Request-ID"
    ]

    assert UUID(request_id).version == 4


def test_default_http_exception(client):

    response = client.get("/http-error")

    assert response.status_code == 401

    assert response.json() == {
        "detail": "Authentication required"
    }

    assert response.headers[
        "WWW-Authenticate"
    ] == "Bearer"

    assert "X-Request-ID" in response.headers


def test_default_validation_error(client):

    response = client.post(
        "/validate",
        json={"name": "Sales Analysis"},
    )

    assert response.status_code == 422

    detail = response.json()["detail"]

    assert isinstance(detail, list)

    assert detail[0]["loc"] == [
        "body",
        "brand",
    ]


def test_unknown_route(client):

    response = client.get("/unknown")

    assert response.status_code == 404

    assert response.json() == {
        "detail": "Not Found"
    }

    assert "X-Request-ID" in response.headers

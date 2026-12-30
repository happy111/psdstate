
from typing import Any

from botocore.exceptions import ClientError

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from .exceptions import FlowError


INTERNAL_ERROR_MESSAGE = (
    "Something went wrong on our side. Try again."
)

CONFLICT_MESSAGE = (
    "The resource has changed. Reload and try again."
)


def error_response(
    request: Request,
    status_code: int,
    detail: Any,
) -> JSONResponse:

    headers = {}

    request_id = getattr(
        request.state,
        "request_id",
        None,
    )

    if request_id:
        headers["X-Request-ID"] = request_id

    return JSONResponse(
        status_code=status_code,
        content={"detail": detail},
        headers=headers,
    )


async def flow_error_handler(
    request: Request,
    exc: FlowError,
) -> JSONResponse:

    return error_response(
        request=request,
        status_code=exc.status_code,
        detail=exc.detail,
    )


def is_conditional_failure(
    exc: ClientError,
) -> bool:

    error_code = exc.response.get(
        "Error",
        {},
    ).get("Code")

    if error_code == "ConditionalCheckFailedException":

        return True

    if error_code == "TransactionCanceledException":

        reasons = exc.response.get(
            "CancellationReasons",
            [],
        ) or []

        return any(
            reason.get("Code")
            == "ConditionalCheckFailed"
            for reason in reasons
        )

    return False


async def dynamodb_error_handler(
    request: Request,
    exc: ClientError,
) -> JSONResponse:

    if is_conditional_failure(exc):

        return error_response(
            request=request,
            status_code=409,
            detail=CONFLICT_MESSAGE,
        )

    # Let middleware observe unexpected AWS failures.
    raise exc


async def unexpected_error_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:

    return error_response(
        request=request,
        status_code=500,
        detail=INTERNAL_ERROR_MESSAGE,
    )


def register_exception_handlers(
    app: FastAPI,
) -> None:

    app.add_exception_handler(
        FlowError,
        flow_error_handler,
    )

    app.add_exception_handler(
        ClientError,
        dynamodb_error_handler,
    )

    app.add_exception_handler(
        Exception,
        unexpected_error_handler,
    )

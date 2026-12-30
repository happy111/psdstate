
import time

from uuid import uuid4

from starlette.datastructures import MutableHeaders
from starlette.types import (
    ASGIApp,
    Scope,
    Receive,
    Send,
    Message,
)

from .logger import (
    get_logger,
    request_id_var,
)


logger = get_logger(__name__)


class RequestContextMiddleware:
    """Manage request context and HTTP logging."""

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:

        # Process HTTP requests only.
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        # Generate request ID.
        request_id = str(uuid4())

        # Set request context.
        token = request_id_var.set(request_id)

        # Make request ID available to endpoints.
        scope.setdefault("state", {})
        scope["state"]["request_id"] = request_id

        # Start execution timer.
        start_time = time.perf_counter()

        status_code = None
        error_type = None

        async def send_wrapper(
            message: Message,
        ) -> None:

            nonlocal status_code

            if message["type"] == "http.response.start":

                status_code = message["status"]

                headers = MutableHeaders(
                    scope=message
                )

                headers["X-Request-ID"] = request_id

            await send(message)

        try:

            await self.app(
                scope,
                receive,
                send_wrapper,
            )

        except Exception as exc:

            error_type = type(exc).__name__

            raise

        finally:

            try:
                duration_ms = round(
                    (
                        time.perf_counter()
                        - start_time
                    ) * 1000,
                    2,
                )

                route = scope.get("route")

                route_template = (
                    getattr(route, "path", None)
                    or "<unmatched>"
                )

                log_data = {
                    "method": scope["method"],
                    "route": route_template,
                    "status_code": (
                        status_code
                        if status_code is not None
                        else 500
                    ),
                    "duration_ms": duration_ms,
                }

                if error_type:
                    log_data["error_type"] = error_type

                    logger.error(
                        "Request execution failed",
                        extra=log_data,
                    )

                elif log_data["status_code"] >= 500:

                    logger.error(
                        "Request completed with server error",
                        extra=log_data,
                    )

                elif log_data["status_code"] >= 400:

                    logger.warning(
                        "Request completed with client error",
                        extra=log_data,
                    )

                else:

                    logger.info(
                        "Request completed",
                        extra=log_data,
                    )

            finally:

                request_id_var.reset(token)

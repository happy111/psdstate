import json

import pytest

from src.core.config import Settings
from handler import (
    handler,
    settings,
    validate_lambda_settings,
)


def test_lambda_handler():

    event = {
        "version": "2.0",
        "routeKey": "GET /openapi.json",
        "rawPath": "/openapi.json",
        "rawQueryString": "",
        "headers": {
            "host": "localhost"
        },
        "requestContext": {
            "stage": "$default",
            "http": {
                "method": "GET",
                "path": "/openapi.json",
                "sourceIp": "127.0.0.1",
            },
        },
        "isBase64Encoded": False,
    }

    response = handler(event, {})

    assert response["statusCode"] == 200

    body = json.loads(response["body"])

    assert body["info"]["title"] == settings.app_name


def test_lambda_rejects_local_configuration():

    local_settings = Settings(
        _env_file=None,
        environment="local",
        auth_mode="demo",
    )

    with pytest.raises(RuntimeError):
        validate_lambda_settings(local_settings)


def test_lambda_accepts_entra_configuration():

    entra_settings = Settings(
        _env_file=None,
        environment="dev",
        auth_mode="entra",
        dynamodb_endpoint_url=None,
    )

    validate_lambda_settings(entra_settings)
import json
from unittest.mock import Mock

import pytest

from fastapi.testclient import TestClient
from mangum import Mangum
from pydantic import ValidationError

from src.core.config import Settings, get_settings
from app import create_app


def make_app(mode="demo"):

    app = create_app()

    settings = Settings(
        environment="local",
        auth_mode=mode,
        _env_file=None,
    )

    app.dependency_overrides[get_settings] = (
        lambda: settings
    )

    return app


@pytest.fixture
def demo_client():

    with TestClient(make_app()) as client:
        yield client


def test_demo_users(demo_client):

    response = demo_client.get("/api/demo-users")

    assert response.status_code == 200
    assert len(response.json()["users"]) == 3


@pytest.mark.parametrize(
    "user_id, role",
    [
        ("demo-ipst", "ipst"),
        ("demo-insights", "insights"),
        ("demo-functional", "functional"),
    ],
)
def test_get_me(demo_client, user_id, role):

    response = demo_client.get(
        "/api/me",
        headers={"X-Demo-User": user_id},
    )

    assert response.status_code == 200
    assert response.json()["id"] == user_id
    assert response.json()["role"] == role


def test_missing_demo_user_uses_default(demo_client):

    response = demo_client.get("/api/me")

    assert response.status_code == 200
    assert response.json()["id"] == "demo-ipst"


def test_invalid_demo_user(demo_client):

    response = demo_client.get(
        "/api/me",
        headers={"X-Demo-User": "invalid-user"},
    )

    assert response.status_code == 401


def test_entra_demo_users_disabled():

    with TestClient(make_app("entra")) as client:

        response = client.get("/api/demo-users")

        assert response.status_code == 404


def test_entra_missing_claims():

    with TestClient(make_app("entra")) as client:

        response = client.get("/api/me")

        assert response.status_code == 401


def test_demo_not_allowed_in_production():

    with pytest.raises(ValidationError):

        Settings(
            environment="prod",
            auth_mode="demo",
            _env_file=None,
        )


def test_entra_user():

    app = make_app("entra")

    handler = Mangum(
        app,
        lifespan="off",
    )

    event = {
        "version": "2.0",
        "routeKey": "GET /api/me",
        "rawPath": "/api/me",
        "rawQueryString": "",
        "headers": {
            "host": "test.example",
        },
        "requestContext": {
            "http": {
                "method": "GET",
                "path": "/api/me",
                "sourceIp": "127.0.0.1",
            },
            "authorizer": {
                "jwt": {
                    "claims": {
                        "oid": "test-user-001",
                        "name": "Alex Example",
                        "roles": ["insights"],
                    }
                }
            }
        },
        "isBase64Encoded": False,
    }

    response = handler(event, {})

    body = json.loads(response["body"])

    assert response["statusCode"] == 200
    assert body["id"] == "test-user-001"
    assert body["role"] == "insights"


def test_create_user_uses_dynamodb_client(monkeypatch):
    from src.routes import users

    client = Mock()
    monkeypatch.setattr(users, "get_dynamodb_client", lambda: client)
    app = make_app()
    app.dependency_overrides[get_settings] = lambda: Settings(
        _env_file=None,
        environment="local",
        auth_mode="demo",
        users_table_name="test-users",
    )

    with TestClient(app) as test_client:
        response = test_client.post(
            "/api/users",
            headers={"X-Demo-User": "demo-ipst"},
            json={"name": "Alex Example", "role": "insights"},
        )

    assert response.status_code == 201
    assert response.json()["name"] == "Alex Example"
    client.put_item.assert_called_once()
    assert client.put_item.call_args.kwargs["TableName"] == "test-users"
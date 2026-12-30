from uuid import UUID

import boto3
import pytest

from botocore.stub import ANY, Stubber
from fastapi.testclient import TestClient

from src.core.config import Settings, get_settings
from app import create_app
from src.routes import users as user_routes


TABLE = "psd-dev-users"

HEADERS = {
    "X-Demo-User": "demo-ipst",
}


@pytest.fixture
def dynamodb():

    client = boto3.client(
        "dynamodb",
        region_name="us-east-1",
        aws_access_key_id="test",
        aws_secret_access_key="test",
    )

    with Stubber(client) as stubber:

        yield client, stubber

        stubber.assert_no_pending_responses()


@pytest.fixture
def api(dynamodb, monkeypatch):

    client, stubber = dynamodb

    monkeypatch.setattr(
        user_routes,
        "get_dynamodb_client",
        lambda: client,
    )

    app = create_app()

    app.dependency_overrides[get_settings] = (
        lambda: Settings(
            environment="local",
            auth_mode="demo",
            users_table_name=TABLE,
            _env_file=None,
        )
    )

    with TestClient(app) as test_client:

        yield test_client, stubber


def test_create_user(api):

    client, stubber = api

    stubber.add_response(
        "put_item",
        {},
        {
            "TableName": TABLE,
            "ConditionExpression": "attribute_not_exists(id)",
            "Item": {
                "id": {"S": ANY},
                "name": {"S": "Umesh Samal"},
                "role": {"S": "insights"},
                "created_at": {"S": ANY},
            },
        },
    )

    response = client.post(
        "/api/users",
        headers=HEADERS,
        json={
            "name": "Umesh Samal",
            "role": "insights",
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert str(UUID(data["id"])) == data["id"]
    assert data["name"] == "Umesh Samal"
    assert data["role"] == "insights"


def test_list_users(api):

    client, stubber = api

    stubber.add_response(
        "scan",
        {
            "Items": [
                {
                    "id": {"S": "user-1"},
                    "name": {"S": "Umesh Samal"},
                    "role": {"S": "insights"},
                    "created_at": {
                        "S": "2026-12-29T00:00:00Z"
                    },
                }
            ]
        },
        {
            "TableName": TABLE,
            "ConsistentRead": True,
        },
    )

    response = client.get(
        "/api/users",
        headers=HEADERS,
    )

    assert response.status_code == 200
    assert len(response.json()["users"]) == 1


def test_list_empty(api):

    client, stubber = api

    stubber.add_response(
        "scan",
        {"Items": []},
        {
            "TableName": TABLE,
            "ConsistentRead": True,
        },
    )

    response = client.get(
        "/api/users",
        headers=HEADERS,
    )

    assert response.status_code == 200
    assert response.json() == {"users": []}


def test_invalid_role(api):

    client, _ = api

    response = client.post(
        "/api/users",
        headers=HEADERS,
        json={
            "name": "Test User",
            "role": "invalid-role",
        },
    )

    assert response.status_code == 422


def test_unauthorized_user(api):

    client, _ = api

    response = client.get(
        "/api/users",
        headers={"X-Demo-User": "invalid-user"},
    )

    assert response.status_code == 401


def test_database_failure(api):

    client, stubber = api

    stubber.add_client_error(
        "scan",
        service_error_code="ResourceNotFoundException",
    )

    response = client.get(
        "/api/users",
        headers=HEADERS,
    )

    assert response.status_code == 503
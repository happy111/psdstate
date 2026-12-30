import boto3
import pytest

from botocore.stub import Stubber
from fastapi.testclient import TestClient

from src.core.config import Settings, get_settings
from app import create_app
from src.routes import spaces as space_routes


TABLE = "psd-dev-backend-state"

HEADERS = {
    "X-Demo-User": "demo-ipst",
}


SCAN_PARAMS = {
    "TableName": TABLE,
    "ConsistentRead": True,
    "FilterExpression": (
        "begins_with(#pk, :space) AND #sk = :meta"
    ),
    "ExpressionAttributeNames": {
        "#pk": "PK",
        "#sk": "SK",
    },
    "ExpressionAttributeValues": {
        ":space": {"S": "SPACE#"},
        ":meta": {"S": "META"},
    },
}


def make_item(space_id, members):

    return {
        "PK": {"S": f"SPACE#{space_id}"},
        "SK": {"S": "META"},
        "name": {"S": "Sales Analysis"},
        "brand": {"S": "Brand A"},
        "created_by": {"S": "demo-ipst"},
        "created_at": {
            "S": "2026-12-29T10:00:00Z"
        },
        "members": {
            "L": [{"S": m} for m in members]
        },
        "schema_version": {"N": "1"},
    }


@pytest.fixture
def api(monkeypatch):

    client = boto3.client(
        "dynamodb",
        region_name="us-east-1",
        aws_access_key_id="test",
        aws_secret_access_key="test",
    )

    monkeypatch.setattr(
        space_routes,
        "get_dynamodb_client",
        lambda: client,
    )

    app = create_app()

    app.dependency_overrides[get_settings] = (
        lambda: Settings(
            environment="local",
            auth_mode="demo",
            backend_state_table_name=TABLE,
            _env_file=None,
        )
    )

    with Stubber(client) as stubber:

        with TestClient(app) as test_client:

            yield test_client, stubber

            stubber.assert_no_pending_responses()


def test_list_spaces(api):

    client, stubber = api

    stubber.add_response(
        "scan",
        {
            "Items": [
                make_item("space-1", ["demo-ipst"])
            ]
        },
        SCAN_PARAMS,
    )

    response = client.get(
        "/api/spaces",
        headers=HEADERS,
    )

    assert response.status_code == 200

    spaces = response.json()["spaces"]

    assert len(spaces) == 1
    assert spaces[0]["space_id"] == "space-1"


def test_empty_spaces(api):

    client, stubber = api

    stubber.add_response(
        "scan",
        {"Items": []},
        SCAN_PARAMS,
    )

    response = client.get(
        "/api/spaces",
        headers=HEADERS,
    )

    assert response.status_code == 200
    assert response.json() == {"spaces": []}


def test_unauthorized_user(api):

    client, _ = api

    response = client.get(
        "/api/spaces",
        headers={"X-Demo-User": "invalid-user"},
    )

    assert response.status_code == 401


def test_local_demo_lists_spaces_without_membership(api):

    client, stubber = api

    stubber.add_response(
        "scan",
        {
            "Items": [
                make_item("space-1", ["demo-insights"])
            ]
        },
        SCAN_PARAMS,
    )

    response = client.get(
        "/api/spaces",
        headers=HEADERS,
    )

    assert response.status_code == 200
    assert [space["space_id"] for space in response.json()["spaces"]] == [
        "space-1"
    ]


def test_database_failure(api):

    client, stubber = api

    stubber.add_client_error(
        "scan",
        service_error_code="ResourceNotFoundException",
        expected_params=SCAN_PARAMS,
    )

    response = client.get(
        "/api/spaces",
        headers=HEADERS,
    )

    assert response.status_code == 503
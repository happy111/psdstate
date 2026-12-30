from unittest.mock import Mock

from botocore.exceptions import ClientError

from src.core.config import Settings
from src.repository.health import HealthRepository
from src.routes.health import get_health_service
from src.services.health import HealthService


def test_health_is_public_and_does_not_check_dependencies(client):
    repository = Mock(spec=HealthRepository)
    service = HealthService(
        settings=Settings(_env_file=None, s3_bucket_name="test-bucket"),
        repository=repository,
    )
    client.app.dependency_overrides[get_health_service] = lambda: service

    response = client.get("/api/health")

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"ok", "agents", "extraction", "storage", "models"}
    assert body["ok"] is True
    assert body["storage"]["bucket"] == "test-bucket"
    assert body["agents"]["behavior_gap"]["reachable"] is None
    assert body["extraction"]["available"] is None
    repository.check_dynamodb.assert_not_called()


def test_deep_health_reports_database_failure(client):
    repository = Mock(spec=HealthRepository)
    repository.check_dynamodb.return_value = False
    service = HealthService(
        settings=Settings(_env_file=None, environment="local", auth_mode="demo"),
        repository=repository,
    )
    client.app.dependency_overrides[get_health_service] = lambda: service

    response = client.get("/api/health?deep=true")

    assert response.status_code == 200
    assert response.json()["ok"] is False
    assert response.json()["storage"]["error"] == "DynamoDB read check failed."
    repository.check_dynamodb.assert_called_once_with()


def test_deep_health_success(client):
    repository = Mock(spec=HealthRepository)
    repository.check_dynamodb.return_value = True
    client.app.dependency_overrides[get_health_service] = lambda: HealthService(
        settings=Settings(_env_file=None, environment="local", auth_mode="demo"),
        repository=repository,
    )

    response = client.get("/api/health?deep=true")

    assert response.status_code == 200
    assert response.json()["ok"] is True
    assert response.json()["storage"]["error"] is None
    repository.check_dynamodb.assert_called_once_with()


def test_deep_health_is_disabled_outside_local(client):
    repository = Mock(spec=HealthRepository)
    client.app.dependency_overrides[get_health_service] = lambda: HealthService(
        settings=Settings(_env_file=None, environment="dev", auth_mode="entra"),
        repository=repository,
    )

    response = client.get("/api/health?deep=true")

    assert response.status_code == 403
    repository.check_dynamodb.assert_not_called()


def test_database_health_loads_table_and_logs(client, monkeypatch):
    from src.routes import health

    table = Mock()
    table.name = "test-table"
    table.table_status = "ACTIVE"
    logger = Mock()
    monkeypatch.setattr(health, "get_backend_state_table", lambda: table)
    monkeypatch.setattr(health, "logger", logger)

    response = client.get("/api/health/database")

    assert response.status_code == 200
    assert response.json() == {
        "status": "connected",
        "table_name": "test-table",
        "table_status": "ACTIVE",
    }
    table.load.assert_called_once_with()
    logger.info.assert_called_once_with("Checking backend state table")


def test_database_health_logs_aws_failure(client, monkeypatch):
    from src.routes import health

    table = Mock()
    table.load.side_effect = ClientError(
        {"Error": {"Code": "ResourceNotFoundException", "Message": "missing"}},
        "DescribeTable",
    )
    logger = Mock()
    monkeypatch.setattr(health, "get_backend_state_table", lambda: table)
    monkeypatch.setattr(health, "logger", logger)

    response = client.get("/api/health/database")

    assert response.status_code == 503
    assert response.json() == {"detail": "DynamoDB connection failed"}
    logger.error.assert_called_once_with(
        "DynamoDB health check failed",
        extra={"error_type": "ClientError"},
    )


def test_database_health_without_configured_table(client, monkeypatch):
    from src.core import database
    from src.routes import health

    dynamodb = Mock()
    logger = Mock()
    monkeypatch.setattr(
        database,
        "get_settings",
        lambda: Settings(_env_file=None, backend_state_table_name=None),
    )
    monkeypatch.setattr(database, "get_dynamodb", dynamodb)
    monkeypatch.setattr(health, "logger", logger)

    response = client.get("/api/health/database")

    assert response.status_code == 503
    assert response.json() == {"detail": "DynamoDB connection failed"}
    dynamodb.assert_not_called()
    logger.error.assert_called_once_with(
        "DynamoDB health check failed",
        extra={"error_type": "RuntimeError"},
    )


def test_repository_reports_unconfigured_table_without_creating_client(monkeypatch):
    from src.repository import health

    def missing_table():
        raise RuntimeError("Backend-state table is not configured")

    client = Mock()
    monkeypatch.setattr(health, "get_backend_table_name", missing_table)
    monkeypatch.setattr(health, "get_dynamodb_client", client)

    assert HealthRepository().check_dynamodb() is False
    client.assert_not_called()


def test_repository_checks_configured_table(monkeypatch):
    from src.repository import health

    client = Mock()
    monkeypatch.setattr(health, "get_backend_table_name", lambda: "test-table")
    monkeypatch.setattr(health, "get_dynamodb_client", lambda: client)

    assert HealthRepository().check_dynamodb() is True
    client.get_item.assert_called_once_with(
        TableName="test-table",
        Key={"PK": {"S": "TEST#CONNECTION"}, "SK": {"S": "META"}},
        ConsistentRead=True,
        ProjectionExpression="PK",
    )


def test_repository_reports_aws_failure(monkeypatch):
    from src.repository import health

    client = Mock()
    client.get_item.side_effect = ClientError(
        {"Error": {"Code": "ResourceNotFoundException", "Message": "missing"}},
        "GetItem",
    )
    monkeypatch.setattr(health, "get_backend_table_name", lambda: "test-table")
    monkeypatch.setattr(health, "get_dynamodb_client", lambda: client)

    assert HealthRepository().check_dynamodb() is False

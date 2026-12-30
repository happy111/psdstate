
from unittest.mock import Mock, patch

import pytest

from src.core.config import Settings

from src.core.database import (
    get_dynamodb_client,
    get_backend_table_name,
    get_agent_table_name,
)


@pytest.fixture(autouse=True)
def clear_database_cache():

    get_dynamodb_client.cache_clear()

    yield

    get_dynamodb_client.cache_clear()


@pytest.fixture
def settings(monkeypatch):

    import os

    for key in list(os.environ):

        if key.startswith("PSD_"):

            monkeypatch.delenv(
                key,
                raising=False,
            )

    return Settings(
        _env_file=None,
        environment="local",
        auth_mode="demo",
        aws_region="us-east-1",
        backend_state_table_name=(
            "test-backend-state"
        ),
        agent_state_table_name=(
            "test-agent-state"
        ),
        dynamodb_endpoint_url=None,
        aws_connect_timeout=2,
        aws_read_timeout=3,
        aws_total_max_attempts=2,
    )


def test_aws_dynamodb_client(settings):

    with (
        patch(
            "src.core.database.get_settings",
            return_value=settings,
        ),
        patch(
            "src.core.database.boto3.client"
        ) as mock_client,
    ):

        mock_client.return_value = Mock()

        client = get_dynamodb_client()

        assert client is mock_client.return_value

        mock_client.assert_called_once()

        args = mock_client.call_args.args

        kwargs = mock_client.call_args.kwargs

        assert args[0] == "dynamodb"

        assert kwargs["region_name"] == "us-east-1"

        assert "endpoint_url" not in kwargs

        assert "aws_access_key_id" not in kwargs

        assert "aws_secret_access_key" not in kwargs


def test_local_dynamodb_client(settings):

    local_settings = settings.model_copy(
        update={
            "dynamodb_endpoint_url": (
                "http://localhost:8000"
            )
        }
    )

    with (
        patch(
            "src.core.database.get_settings",
            return_value=local_settings,
        ),
        patch(
            "src.core.database.boto3.client"
        ) as mock_client,
    ):

        get_dynamodb_client()

        kwargs = mock_client.call_args.kwargs

        assert kwargs["endpoint_url"] == (
            "http://localhost:8000"
        )

        assert kwargs["aws_access_key_id"] == "local"

        assert kwargs["aws_secret_access_key"] == "local"


def test_dynamodb_client_cache(settings):

    with (
        patch(
            "src.core.database.get_settings",
            return_value=settings,
        ),
        patch(
            "src.core.database.boto3.client"
        ) as mock_client,
    ):

        client1 = get_dynamodb_client()

        client2 = get_dynamodb_client()

        assert client1 is client2

        mock_client.assert_called_once()


def test_dynamodb_client_timeouts(settings):

    with (
        patch(
            "src.core.database.get_settings",
            return_value=settings,
        ),
        patch(
            "src.core.database.boto3.client"
        ) as mock_client,
    ):

        get_dynamodb_client()

        config = mock_client.call_args.kwargs[
            "config"
        ]

        assert config.connect_timeout == 2

        assert config.read_timeout == 3


def test_dynamodb_client_retries(settings):

    with (
        patch(
            "src.core.database.get_settings",
            return_value=settings,
        ),
        patch(
            "src.core.database.boto3.client"
        ) as mock_client,
    ):

        get_dynamodb_client()

        config = mock_client.call_args.kwargs[
            "config"
        ]

        assert config.retries["mode"] == "standard"

        assert (
            config.retries["total_max_attempts"]
            == 2
        )


def test_backend_table_name(settings):

    with patch(
        "src.core.database.get_settings",
        return_value=settings,
    ):

        assert get_backend_table_name() == (
            "test-backend-state"
        )


def test_agent_table_name(settings):

    with patch(
        "src.core.database.get_settings",
        return_value=settings,
    ):

        assert get_agent_table_name() == (
            "test-agent-state"
        )


def test_missing_backend_table_name(settings):

    invalid_settings = settings.model_copy(
        update={
            "backend_state_table_name": None
        }
    )

    with patch(
        "src.core.database.get_settings",
        return_value=invalid_settings,
    ):

        with pytest.raises(
            RuntimeError,
            match="Backend-state table is not configured",
        ):

            get_backend_table_name()


def test_missing_agent_table_name(settings):

    invalid_settings = settings.model_copy(
        update={
            "agent_state_table_name": None
        }
    )

    with patch(
        "src.core.database.get_settings",
        return_value=invalid_settings,
    ):

        with pytest.raises(
            RuntimeError,
            match="Agent-state table is not configured",
        ):

            get_agent_table_name()


def test_state_service_uses_dynamodb_client(settings, monkeypatch):
    from src.routes import state

    client = Mock()
    monkeypatch.setattr(state, "get_dynamodb_client", lambda: client)

    service = state.get_state_service(settings)

    assert service.repository.client is client
    assert service.repository.backend_table == settings.backend_state_table_name
    assert service.repository.agent_table == settings.agent_state_table_name

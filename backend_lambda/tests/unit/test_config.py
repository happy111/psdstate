
import pytest
from pydantic import ValidationError

from src.core.config import Settings, get_settings


@pytest.fixture(autouse=True)
def isolated_settings(monkeypatch):

    import os

    for key in list(os.environ):
        if key.upper().startswith("PSD_"):
            monkeypatch.delenv(key)

    get_settings.cache_clear()

    yield

    get_settings.cache_clear()


def test_default_settings():

    settings = Settings(_env_file=None)

    assert settings.app_name == "PSD Workflow API"
    assert settings.environment == "local"
    assert settings.auth_mode == "demo"


def test_local_demo_configuration():

    settings = Settings(
        _env_file=None,
        environment="local",
        auth_mode="demo",
    )

    assert settings.auth_mode == "demo"


def test_entra_configuration():

    settings = Settings(
        _env_file=None,
        environment="dev",
        auth_mode="entra",
    )

    assert settings.environment == "dev"
    assert settings.auth_mode == "entra"


def test_demo_not_allowed_in_production():

    with pytest.raises(
        ValidationError,
        match="Demo authentication is allowed",
    ):
        Settings(
            _env_file=None,
            environment="prod",
            auth_mode="demo",
        )


def test_invalid_environment():

    with pytest.raises(ValidationError):

        Settings(
            _env_file=None,
            environment="invalid",
        )


def test_aws_dynamodb_without_endpoint():

    settings = Settings(
        _env_file=None,
        environment="dev",
        auth_mode="entra",
        dynamodb_endpoint_url=None,
    )

    assert settings.dynamodb_endpoint_url is None


def test_local_dynamodb_endpoint():

    settings = Settings(
        _env_file=None,
        environment="local",
        dynamodb_endpoint_url="http://localhost:8000",
    )

    assert settings.dynamodb_endpoint_url == (
        "http://localhost:8000"
    )


def test_custom_endpoint_not_allowed_in_production():

    with pytest.raises(ValidationError):

        Settings(
            _env_file=None,
            environment="prod",
            auth_mode="entra",
            dynamodb_endpoint_url="http://localhost:8000",
        )


def test_environment_variable(monkeypatch):

    monkeypatch.setenv(
        "PSD_BACKEND_STATE_TABLE_NAME",
        "test-backend-state",
    )

    settings = Settings(_env_file=None)

    assert settings.backend_state_table_name == (
        "test-backend-state"
    )


def test_invalid_parallel_cap():

    with pytest.raises(ValidationError):

        Settings(
            _env_file=None,
            five_whys_parallel_cap=0,
        )


def test_invalid_turn_deadline():

    with pytest.raises(ValidationError):

        Settings(
            _env_file=None,
            turn_deadline_seconds=500,
        )


def test_settings_are_immutable():

    settings = Settings(_env_file=None)

    with pytest.raises(ValidationError):
        settings.environment = "prod"


def test_settings_cache(monkeypatch):

    monkeypatch.setattr(
        Settings,
        "model_config",
        {
            **Settings.model_config,
            "env_file": None,
        },
    )

    settings1 = get_settings()
    settings2 = get_settings()

    assert settings1 is settings2

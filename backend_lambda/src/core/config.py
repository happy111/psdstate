
from functools import lru_cache
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, model_validator
from pydantic_settings import (
    BaseSettings,
    SettingsConfigDict,
)

from pydantic import Field
BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):

    # Application configuration
    app_name: str = "PSD Workflow API"
    app_version: str = "0.1.0"
    default_demo_user: str = "demo-ipst"
    users_table_name: str | None = None
    agent_state_table_name: str | None = None
    dynamodb_endpoint_url: str | None = None

    environment: Literal[
        "local", "dev", "qa", "staging", "prod"
    ] = "local"
    # Authentication configuration
    auth_mode: Literal["demo", "entra"] = "demo"

    # Logging configuration
    log_level: Literal[
        "DEBUG",
        "INFO",
        "WARNING",
        "ERROR",
        "CRITICAL",
    ] = "INFO"

    # AWS configuration
    aws_region: str = "us-east-1"

    # DynamoDB configuration
    backend_state_table_name: str | None = None
    agent_state_table_name: str | None = None
    

    # S3 configuration
    s3_bucket_name: str | None = None
    kms_key_arn: str | None = None

    # AgentCore configuration
    behavior_gap_runtime_arn: str | None = None
    five_whys_runtime_arn: str | None = None
    red_team_runtime_arn: str | None = None

    # Workflow configuration
    five_whys_parallel_cap: int = Field(
        default=5, ge=1
    )




    aws_connect_timeout: int = Field(
        default=2,
        gt=0,
    )

    aws_read_timeout: int = Field(
        default=3,
        gt=0,
    )

    aws_total_max_attempts: int = Field(
        default=2,
        ge=1,
        le=3,
    )






    turn_deadline_seconds: int = Field(
        default=300, gt=0, le=300
    )

    review_deadline_seconds: int | None = Field(
        default=None, gt=0
    )

    stop_grace_seconds: int | None = Field(
        default=None, gt=0
    )

    # Upload configuration
    upload_max_size_bytes: int | None = Field(
        default=None, gt=0
    )

    upload_url_ttl_seconds: int = Field(
        default=300, gt=0
    )

    # AWS connection configuration
    aws_connect_timeout: int = Field(
        default=2, gt=0
    )

    aws_read_timeout: int = Field(
        default=3, gt=0
    )

    # Pydantic configuration
    model_config = SettingsConfigDict(
        env_prefix="PSD_",
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
        frozen=True,
    )

    @model_validator(mode="after")
    def validate_environment(self) -> Self:

        if (
            self.environment != "local"
            and self.auth_mode != "entra"
        ):
            raise ValueError(
                "Demo authentication is allowed "
                "only in the local environment."
            )

        if (
            self.environment != "local"
            and self.dynamodb_endpoint_url
        ):
            raise ValueError(
                "Custom DynamoDB endpoints are allowed "
                "only in the local environment."
            )

        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()

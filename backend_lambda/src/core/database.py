
from functools import lru_cache

import boto3

from botocore.client import BaseClient
from botocore.config import Config

from .config import get_settings
from .logger import get_logger


logger = get_logger(__name__)


@lru_cache(maxsize=1)
def get_dynamodb_client() -> BaseClient:

    settings = get_settings()

    config = Config(
        connect_timeout=settings.aws_connect_timeout,
        read_timeout=settings.aws_read_timeout,
        retries={
            "mode": "standard",
            "total_max_attempts": (
                settings.aws_total_max_attempts
            ),
        },
    )

    if settings.dynamodb_endpoint_url:

        client = boto3.client(
            "dynamodb",
            region_name=settings.aws_region,
            endpoint_url=settings.dynamodb_endpoint_url,
            aws_access_key_id="local",
            aws_secret_access_key="local",
            config=config,
        )

        logger.info(
            "Local DynamoDB client initialized"
        )

        return client

    client = boto3.client(
        "dynamodb",
        region_name=settings.aws_region,
        config=config,
    )

    logger.info(
        "AWS DynamoDB client initialized"
    )

    return client


def get_backend_table_name() -> str:

    settings = get_settings()

    if not settings.backend_state_table_name:

        raise RuntimeError(
            "Backend-state table is not configured"
        )

    return settings.backend_state_table_name


def get_agent_table_name() -> str:

    settings = get_settings()

    if not settings.agent_state_table_name:

        raise RuntimeError(
            "Agent-state table is not configured"
        )

    return settings.agent_state_table_name



def get_dynamodb():

    settings = get_settings()

    return boto3.resource(
        "dynamodb",
        region_name=settings.aws_region,
    )


def get_backend_state_table():

    table_name = get_backend_table_name()

    dynamodb = get_dynamodb()

    return dynamodb.Table(
        table_name
    )
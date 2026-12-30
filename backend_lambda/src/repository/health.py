from botocore.exceptions import BotoCoreError, ClientError

from ..core.database import (
    get_dynamodb_client,
    get_backend_table_name,
)
from ..core.logger import get_logger


logger = get_logger(__name__)


class HealthRepository:

    def check_dynamodb(self) -> bool:

        try:
            table_name = get_backend_table_name()

            client = get_dynamodb_client()

            client.get_item(
                TableName=table_name,
                Key={
                    "PK": {"S": "TEST#CONNECTION"},
                    "SK": {"S": "META"},
                },
                ConsistentRead=True,
                ProjectionExpression="PK",
            )

            logger.info(
                "DynamoDB health check successful"
            )

            return True

        except (
            BotoCoreError,
            ClientError,
            RuntimeError,
        ) as exc:

            logger.error(
                "DynamoDB health check failed",
                extra={
                    "error_type": type(exc).__name__,
                },
            )

            return False
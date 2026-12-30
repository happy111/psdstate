import logging

from boto3.dynamodb.types import (
    TypeDeserializer,
    TypeSerializer,
)
from botocore.exceptions import BotoCoreError, ClientError
from pydantic import ValidationError

from src.core.exceptions import FlowError
from src.schemas.space import SpaceRecord


logger = logging.getLogger(__name__)


class SpaceRepository:

    def __init__(self, client, table_name: str):

        self.client = client
        self.table_name = table_name
        self.deserializer = TypeDeserializer()
        self.serializer = TypeSerializer()

    def _parse_meta(self, item: dict) -> SpaceRecord | None:

        data = {
            key: self.deserializer.deserialize(value)
            for key, value in item.items()
        }

        pk = data.get("PK")

        if (
            not isinstance(pk, str)
            or not pk.startswith("SPACE#")
            or data.get("SK") != "META"
        ):
            return None

        if data.get("schema_version", 1) != 1:
            logger.warning(
                "Skipping unsupported space schema: %s", pk
            )
            return None

        data["space_id"] = pk.removeprefix("SPACE#")

        if not data["space_id"]:
            raise FlowError(503, "Invalid space metadata")

        return SpaceRecord.model_validate(data)

    # Module 11: Retrieve a particular space
    def get_meta(self, space_id: str) -> SpaceRecord | None:

        try:
            response = self.client.get_item(
                TableName=self.table_name,
                Key={
                    "PK": {"S": f"SPACE#{space_id}"},
                    "SK": {"S": "META"},
                },
                ConsistentRead=True,
            )

            item = response.get("Item")

            if item is None:
                return None

            space = self._parse_meta(item)

            if space is None or space.space_id != space_id:
                raise FlowError(503, "Invalid space metadata")

            return space

        except (ClientError, BotoCoreError) as exc:
            raise FlowError(
                503,
                "Space storage is unavailable",
            ) from exc

        except ValidationError as exc:
            raise FlowError(
                503,
                "Invalid space metadata",
            ) from exc

    # Module 9: List all space metadata
    def list_spaces(self) -> list[SpaceRecord]:

        spaces = []

        params = {
            "TableName": self.table_name,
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

        try:
            while True:

                response = self.client.scan(**params)

                for item in response.get("Items", []):

                    space = self._parse_meta(item)

                    if space is not None:
                        spaces.append(space)

                last_key = response.get("LastEvaluatedKey")

                if not last_key:
                    break

                params["ExclusiveStartKey"] = last_key

        except (ClientError, BotoCoreError) as exc:
            raise FlowError(
                503,
                "Space storage is unavailable",
            ) from exc

        except ValidationError as exc:
            raise FlowError(
                503,
                "Invalid space metadata",
            ) from exc

        return spaces

    def _put_action(self, item: dict) -> dict:

        return {
            "Put": {
                "TableName": self.table_name,
                "Item": {
                    key: self.serializer.serialize(value)
                    for key, value in item.items()
                },
                "ConditionExpression": "attribute_not_exists(#pk)",
                "ExpressionAttributeNames": {
                    "#pk": "PK",
                },
            }
        }

    # Module 10: Create a space
    def create_space(self, space: SpaceRecord) -> SpaceRecord:

        pk = f"SPACE#{space.space_id}"

        meta = {
            "PK": pk,
            "SK": "META",
            "schema_version": 1,
            **space.model_dump(
                mode="json",
                exclude={"space_id"},
            ),
        }

        actions = [self._put_action(meta)]

        for user_id in space.members:

            member = {
                "PK": pk,
                "SK": f"MEMBER#{user_id}",
                "user_id": user_id,
                "schema_version": 1,
            }

            actions.append(self._put_action(member))

        try:
            self.client.transact_write_items(
                TransactItems=actions,
                ClientRequestToken=space.space_id,
            )

        except ClientError as exc:

            code = exc.response["Error"]["Code"]

            reasons = exc.response.get(
                "CancellationReasons", []
            )

            if code == "ConditionalCheckFailedException" or (
                code == "TransactionCanceledException"
                and any(
                    reason.get("Code") == "ConditionalCheckFailed"
                    for reason in reasons
                )
            ):
                raise FlowError(
                    409,
                    "Space already exists",
                ) from exc

            raise FlowError(
                503,
                "Space storage is unavailable",
            ) from exc

        except BotoCoreError as exc:
            raise FlowError(
                503,
                "Space storage is unavailable",
            ) from exc

        return space
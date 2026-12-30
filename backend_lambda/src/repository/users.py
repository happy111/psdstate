from boto3.dynamodb.types import (
    TypeSerializer,
    TypeDeserializer,
)

from botocore.exceptions import (
    ClientError,
    BotoCoreError,
)

from src.core.exceptions import FlowError
from src.schemas.user import UserRecord


class UserRepository:

    def __init__(self, client, table_name: str):

        self.client = client
        self.table_name = table_name
        self.serializer = TypeSerializer()
        self.deserializer = TypeDeserializer()

    def create(self, user: UserRecord) -> UserRecord:

        item = {
            key: self.serializer.serialize(value)
            for key, value in user.model_dump(
                mode="json"
            ).items()
        }

        try:
            self.client.put_item(
                TableName=self.table_name,
                Item=item,
                ConditionExpression="attribute_not_exists(id)",
            )

        except ClientError as exc:

            if (
                exc.response["Error"]["Code"]
                == "ConditionalCheckFailedException"
            ):
                raise FlowError(
                    409,
                    "User already exists",
                ) from exc

            raise FlowError(
                503,
                "User storage is unavailable",
            ) from exc

        except BotoCoreError as exc:

            raise FlowError(
                503,
                "User storage is unavailable",
            ) from exc

        return user

    def list_users(self) -> list[UserRecord]:

        users = []

        params = {
            "TableName": self.table_name,
            "ConsistentRead": True,
        }

        try:

            while True:

                response = self.client.scan(**params)

                for item in response.get("Items", []):

                    data = {
                        key: self.deserializer.deserialize(value)
                        for key, value in item.items()
                    }

                    users.append(
                        UserRecord.model_validate(data)
                    )

                last_key = response.get(
                    "LastEvaluatedKey"
                )

                if not last_key:
                    break

                params["ExclusiveStartKey"] = last_key

        except (ClientError, BotoCoreError) as exc:

            raise FlowError(
                503,
                "User storage is unavailable",
            ) from exc

        return users
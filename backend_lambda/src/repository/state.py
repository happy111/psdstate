import logging
from concurrent.futures import ThreadPoolExecutor

from boto3.dynamodb.types import TypeDeserializer
from botocore.exceptions import BotoCoreError, ClientError

from src.core.exceptions import FlowError
from src.flow.snapshot import Record, SpaceSnapshot


logger = logging.getLogger(__name__)


class StateRepository:

    def __init__(
        self,
        client,
        backend_table: str,
        agent_table: str | None,
    ):

        self.client = client
        self.backend_table = backend_table
        self.agent_table = agent_table
        self.deserializer = TypeDeserializer()

    def query_all(
        self,
        table: str,
        pk: str,
    ) -> list[Record]:

        params = {
            "TableName": table,
            "KeyConditionExpression": "#pk = :pk",
            "ExpressionAttributeNames": {
                "#pk": "PK",
            },
            "ExpressionAttributeValues": {
                ":pk": {"S": pk},
            },
            "ConsistentRead": True,
        }

        records = []

        try:
            while True:

                response = self.client.query(**params)

                for item in response.get("Items", []):

                    record = {
                        key: self.deserializer.deserialize(value)
                        for key, value in item.items()
                    }

                    if (
                        record.get("PK") != pk
                        or not isinstance(record.get("SK"), str)
                    ):
                        raise FlowError(
                            503,
                            "Invalid workflow metadata",
                        )

                    if record.get("schema_version", 1) != 1:

                        logger.warning(
                            "Skipping unsupported workflow schema: %s",
                            record["SK"],
                        )

                        continue

                    records.append(record)

                last_key = response.get("LastEvaluatedKey")

                if not last_key:
                    return records

                params["ExclusiveStartKey"] = last_key

        except (ClientError, BotoCoreError) as exc:
            raise FlowError(
                503,
                "Workflow storage is unavailable",
            ) from exc

        except (ValueError, TypeError) as exc:
            raise FlowError(
                503,
                "Invalid workflow metadata",
            ) from exc

    def load_snapshot(
        self,
        space_id: str,
    ) -> SpaceSnapshot:

        pk = f"SPACE#{space_id}"

        # Local demo without agent-state table.
        if self.agent_table is None:

            return SpaceSnapshot(
                self.query_all(
                    self.backend_table,
                    pk,
                ),
                [],
                [],
                [],
            )

        # Retrieve all four partitions in parallel.
        with ThreadPoolExecutor(max_workers=4) as executor:

            backend = executor.submit(
                self.query_all,
                self.backend_table,
                pk,
            )

            bg = executor.submit(
                self.query_all,
                self.agent_table,
                f"{pk}#AGENT#behavior_gap",
            )

            fw = executor.submit(
                self.query_all,
                self.agent_table,
                f"{pk}#AGENT#five_whys",
            )

            rt = executor.submit(
                self.query_all,
                self.agent_table,
                f"{pk}#AGENT#red_team",
            )

            return SpaceSnapshot(
                backend=backend.result(),
                behavior_gap=bg.result(),
                five_whys=fw.result(),
                red_team=rt.result(),
            )
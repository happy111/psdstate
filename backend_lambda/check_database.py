from src.core.database import (
    get_dynamodb_client,
    get_backend_table_name,
)


def main():

    print("Step 1: Initializing DynamoDB client")

    client = get_dynamodb_client()

    table_name = get_backend_table_name()

    print(f"Step 2: Table name: {table_name}")

    print("Step 3: Sending request to AWS DynamoDB")

    try:

        response = client.get_item(
            TableName=table_name,
            Key={
                "PK": {"S": "TEST#CONNECTION"},
                "SK": {"S": "META"},
            },
            ConsistentRead=True,
        )

        status_code = response["ResponseMetadata"][
            "HTTPStatusCode"
        ]

        print(f"HTTP Status Code: {status_code}")

        print("DynamoDB connected successfully!")

        return 0

    except Exception as exc:

        print(f"Error type: {type(exc).__name__}")

        print(f"Error: {exc}")

        return 1


if __name__ == "__main__":
    raise SystemExit(main())
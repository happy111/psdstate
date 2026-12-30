from fastapi import FastAPI, HTTPException
from botocore.exceptions import BotoCoreError, ClientError

from src.core.database import get_backend_state_table


app = FastAPI()


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.get("/health/database")
def database_health():

    try:
        table = get_backend_state_table()

        table.load()

        return {
            "status": "connected",
            "table_name": table.name,
            "table_status": table.table_status,
        }

    except (BotoCoreError, ClientError) as exc:

        raise HTTPException(
            status_code=503,
            detail="DynamoDB connection failed",
        ) from exc
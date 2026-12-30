from fastapi import APIRouter, Depends, HTTPException
from botocore.exceptions import BotoCoreError, ClientError

from ..core.database import get_backend_state_table
from ..core.config import Settings, get_settings
from ..core.logger import get_logger

from ..repository.health import (
    HealthRepository,
)

from ..services.health import (
    HealthService,
)

from ..schemas.health import HealthResponse


logger = get_logger(__name__)


router = APIRouter(
    prefix="/api",
    tags=["Platform"],
)


def get_health_service(
    settings: Settings = Depends(get_settings),
) -> HealthService:

    return HealthService(
        settings=settings,
        repository=HealthRepository(),
    )


@router.get(
    "/health",
    response_model=HealthResponse,
)
def health(
    deep: bool = False,
    service: HealthService = Depends(
        get_health_service
    ),
) -> HealthResponse:

    if deep and service.settings.environment != "local":
        raise HTTPException(
            status_code=403,
            detail="Deep health is not enabled in this environment.",
        )

    return service.get_health(deep=deep)



@router.get("/health/database")
def database_health():

    try:

        logger.info("Checking backend state table")

        table = get_backend_state_table()

        table.load()

        return {
            "status": "connected",
            "table_name": table.name,
            "table_status": table.table_status,
        }

    except (BotoCoreError, ClientError, RuntimeError) as exc:

        logger.error(
            "DynamoDB health check failed",
            extra={"error_type": type(exc).__name__},
        )

        raise HTTPException(
            status_code=503,
            detail="DynamoDB connection failed",
        ) from exc
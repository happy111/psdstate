from typing import Annotated

from botocore.exceptions import BotoCoreError, ClientError
from fastapi import APIRouter, Depends

from src.core.config import Settings, get_settings
from src.core.database import get_dynamodb_client
from src.core.exceptions import FlowError

from src.repository.state import StateRepository

from src.routes.spaces import space_access

from src.schemas.state import StateResponse

from src.services.spaces import SpaceAccess
from src.services.state import StateService


router = APIRouter(tags=["Workflow State"])


def get_state_service(
    settings: Annotated[
        Settings,
        Depends(get_settings),
    ],
) -> StateService:

    if not settings.backend_state_table_name:

        raise FlowError(
            503,
            "Workflow storage is not configured",
        )

    if not settings.agent_state_table_name and not (
        settings.environment == "local"
        and settings.auth_mode == "demo"
    ):

        raise FlowError(
            503,
            "Agent state storage is not configured",
        )

    try:

        client = get_dynamodb_client()

    except (BotoCoreError, ClientError) as exc:

        raise FlowError(
            503,
            "Workflow storage is unavailable",
        ) from exc

    repository = StateRepository(
        client,
        settings.backend_state_table_name,
        settings.agent_state_table_name,
    )

    return StateService(repository)


@router.get(
    "/spaces/{space_id}/state",
    response_model=StateResponse,
)
def get_state(
    access: Annotated[
        SpaceAccess,
        Depends(space_access),
    ],
    service: Annotated[
        StateService,
        Depends(get_state_service),
    ],
) -> StateResponse:

    return service.get_state(access)
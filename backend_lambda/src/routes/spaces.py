from typing import Annotated
from uuid import UUID

from botocore.exceptions import BotoCoreError, ClientError
from fastapi import APIRouter, Depends, status

from src.core.config import Settings, get_settings
from src.core.database import get_dynamodb_client
from src.core.exceptions import FlowError
from src.core.identity import Principal, current_principal
from src.repository.spaces import SpaceRepository

from src.schemas.space import (
    SpaceCreate,
    SpaceRecord,
    SpacesResponse,
)

from src.services.spaces import (
    SpaceAccess,
    SpaceService,
)


router = APIRouter(
     prefix="/api",
    tags=["Spaces"],
)








def get_space_service(
    settings: Annotated[Settings, Depends(get_settings)],
) -> SpaceService:

    if not settings.backend_state_table_name:

        if (
            settings.environment == "local"
            and settings.auth_mode == "demo"
        ):
            return SpaceService(repository=None)

        raise FlowError(
            503,
            "Space storage is not configured",
        )

    try:
        client = get_dynamodb_client()

    except (ClientError, BotoCoreError) as exc:
        raise FlowError(
            503,
            "Space storage is unavailable",
        ) from exc

    repository = SpaceRepository(
        client,
        settings.backend_state_table_name,
    )

    show_all = (
        settings.environment == "local"
        and settings.auth_mode == "demo"
    )

    return SpaceService(
        repository=repository,
        show_all=show_all,
    )


# Module 11: Reusable space access dependency
def space_access(
    space_id: UUID,
    who: Annotated[
        Principal,
        Depends(current_principal),
    ],
    service: Annotated[
        SpaceService,
        Depends(get_space_service),
    ],
) -> SpaceAccess:

    return service.require_access(
        str(space_id),
        who,
    )

local_router = APIRouter(tags=["Spaces"])


@local_router.get(
    "/spaces/{space_id}/access-check",
    summary="Check space access",
    description="Retrieve a space by ID and verify user access.",
)
def access_check(
    access: Annotated[
        SpaceAccess,
        Depends(space_access),
    ],
):

    return access.meta




# Module 9
@router.get(
    "/spaces",
    response_model=SpacesResponse,
)
def list_spaces(
    who: Annotated[
        Principal,
        Depends(current_principal),
    ],
    service: Annotated[
        SpaceService,
        Depends(get_space_service),
    ],
) -> SpacesResponse:

    return service.list_spaces(who)


# Module 10
@router.post(
    "/spaces",
    response_model=SpaceRecord,
    status_code=status.HTTP_201_CREATED,
)
def create_space(
    payload: SpaceCreate,
    who: Annotated[
        Principal,
        Depends(current_principal),
    ],
    service: Annotated[
        SpaceService,
        Depends(get_space_service),
    ],
) -> SpaceRecord:

    return service.create_space(payload, who)
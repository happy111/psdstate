from typing import Annotated

from botocore.exceptions import BotoCoreError, ClientError
from fastapi import APIRouter, Depends, status

from src.core.config import Settings, get_settings
from src.core.database import get_dynamodb_client
from src.core.exceptions import FlowError
from src.core.identity import (
    Principal,
    current_principal,
    require_local_directory_admin,
)
from src.repository.users import UserRepository
from src.schemas.user import (
    DemoUsersResponse,
    UserCreate,
    UserRecord,
    UserView,
    UsersResponse,
)
from src.services import users
from src.services.users import UserService


router = APIRouter(
    prefix="/api",
    tags=["Users"],
)


def get_user_service(
    settings: Annotated[
        Settings,
        Depends(get_settings),
    ],
) -> UserService:

    if not settings.users_table_name:
        raise FlowError(
            503,
            "User storage is not configured",
        )

    try:
        client = get_dynamodb_client()

    except (ClientError, BotoCoreError) as exc:
        raise FlowError(
            503,
            "User storage is unavailable",
        ) from exc

    repository = UserRepository(
        client=client,
        table_name=settings.users_table_name,
    )

    return UserService(repository)


@router.get(
    "/me",
    response_model=UserView,
    responses={401: {}, 403: {}},
)
def get_me(
    who: Annotated[
        Principal,
        Depends(current_principal),
    ],
) -> UserView:

    return users.get_me(who)


@router.get(
    "/demo-users",
    response_model=DemoUsersResponse,
    responses={404: {}},
)
def get_demo_users(
    settings: Annotated[
        Settings,
        Depends(get_settings),
    ],
) -> DemoUsersResponse:

    return users.get_demo_users(settings)


@router.post(
    "/users",
    response_model=UserRecord,
    status_code=status.HTTP_201_CREATED,
    dependencies=[
        Depends(require_local_directory_admin)
    ],
)
def create_user(
    payload: UserCreate,
    service: Annotated[
        UserService,
        Depends(get_user_service),
    ],
) -> UserRecord:

    return service.create_user(payload)


@router.get(
    "/users",
    response_model=UsersResponse,
    dependencies=[
        Depends(require_local_directory_admin)
    ],
)
def list_users(
    service: Annotated[
        UserService,
        Depends(get_user_service),
    ],
) -> UsersResponse:

    return service.list_users()
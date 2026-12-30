from src.core.config import Settings
from src.core.exceptions import FlowError

from src.core.identity import (
    DEMO_USERS,
    ROLE_LABELS,
    Principal,
)

from src.schemas.user import (
    DemoUsersResponse,
    UserView,
)


def get_me(who: Principal) -> UserView:

    parts = who.name.split()

    if len(parts) == 1:
        initials = parts[0][0]
    else:
        initials = parts[0][0] + parts[-1][0]

    return UserView(
        id=who.id,
        name=who.name,
        initials=initials.upper(),
        role=who.role,
        role_label=ROLE_LABELS[who.role],
    )


def get_demo_users(
    settings: Settings,
) -> DemoUsersResponse:

    if (
        settings.auth_mode != "demo"
        or settings.environment != "local"
    ):
        raise FlowError(
            404,
            "Demo users are not available",
        )

    return DemoUsersResponse(
        users=[
            get_me(user)
            for user in DEMO_USERS
        ],
        note="Demo identities are for local development only.",
    )




from datetime import UTC, datetime
from uuid import uuid4

from src.repository.users import UserRepository

from src.schemas.user import (
    UserCreate,
    UserRecord,
    UsersResponse,
)


class UserService:

    def __init__(self, repository: UserRepository):

        self.repository = repository

    def create_user(
        self,
        payload: UserCreate,
    ) -> UserRecord:

        user = UserRecord(
            id=str(uuid4()),
            name=payload.name,
            role=payload.role,
            created_at=datetime.now(UTC),
        )

        return self.repository.create(user)

    def list_users(self) -> UsersResponse:

        users = self.repository.list_users()

        return UsersResponse(
            users=users,
        )
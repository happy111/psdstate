from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import uuid4

from src.core.exceptions import FlowError
from src.core.identity import DEMO_USERS, Principal
from src.repository.spaces import SpaceRepository

from src.schemas.space import (
    SpaceCreate,
    SpaceRecord,
    SpacesResponse,
)


@dataclass(frozen=True)
class SpaceAccess:

    meta: SpaceRecord
    who: Principal


def can_access_space(
    space: SpaceRecord,
    who: Principal,
    *,
    show_all: bool = False,
) -> bool:

    return show_all or who.id in space.members


class SpaceService:

    def __init__(
        self,
        repository: SpaceRepository | None,
        show_all: bool = False,
    ):
        self.repository = repository
        self.show_all = show_all

    # Module 9: List spaces
    def list_spaces(self, who: Principal) -> SpacesResponse:

        if self.repository is None:
            return SpacesResponse(spaces=[])

        spaces = self.repository.list_spaces()

        spaces = [
            space
            for space in spaces
            if can_access_space(
                space,
                who,
                show_all=self.show_all,
            )
        ]

        spaces.sort(
            key=lambda space: space.created_at,
            reverse=True,
        )

        return SpacesResponse(spaces=spaces)

    # Module 11: Check space access
    def require_access(
        self,
        space_id: str,
        who: Principal,
    ) -> SpaceAccess:

        if self.repository is None:
            raise FlowError(
                503,
                "Space storage is not configured",
            )

        space = self.repository.get_meta(space_id)

        if space is None:
            raise FlowError(
                404,
                "No space with that id",
            )

        if not can_access_space(
            space,
            who,
            show_all=self.show_all,
        ):
            raise FlowError(
                403,
                "You are not a member of this space",
            )

        return SpaceAccess(
            meta=space,
            who=who,
        )

    # Module 10: Create space
    def create_space(
        self,
        payload: SpaceCreate,
        who: Principal,
    ) -> SpaceRecord:

        if who.role != "ipst":
            raise FlowError(
                403,
                "Only the Strategy owner can create a space.",
            )

        if self.repository is None:
            raise FlowError(
                503,
                "Space storage is not configured",
            )

        members = [who.id]

        if self.show_all:
            members = list(
                dict.fromkeys(
                    [who.id] + [user.id for user in DEMO_USERS]
                )
            )

        space = SpaceRecord(
            space_id=str(uuid4()),
            name=payload.name,
            brand=payload.brand,
            created_at=datetime.now(UTC),
            created_by=who.id,
            members=members,
        )

        return self.repository.create_space(space)
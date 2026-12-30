import json

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Annotated, Any

from fastapi import Depends, Request

from src.core.config import Settings, get_settings
from src.core.exceptions import FlowError
from src.schemas.user import Role


ROLE_LABELS: dict[Role, str] = {
    "ipst": "Strategy owner",
    "insights": "Insights lead",
    "functional": "Functional strategy owner",
}


@dataclass(frozen=True)
class Principal:

    id: str
    name: str
    role: Role


# Local demo users
DEMO_USERS: tuple[Principal, ...] = (
    Principal(
        "demo-ipst",
        "Demo Strategy",
        "ipst",
    ),
    Principal(
        "demo-insights",
        "Demo Insights",
        "insights",
    ),
    Principal(
        "demo-functional",
        "Demo Functional",
        "functional",
    ),
)


def demo_principal(
    user_id: str | None,
) -> Principal:

    for user in DEMO_USERS:

        if user.id == user_id:
            return user

    raise FlowError(
        401,
        "Invalid or missing demo user",
    )


def parse_roles(value: Any) -> set[str]:

    if isinstance(value, str):

        value = value.strip()

        if value.startswith("[") and value.endswith("]"):

            try:
                value = json.loads(value)

            except json.JSONDecodeError:
                value = value[1:-1].replace(",", " ").split()

        elif "[" in value or "]" in value:

            return set()

        else:

            value = [value]

    if not isinstance(value, list) or not all(
        isinstance(role, str) for role in value
    ):
        return set()

    return {
        role.strip()
        for role in value
        if role.strip()
    }


def principal_from_claims(
    claims: Mapping[str, Any],
) -> Principal:

    oid = claims.get("oid")
    name = claims.get("name")

    if not isinstance(oid, str) or not oid.strip():

        raise FlowError(
            401,
            "User identity is missing",
        )

    if not isinstance(name, str) or not name.strip():

        raise FlowError(
            401,
            "User display name is missing",
        )

    roles = parse_roles(
        claims.get("roles")
    )

    allowed_roles = [
        role
        for role in ROLE_LABELS
        if role in roles
    ]

    if not allowed_roles:

        raise FlowError(
            403,
            "You do not have access to the PSD pilot",
        )

    if len(allowed_roles) != 1:

        raise FlowError(
            403,
            "Multiple PSD roles are not supported yet",
        )

    return Principal(
        id=oid.strip(),
        name=name.strip(),
        role=allowed_roles[0],
    )


def gateway_claims(
    request: Request,
) -> Mapping[str, Any]:

    claims: Any = request.scope.get("aws.event")

    for key in (
        "requestContext",
        "authorizer",
        "jwt",
        "claims",
    ):

        if not isinstance(claims, Mapping):

            raise FlowError(
                401,
                "Authentication required",
            )

        claims = claims.get(key)

    if not isinstance(claims, Mapping) or not claims:

        raise FlowError(
            401,
            "Authentication required",
        )

    return claims

def current_principal(
    request: Request,
    settings: Annotated[
        Settings,
        Depends(get_settings),
    ],
) -> Principal:

    # Local demo authentication
    if settings.auth_mode == "demo":

        if settings.environment != "local":
            raise FlowError(
                403,
                "Demo authentication is local only",
            )

        user_id = request.headers.get(
            "X-Demo-User",
            settings.default_demo_user,
        )

        return demo_principal(user_id)

    # Microsoft Entra authentication
    if settings.auth_mode == "entra":

        claims = gateway_claims(request)

        return principal_from_claims(claims)

    raise FlowError(
        403,
        "Authentication mode is not supported",
    )

def require_local_directory_admin(
    who: Annotated[
        Principal,
        Depends(current_principal),
    ],
    settings: Annotated[
        Settings,
        Depends(get_settings),
    ],
) -> Principal:

    if (
        settings.auth_mode != "demo"
        or settings.environment != "local"
    ):

        raise FlowError(
            404,
            "Local user directory is not available",
        )

    if who.role != "ipst":

        raise FlowError(
            403,
            "Only the demo Strategy owner can manage users",
        )

    return who
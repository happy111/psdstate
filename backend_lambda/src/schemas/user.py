from typing import Literal

from pydantic import BaseModel

from datetime import datetime
from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    StringConstraints,
)




Role = Literal[
    "ipst",
    "insights",
    "functional",
]


class UserView(BaseModel):
    id: str
    name: str
    initials: str
    role: Role
    role_label: str


class DemoUsersResponse(BaseModel):
    users: list[UserView]
    note: str





class UserCreate(BaseModel):

    model_config = ConfigDict(extra="forbid")

    name: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            min_length=1,
            max_length=100,
        ),
    ]

    role: Role


class UserRecord(UserCreate):

    id: str
    created_at: datetime


class UsersResponse(BaseModel):

    users: list[UserRecord]
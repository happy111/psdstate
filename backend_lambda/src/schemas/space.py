from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
)
from typing import Annotated


SpaceText = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=200,
    ),
]

class SpaceCreate(BaseModel):

    model_config = ConfigDict(extra="forbid")

    name: SpaceText
    brand: SpaceText

class SpaceRecord(BaseModel):

    space_id: str
    name: str
    brand: str
    created_at: AwareDatetime
    created_by: str
    members: list[str] = Field(default_factory=list)


class SpacesResponse(BaseModel):

    spaces: list[SpaceRecord]
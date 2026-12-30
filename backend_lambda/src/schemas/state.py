from typing import Literal

from pydantic import AwareDatetime, BaseModel, Field

from src.schemas.space import SpaceRecord
from src.schemas.user import Role, UserView


StepStatus = Literal[
    "waiting",
    "ready",
    "in_progress",
    "at_gate",
    "released",
    "stale",
]


class Progress(BaseModel):

    released: int
    total: int


class Actor(BaseModel):

    user_id: str
    user_name: str
    role: Role


class TextView(BaseModel):

    text: str
    saved_at: AwareDatetime
    by: Actor


class ReleaseView(BaseModel):

    release_id: str
    at: AwareDatetime


class DecisionView(BaseModel):

    decision_id: str
    decision: str
    at: AwareDatetime


class JobView(BaseModel):

    job_id: str
    status: str


class RunningView(BaseModel):

    agent: str
    step: str
    gap_id: str | None = None
    phase: str | None = None
    started_at: AwareDatetime
    deadline: AwareDatetime
    started_by_role: Role


class StepView(BaseModel):

    key: str
    label: str
    name: str
    component: str
    kind: str | None

    owner: Role | None
    owner_label: str | None = None

    agent: str | None = None
    agent_name: str | None = None

    decider: Role | None = None
    decider_label: str | None = None

    gate: str | None = None
    rationale: str | None = None

    status: StepStatus

    waiting_on: list[str] = Field(default_factory=list)
    stale_because: list[str] = Field(default_factory=list)

    released_at: AwareDatetime | None = None

    running: bool = False
    later: bool = False

    requires: list[str] = Field(default_factory=list)
    unlocks: list[str] = Field(default_factory=list)

    can_act: bool = False
    can_decide: bool = False

    gate_id: str | None = None
    latest_draft_id: str | None = None

    job: JobView | None = None
    decision: DecisionView | None = None
    review_status: str | None = None

    release: ReleaseView | None = None
    text: TextView | None = None


class ComponentView(BaseModel):

    id: str
    number: int
    name: str
    workflow: str

    owner: Role | None = None
    owner_label: str | None = None

    agents: list[str]
    steps: list[str]
    status: StepStatus

    later: bool = False
    soft: bool = False


class TaskView(BaseModel):

    kind: str
    step: str
    title: str
    role: Role
    role_label: str
    component: str
    mine: bool


class StateResponse(BaseModel):

    space: SpaceRecord
    me: UserView

    progress: Progress

    components: list[ComponentView]
    steps: list[StepView]
    tasks: list[TaskView]

    my_task_count: int
    next: str

    biases: list[str]
    running: list[RunningView]
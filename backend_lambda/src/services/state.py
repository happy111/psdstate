from datetime import datetime

from pydantic import AwareDatetime, TypeAdapter, ValidationError

from src.core.exceptions import FlowError
from src.core.identity import ROLE_LABELS

from src.flow.definitions import AGENT_NAMES, BIASES, STEPS
from src.flow.snapshot import Record, SpaceSnapshot

from src.repository.state import StateRepository

from src.schemas.state import (
    ComponentView,
    DecisionView,
    JobView,
    Progress,
    ReleaseView,
    RunningView,
    StateResponse,
    StepView,
    TaskView,
    TextView,
)

from src.services.spaces import SpaceAccess
from src.services.users import get_me


TIME = TypeAdapter(AwareDatetime)


def timestamp(
    record: Record,
    field: str = "at",
) -> datetime:

    return TIME.validate_python(record[field])


def latest(
    records: list[Record],
    field: str = "at",
) -> Record | None:

    return max(
        records,
        key=lambda record: (
            timestamp(record, field),
            record["SK"],
        ),
        default=None,
    )


def step_records(
    records: list[Record],
    prefix: str,
    step: str,
) -> list[Record]:

    return [
        row
        for row in records
        if row["SK"].startswith(prefix)
        and row.get("step") == step
    ]


def running_jobs(
    snapshot: SpaceSnapshot,
) -> list[RunningView]:

    running = []

    partitions = (
        (
            "behavior_gap",
            "gaps",
            snapshot.behavior_gap,
        ),
        (
            "five_whys",
            "whys",
            snapshot.five_whys,
        ),
        (
            "red_team",
            None,
            snapshot.red_team,
        ),
    )

    for agent, default_step, records in partitions:

        jobs = {
            row["SK"].removeprefix("JOB#"): row
            for row in records
            if row["SK"].startswith("JOB#")
        }

        heads = {
            row.get("job_id"): row
            for row in records
            if row["SK"].startswith("TURN#")
            and row["SK"].endswith("#HEAD")
        }

        seen = set()

        for lock in records:

            sk = lock["SK"]

            if (
                not sk.startswith("ACTIVE#")
                or sk.startswith("ACTIVE#session#")
            ):
                continue

            job_id = lock.get("job_id")
            job = jobs.get(job_id)

            if (
                job is None
                or job.get("status") != "running"
                or job_id in seen
            ):
                continue

            seen.add(job_id)

            step = job.get("step") or default_step

            if step not in {"gaps", "whys"}:
                raise FlowError(
                    503,
                    "Invalid workflow metadata",
                )

            head = heads.get(job_id, {})

            gap_id = (
                job.get("gap_id")
                or lock.get("gap_id")
            )

            if not gap_id and sk.startswith("ACTIVE#whys#"):
                gap_id = sk.removeprefix("ACTIVE#whys#")

            running.append(
                RunningView(
                    agent=agent,
                    step=step,
                    gap_id=gap_id,
                    phase=head.get("phase") or job.get("phase"),
                    started_at=job["started_at"],
                    deadline=job["deadline"],
                    started_by_role=job["started_by_role"],
                )
            )

    return sorted(
        running,
        key=lambda row: (
            row.started_at,
            row.agent,
            row.gap_id or "",
        ),
    )


def build_state(
    access: SpaceAccess,
    snapshot: SpaceSnapshot,
) -> StateResponse:

    who = access.who

    running = running_jobs(snapshot)

    releases = {
        definition.key: latest(
            step_records(
                snapshot.backend,
                "RELEASE#",
                definition.key,
            )
        )
        for definition in STEPS
        if not definition.later
    }

    steps = []
    statuses = {}
    tasks = []

    for definition in STEPS:

        key = definition.key

        component = (
            "later" if definition.later else "pilot"
        )

        view = StepView(
            key=key,
            label=key.upper(),
            name=definition.name,
            component=component,
            kind=definition.kind,
            owner=definition.owner,
            owner_label=ROLE_LABELS.get(definition.owner),
            agent=definition.agent,
            agent_name=AGENT_NAMES.get(definition.agent),
            decider=definition.decider,
            decider_label=ROLE_LABELS.get(definition.decider),
            gate=definition.gate,
            status="waiting",
            later=definition.later,
            requires=list(definition.requires),
            unlocks=[
                d.key
                for d in STEPS
                if key in d.requires
            ],
        )

        if not definition.later:

            release = releases[key]

            decision = latest(
                step_records(
                    snapshot.backend,
                    "DECISION#",
                    key,
                )
            )

            block = latest(
                step_records(
                    snapshot.backend,
                    "BLOCK#",
                    key,
                ),
                "saved_at",
            )

            recheck = latest(
                step_records(
                    snapshot.backend,
                    "RECHECK#",
                    key,
                )
            )

            agent_rows = (
                getattr(snapshot, definition.agent, [])
                if definition.agent
                else []
            )

            revision = latest(
                [
                    row
                    for row in agent_rows
                    if row["SK"].startswith("REV#")
                ],
                "created_at",
            )

            job = latest(
                [
                    row
                    for row in agent_rows
                    if row["SK"].startswith("JOB#")
                ],
                "started_at",
            )

            if release:

                view.release = ReleaseView.model_validate(
                    release
                )

                view.released_at = view.release.at

            if decision:

                view.decision = DecisionView.model_validate(
                    decision
                )

            if block:

                view.text = TextView.model_validate(block)

            if revision:

                view.latest_draft_id = revision["revision_id"]

                review = latest(
                    [
                        row
                        for row in snapshot.red_team
                        if row["SK"].startswith("REVIEW#")
                        and row.get("revision_id")
                        == view.latest_draft_id
                    ],
                    "started_at",
                )

                if review:
                    view.review_status = review["status"]

            if job:
                view.job = JobView.model_validate(job)

            view.running = any(
                entry.step == key
                and entry.agent != "red_team"
                for entry in running
            )

            view.waiting_on = [
                req
                for req in definition.requires
                if statuses[req] != "released"
            ]

            if release and definition.gate:

                view.stale_because = [
                    req
                    for req in definition.requires
                    if releases[req]
                    and timestamp(releases[req])
                    > timestamp(release)
                ]

            rechecked = bool(
                view.stale_because
                and recheck
                and all(
                    timestamp(recheck)
                    >= timestamp(releases[req])
                    for req in view.stale_because
                )
            )

            newer_work = bool(
                (
                    release
                    and revision
                    and timestamp(revision, "created_at")
                    > timestamp(release)
                )
                or (
                    release
                    and block
                    and timestamp(block, "saved_at")
                    > timestamp(release)
                )
            )

            # Calculate the status.

            if view.stale_because and not rechecked:

                view.status = "stale"

            elif (
                release
                and not rechecked
                and not newer_work
                and not view.running
            ):

                view.status = "released"

            elif view.waiting_on:

                view.status = "waiting"

            elif view.running:

                view.status = "in_progress"

            elif key == "gaps" and revision:

                # Provisional gate identifier.
                gate_id = f"gaps:{view.latest_draft_id}"

                if rechecked:
                    gate_id += f":{recheck['recheck_id']}"

                decided = (
                    decision
                    and decision.get("gate_id") == gate_id
                )

                view.status = (
                    "in_progress" if decided else "at_gate"
                )

                view.gate_id = (
                    None if decided else gate_id
                )

            elif key == "branch":

                view.status = "ready"

                view.gate_id = (
                    f"branch:{releases['whys']['release_id']}"
                )

                if rechecked:

                    view.status = "at_gate"

                    view.gate_id += (
                        f":{recheck['recheck_id']}"
                    )

            elif block or revision:

                view.status = "in_progress"

            else:

                view.status = "ready"

            # Calculate role-based action permissions.

            view.can_act = (
                who.role == definition.owner
                and not view.running
                and (
                    definition.kind != "choice"
                    or view.status == "stale"
                )
                and (
                    view.status in {
                        "ready",
                        "in_progress",
                        "stale",
                    }
                    or (
                        key == "sog"
                        and view.status == "released"
                    )
                )
                and not view.waiting_on
            )

            view.can_decide = (
                who.role == definition.decider
                and view.gate_id is not None
                and view.status in {"at_gate", "ready"}
                and not view.running
            )

            # Calculate tasks.

            if (
                view.gate_id
                and view.status in {"at_gate", "ready"}
            ):

                task_role = definition.decider
                kind = "decide"

            elif (
                view.status in {
                    "ready",
                    "in_progress",
                    "stale",
                }
                and not view.running
                and not view.waiting_on
                and (
                    definition.kind != "choice"
                    or view.status == "stale"
                )
            ):

                task_role = definition.owner
                kind = "act"

            else:

                task_role = None
                kind = "act"

            if task_role:

                tasks.append(
                    TaskView(
                        kind=kind,
                        step=key,
                        title=(
                            f"{'Decide' if kind == 'decide' else 'Work on'}: "
                            f"{view.name}"
                        ),
                        role=task_role,
                        role_label=ROLE_LABELS[task_role],
                        component=component,
                        mine=who.role == task_role,
                    )
                )

        statuses[key] = view.status
        steps.append(view)

    # Calculate component status.

    pilot = [
        step for step in steps
        if not step.later
    ]

    later = [
        step for step in steps
        if step.later
    ]

    pilot_status = (
        "released"
        if all(
            step.status == "released"
            for step in pilot
        )
        else next(
            step.status
            for step in pilot
            if step.status != "released"
        )
    )

    components = [
        ComponentView(
            id="pilot",
            number=1,
            name="Pilot",
            workflow="pilot",
            agents=[
                "behavior_gap",
                "five_whys",
                "red_team",
            ],
            steps=[step.key for step in pilot],
            status=pilot_status,
        ),
        ComponentView(
            id="later",
            number=2,
            name="Later phase",
            workflow="later",
            agents=[],
            steps=[step.key for step in later],
            status="waiting",
            later=True,
        ),
    ]

    mine = [
        task
        for task in tasks
        if task.mine
    ]

    return StateResponse(
        space=access.meta,
        me=get_me(who),
        progress=Progress(
            released=sum(
                step.status == "released"
                for step in steps
            ),
            total=len(steps),
        ),
        components=components,
        steps=steps,
        tasks=tasks,
        next=(
            (mine or tasks)[0].title
            if tasks
            else "No active tasks"
        ),
        my_task_count=len(mine),
        biases=list(BIASES),
        running=running,
    )


class StateService:

    def __init__(
        self,
        repository: StateRepository,
    ):

        self.repository = repository

    def get_state(
        self,
        access: SpaceAccess,
    ) -> StateResponse:

        snapshot = self.repository.load_snapshot(
            access.meta.space_id
        )

        try:

            return build_state(
                access,
                snapshot,
            )

        except (
            ValidationError,
            KeyError,
            TypeError,
            ValueError,
        ) as exc:

            raise FlowError(
                503,
                "Invalid workflow metadata",
            ) from exc
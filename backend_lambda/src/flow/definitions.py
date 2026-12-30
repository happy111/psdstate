from dataclasses import dataclass

from src.schemas.user import Role


@dataclass(frozen=True)
class StepDefinition:

    key: str
    name: str
    kind: str | None = None
    owner: Role | None = None
    requires: tuple[str, ...] = ()
    agent: str | None = None
    decider: Role | None = None
    gate: str | None = None
    later: bool = False


STEPS = (
    StepDefinition("lsa", "LSA", later=True),

    StepDefinition("amb", "AMB", later=True),

    StepDefinition(
        "sog",
        "Sources of growth",
        "human",
        "ipst",
    ),

    StepDefinition(
        "gaps",
        "Behavior gaps",
        "agent",
        "insights",
        ("sog",),
        "behavior_gap",
        "insights",
        "SME review",
    ),

    StepDefinition(
        "whys",
        "Causal branches (5 Whys)",
        "agent",
        "insights",
        ("gaps",),
        "five_whys",
    ),

    StepDefinition(
        "branch",
        "Branch and bias",
        "choice",
        "ipst",
        ("whys",),
        decider="ipst",
        gate="Branch selection",
    ),

    StepDefinition("insight", "Insight", later=True),
    StepDefinition("bt", "BT", later=True),
    StepDefinition("mob", "MOB", later=True),
    StepDefinition("pfs", "PFS", later=True),
    StepDefinition("met", "MET", later=True),
)


AGENT_NAMES = {
    "behavior_gap": "Behavior Gap Agent",
    "five_whys": "5 Whys Agent",
    "red_team": "Red Team",
}


# Populate from the official approved bias taxonomy.
BIASES: tuple[str, ...] = ()
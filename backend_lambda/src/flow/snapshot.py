from dataclasses import dataclass
from typing import Any


Record = dict[str, Any]


@dataclass(frozen=True)
class SpaceSnapshot:

    backend: list[Record]
    behavior_gap: list[Record]
    five_whys: list[Record]
    red_team: list[Record]
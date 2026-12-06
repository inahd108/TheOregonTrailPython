"""The game state: plain dataclasses that can be saved to and loaded from JSON."""

from __future__ import annotations

import datetime as dt
from dataclasses import asdict, dataclass, field

ITEM_IDS = ("oxen", "food", "clothing", "ammo", "medicine", "wheel", "axle", "tongue")
SPARE_PARTS = ("wheel", "axle", "tongue")

PACES = ("steady", "strenuous", "grueling")
RATIONS = ("full", "light", "scant")

WAGON_CAPACITY = 2000  # lb


@dataclass
class Person:
    name: str
    health: int = 100
    alive: bool = True
    illness: str | None = None    # id from illnesses.json
    illness_days: int = 0
    treated: bool = False          # a medicine kit was used on this illness
    cause_of_death: str | None = None
    death_date: str | None = None
    death_place: str | None = None
    epitaph: str | None = None


@dataclass
class Inventory:
    cash: int = 0        # cents
    oxen: int = 0
    food: int = 0        # lb
    clothing: int = 0    # sets
    ammo: int = 0        # cartridges
    medicine: int = 0    # kits
    wheel: int = 0
    axle: int = 0
    tongue: int = 0

    def get(self, item: str) -> int:
        return getattr(self, item)

    def set(self, item: str, value: int) -> None:
        setattr(self, item, max(0, int(value)))

    def add(self, item: str, amount: int) -> int:
        """Add (or remove, if negative) and return the amount that actually changed."""
        before = self.get(item)
        self.set(item, before + amount)
        return self.get(item) - before


@dataclass
class Weather:
    temp: int = 65       # degrees Fahrenheit
    label: str = "Fair"
    precip: str = "none"  # none, rain, heavy, snow


@dataclass
class GameState:
    background: str
    party: list[Person]
    inventory: Inventory
    date: dt.date
    start_date: dt.date
    location: str                 # id of the last landmark reached
    pace: str = "steady"
    rations: str = "full"
    weather: Weather = field(default_factory=Weather)

    # Where we are heading. None while waiting at a landmark.
    next_stop: str | None = None
    edge_index: int = 0           # which of location's edges we are on
    edge_progress: float = 0.0    # miles along the current edge
    total_miles: float = 0.0

    at_landmark: bool = True      # stopped at `location`, not yet departed
    path: list[str] = field(default_factory=list)  # landmarks reached, in order
    roads: list[int] = field(default_factory=list)  # which road was taken from each landmark in path

    wetness: float = 0.0          # recent rain, raises rivers
    lame_oxen: list[int] = field(default_factory=list)  # days left for each lame ox
    delay_days: int = 0
    delay_reason: str = ""
    event_cooldown: int = 0
    hunts: dict[str, int] = field(default_factory=dict)  # hunts per stretch of trail
    food_warning: int = 0  # 0 none, 1 running low, 2 out of food
    stranded_days: int = 0
    days_on_trail: int = 0

    finished: bool = False        # reached the goal
    game_over: str | None = None  # why the game ended badly

    @property
    def leader(self) -> Person:
        return self.party[0]

    @property
    def alive(self) -> list[Person]:
        return [p for p in self.party if p.alive]

    @property
    def working_oxen(self) -> int:
        return max(0, self.inventory.oxen - len(self.lame_oxen))

    @property
    def over(self) -> bool:
        return self.finished or self.game_over is not None

    # ------------------------------------------------------------- persistence

    def to_dict(self) -> dict:
        d = asdict(self)
        d["date"] = self.date.isoformat()
        d["start_date"] = self.start_date.isoformat()
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "GameState":
        d = dict(d)
        d["party"] = [Person(**p) for p in d["party"]]
        d["inventory"] = Inventory(**d["inventory"])
        d["weather"] = Weather(**d["weather"])
        d["date"] = dt.date.fromisoformat(d["date"])
        d["start_date"] = dt.date.fromisoformat(d["start_date"])
        return cls(**d)

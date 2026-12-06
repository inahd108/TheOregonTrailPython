"""Load the game's content (route, items, events...) from the JSON files in ``data/``.

Everything a designer might want to tune lives in those files. This module turns
them into small, read-only Python objects so the rest of the code never touches
raw dictionaries.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache
from importlib import resources
from typing import Any


def _load(name: str) -> Any:
    text = resources.files("prairie_schooner").joinpath("data", name).read_text(encoding="utf-8")
    return json.loads(text)


# --------------------------------------------------------------------------- items


@dataclass(frozen=True)
class Item:
    id: str
    name: str
    unit: str          # how the store sells it, e.g. "yoke (2 oxen)"
    per_unit: int      # how many of the inventory unit one store unit gives
    price: int         # cents per store unit, before the store's price level
    weight: float      # lb per store unit
    advice: str

    @property
    def weight_each(self) -> float:
        """Weight of one inventory unit (one ox, one lb of food, one cartridge...)."""
        return self.weight / self.per_unit


@lru_cache(maxsize=None)
def items() -> dict[str, Item]:
    return {d["id"]: Item(**d) for d in _load("items.json")}


# --------------------------------------------------------------------- backgrounds


@dataclass(frozen=True)
class Background:
    id: str
    name: str
    cash: int                      # dollars
    perk: str
    multiplier: float
    store_discount: float = 0.0
    recovery_bonus: float = 0.0
    illness_damage_reduction: int = 0
    repair_chance: float = 0.3


@lru_cache(maxsize=None)
def backgrounds() -> dict[str, Background]:
    return {d["id"]: Background(**d) for d in _load("backgrounds.json")}


# ------------------------------------------------------------------------ illness


@dataclass(frozen=True)
class Illness:
    id: str
    name: str
    damage: int
    recovery: float
    min_days: int
    weights: dict[str, float] = field(default_factory=dict)
    injury: bool = False


@lru_cache(maxsize=None)
def illnesses() -> dict[str, Illness]:
    return {d["id"]: Illness(**d) for d in _load("illnesses.json")}


# ------------------------------------------------------------------------ animals


@dataclass(frozen=True)
class Animal:
    id: str
    name: str
    meat: int
    skill: float          # 1.0 = easy to hit, lower = harder
    regions: tuple[str, ...]
    weight: float         # how common it is
    dangerous: bool = False


@lru_cache(maxsize=None)
def animals() -> dict[str, Animal]:
    out = {}
    for d in _load("animals.json"):
        d = dict(d)
        d["regions"] = tuple(d["regions"])
        out[d["id"]] = Animal(**d)
    return out


# ------------------------------------------------------------------------- events


@dataclass(frozen=True)
class EventDef:
    id: str
    kind: str                 # "bad", "good" or "neutral"
    chance: float             # base chance per day
    text: str
    effects: tuple[dict, ...]
    moving_only: bool = False
    requires: dict = field(default_factory=dict)
    modifiers: dict = field(default_factory=dict)


@lru_cache(maxsize=None)
def events() -> tuple[EventDef, ...]:
    out = []
    for d in _load("events.json"):
        d = dict(d)
        d["effects"] = tuple(d["effects"])
        out.append(EventDef(**d))
    return tuple(out)


# -------------------------------------------------------------------------- route


@dataclass(frozen=True)
class River:
    width: int
    base_depth: float
    current: str               # "slow", "moderate" or "swift"
    ferry_cost: int | None     # cents, or None when there is no ferry


@dataclass(frozen=True)
class Edge:
    """One stretch of trail between two landmarks."""

    to: str
    miles: int
    terrain: str
    region: str
    label: str = ""
    flags: tuple[str, ...] = ()
    cross: bool | None = None  # None means "cross if the landmark is a river"
    special: str | None = None  # "raft" for the Columbia River
    toll: dict | None = None    # {"wagon": cents, "per_ox": cents}


@dataclass(frozen=True)
class Landmark:
    id: str
    name: str
    kind: str                  # town, fort, river, landmark, goal
    description: str
    quotes: tuple[tuple[str, str], ...]
    next: tuple[Edge, ...]
    store: dict | None = None
    river: River | None = None

    @property
    def has_store(self) -> bool:
        return self.store is not None

    @property
    def price_level(self) -> float:
        return self.store["price_level"] if self.store else 1.0

    def crosses(self, edge: Edge) -> bool:
        """Does leaving by this edge mean crossing this landmark's river?"""
        if self.river is None:
            return False
        return True if edge.cross is None else edge.cross


@dataclass(frozen=True)
class Route:
    start: str
    goal: str
    landmarks: dict[str, Landmark]

    def __getitem__(self, landmark_id: str) -> Landmark:
        return self.landmarks[landmark_id]

    def edge(self, from_id: str, index: int) -> Edge:
        return self.landmarks[from_id].next[index]

    def shortest_miles_from(self, landmark_id: str) -> int:
        """Miles from a landmark to the goal along the shortest path."""
        best: dict[str, int] = {}

        def walk(lid: str) -> int:
            if lid in best:
                return best[lid]
            lm = self.landmarks[lid]
            best[lid] = 0 if not lm.next else min(e.miles + walk(e.to) for e in lm.next)
            return best[lid]

        return walk(landmark_id)


@lru_cache(maxsize=None)
def route() -> Route:
    raw = _load("route.json")
    landmarks = {}
    for d in raw["landmarks"]:
        edges = []
        for e in d["next"]:
            e = dict(e)
            e["flags"] = tuple(e.get("flags", ()))
            edges.append(Edge(**e))
        river = River(**d["river"]) if d.get("river") else None
        landmarks[d["id"]] = Landmark(
            id=d["id"],
            name=d["name"],
            kind=d["kind"],
            description=d["description"],
            quotes=tuple(tuple(q) for q in d.get("quotes", [])),
            next=tuple(edges),
            store=d.get("store"),
            river=river,
        )
    return Route(start=raw["start"], goal=raw["goal"], landmarks=landmarks)

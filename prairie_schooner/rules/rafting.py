"""Floating down the Columbia River: a run of rapids where you pick a channel."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from ..state import GameState, Person
from .health import kill
from .store import quantity

CHANNELS = ("left", "center", "right")
RAFT_BUILD_DAYS = 2
RAPIDS = 5

DESCRIPTIONS = {
    "safe": [
        "the water runs smooth and deep",
        "a clear channel opens up",
        "the current looks calm and steady",
    ],
    "rough": [
        "choppy waves slap against half-sunk logs",
        "the water churns over hidden rocks",
        "the current is fast and uneven",
    ],
    "deadly": [
        "jagged rocks break the surface",
        "white water roars over a ledge",
        "a whirlpool spins beside a cliff",
    ],
}

# Chance of each outcome for each kind of channel.
OUTCOMES = {
    "safe": {"none": 0.9, "minor": 0.1, "moderate": 0.0, "severe": 0.0},
    "rough": {"none": 0.2, "minor": 0.45, "moderate": 0.3, "severe": 0.05},
    "deadly": {"none": 0.05, "minor": 0.25, "moderate": 0.35, "severe": 0.35},
}


@dataclass
class Rapid:
    number: int
    danger: dict[str, str]          # channel -> safe / rough / deadly
    text: dict[str, str]            # channel -> description

    def describe(self) -> str:
        parts = [f"On the left, {self.text['left']}.",
                 f"In the center, {self.text['center']}.",
                 f"On the right, {self.text['right']}."]
        return " ".join(parts)


@dataclass
class RapidResult:
    outcome: str
    messages: list[str] = field(default_factory=list)
    drowned: list[Person] = field(default_factory=list)


def make_rapids(rng: random.Random, count: int = RAPIDS) -> list[Rapid]:
    rapids = []
    for n in range(1, count + 1):
        dangers = ["safe", "rough", "deadly"]
        rng.shuffle(dangers)
        danger = dict(zip(CHANNELS, dangers))
        text = {ch: rng.choice(DESCRIPTIONS[d]) for ch, d in danger.items()}
        rapids.append(Rapid(n, danger, text))
    return rapids


def run_rapid(state: GameState, rapid: Rapid, channel: str, rng: random.Random, place: str) -> RapidResult:
    weights = OUTCOMES[rapid.danger[channel]]
    outcome = rng.choices(list(weights), weights=list(weights.values()))[0]
    result = RapidResult(outcome)
    msgs = result.messages
    inv = state.inventory

    if outcome == "none":
        msgs.append("The raft shoots through safely.")
        return result
    if outcome == "minor":
        lost = math.ceil(inv.food * rng.uniform(0.03, 0.1))
        inv.add("food", -lost)
        msgs.append("A wave washes over the raft." + (f" Lost: {quantity('food', lost)}." if lost else ""))
        return result

    msgs.append("The raft slams into the rocks!" if outcome == "moderate"
                else "The raft is caught and spun around. It nearly breaks apart!")
    share = (0.1, 0.3) if outcome == "moderate" else (0.25, 0.5)
    lost = []
    for item in ("food", "clothing", "ammo", "medicine"):
        if inv.get(item) and rng.random() < 0.6:
            amount = math.ceil(inv.get(item) * rng.uniform(*share))
            inv.add(item, -amount)
            lost.append(quantity(item, amount))
    if lost:
        msgs.append(f"Lost: {', '.join(lost)}.")
    if outcome == "severe" and state.alive and rng.random() < 0.5:
        victim = rng.choice(state.alive)
        kill(victim, "drowning", state, place)
        result.drowned.append(victim)
        msgs.append(f"{victim.name} was thrown into the river and drowned.")
    return result

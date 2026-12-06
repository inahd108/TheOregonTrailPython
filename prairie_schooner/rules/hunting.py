"""Hunting: which animals appear, whether a shot hits, and how much meat comes home.

The terminal version is a reaction test. The screen says "FIRE!" after a random
pause and measures how fast the player presses Enter. These rules only see the
reaction time, so a graphical front end could feed in its own accuracy instead.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from ..content import Animal, animals
from ..state import GameState
from .health import make_ill

MEAT_PER_HUNTER = 50      # lb each healthy adult can carry back to the wagon
TOO_EARLY = 0.15          # seconds; nobody reacts that fast, so they jumped the gun


@dataclass
class HuntSession:
    encounters: list[Animal]
    shots: int = 0
    meat: int = 0
    kills: list[str] = field(default_factory=list)
    messages: list[str] = field(default_factory=list)


@dataclass
class ShotResult:
    hit: bool
    spooked: bool
    message: str


def encounters_for(state: GameState, region: str, key: str, rng: random.Random) -> list[Animal]:
    """Animals you come across today. Game gets scarce where you hunt often."""
    pool = [a for a in animals().values() if region in a.regions]
    count = rng.randint(3, 5) - state.hunts.get(key, 0)
    if state.date.month in (11, 12, 1, 2):
        count -= 1
    count = max(1, count)
    return rng.choices(pool, weights=[a.weight for a in pool], k=count)


def hit_chance(animal: Animal, reaction: float) -> float:
    """Chance to hit for a reaction time in seconds."""
    if reaction < TOO_EARLY:
        return 0.0
    base = 1.05 - max(0.0, reaction - 0.3) * 0.9
    return max(0.05, min(0.95, base * animal.skill))


def shoot(state: GameState, session: HuntSession, animal: Animal, reaction: float, rng: random.Random) -> ShotResult:
    state.inventory.ammo -= 1
    session.shots += 1
    if reaction < TOO_EARLY:
        return ShotResult(False, True, f"You fired too soon and the {animal.name} bolted.")
    if rng.random() < hit_chance(animal, reaction):
        session.meat += animal.meat
        session.kills.append(animal.name)
        return ShotResult(True, False, f"You shot a {animal.name}: {animal.meat} lb of meat.")
    msg = f"You missed the {animal.name}."
    if animal.dangerous and rng.random() < 0.3 and state.alive:
        hunter = state.leader if state.leader.alive else state.alive[0]
        msg += f" It charged! {hunter.name} was mauled."
        extra = make_ill(hunter, "mauled", state)
        if extra:
            msg += " " + " ".join(extra)
    return ShotResult(False, False, msg)


def shoot_aimed(state: GameState, session: HuntSession, animal: Animal | None, on_target: bool,
                rng: random.Random) -> ShotResult:
    """A shot in the graphical version, where the player aims by tapping an animal."""
    state.inventory.ammo -= 1
    session.shots += 1
    if animal is None:
        return ShotResult(False, False, "Nothing there.")
    if on_target and rng.random() < 0.55 + 0.45 * animal.skill:
        session.meat += animal.meat
        session.kills.append(animal.name)
        return ShotResult(True, False, f"You shot a {animal.name}: {animal.meat} lb of meat.")
    msg = f"You missed the {animal.name}."
    if animal.dangerous and on_target and rng.random() < 0.3 and state.alive:
        hunter = state.leader if state.leader.alive else state.alive[0]
        msg += f" It charged! {hunter.name} was mauled."
        extra = make_ill(hunter, "mauled", state)
        if extra:
            msg += " " + " ".join(extra)
    return ShotResult(False, False, msg)


def carry_limit(state: GameState) -> int:
    able = [p for p in state.alive if p.health >= 25]
    return max(MEAT_PER_HUNTER // 2, MEAT_PER_HUNTER * len(able))


def finish(state: GameState, session: HuntSession, key: str) -> tuple[int, int]:
    """Bring the meat back. Returns (lb carried back, lb left behind)."""
    state.hunts[key] = state.hunts.get(key, 0) + 1
    carried = min(session.meat, carry_limit(state))
    state.inventory.food += carried
    if carried:
        state.food_warning = 0
    return carried, session.meat - carried

"""River crossings."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from ..content import River
from ..state import GameState, Person
from .health import kill
from .store import money, quantity, wagon_weight

METHODS = ("ford", "caulk", "ferry")

# Snowmelt makes rivers run high in late spring and early summer.
MONTH_FLOW = {1: 0.8, 2: 0.8, 3: 0.95, 4: 1.1, 5: 1.25, 6: 1.3, 7: 1.0, 8: 0.8, 9: 0.7, 10: 0.75, 11: 0.8, 12: 0.8}

CURRENT_RISK = {"slow": 1.0, "moderate": 1.6, "swift": 2.6}


@dataclass
class RiverConditions:
    width: int
    depth: float
    current: str
    ferry_cost: int | None
    ferry_wait: int

    @property
    def has_ferry(self) -> bool:
        return self.ferry_cost is not None


@dataclass
class CrossingResult:
    severity: str                      # "none", "minor", "moderate", "severe"
    messages: list[str] = field(default_factory=list)
    drowned: list[Person] = field(default_factory=list)
    days: int = 1


def conditions(river: River, month: int, wetness: float, rng: random.Random) -> RiverConditions:
    depth = river.base_depth * MONTH_FLOW[month] + wetness * 0.6 + rng.gauss(0, 0.2)
    width = river.width * (0.9 + 0.1 * MONTH_FLOW[month]) + rng.randint(-20, 20)
    return RiverConditions(
        width=max(40, round(width)),
        depth=round(max(0.8, depth), 1),
        current=river.current,
        ferry_cost=river.ferry_cost,
        ferry_wait=rng.randint(0, 3) if river.ferry_cost is not None else 0,
    )


def failure_chance(cond: RiverConditions, method: str, load_lb: float) -> float:
    """Chance that something goes wrong. Shown to nobody, but it drives the outcome."""
    if method == "ferry":
        return 0.02
    if method == "ford":
        if cond.depth < 2.5:
            chance = 0.04
        elif cond.depth < 3.5:
            chance = 0.35
        else:
            chance = 0.75
        if cond.current == "swift":
            chance *= 1.3
    elif method == "caulk":
        chance = 0.1 * CURRENT_RISK[cond.current]
        if cond.depth < 1.5:
            chance += 0.1  # too shallow to float; the wagon drags and tips
    else:
        raise ValueError(method)
    if load_lb > 1600:
        chance *= 1.15
    return min(chance, 0.95)


def severity_weights(cond: RiverConditions, method: str) -> dict[str, float]:
    if method == "ferry":
        return {"minor": 0.8, "moderate": 0.2, "severe": 0.0}
    if method == "ford":
        if cond.depth < 2.5:
            return {"minor": 1.0, "moderate": 0.0, "severe": 0.0}
        if cond.depth < 3.5:
            return {"minor": 0.6, "moderate": 0.35, "severe": 0.05}
        return {"minor": 0.3, "moderate": 0.45, "severe": 0.25}
    if cond.current == "swift":
        return {"minor": 0.35, "moderate": 0.45, "severe": 0.2}
    return {"minor": 0.5, "moderate": 0.4, "severe": 0.1}


def advice(cond: RiverConditions) -> str:
    """What an experienced traveler would say, without giving the numbers away."""
    if cond.depth < 2.5:
        return "The river looks shallow enough to ford."
    if cond.depth < 3.5:
        return "Fording would be risky at this depth."
    if cond.current == "swift":
        return "The river is deep and fast. Floating it would be dangerous too."
    return "Too deep to ford safely. A caulked wagon might float across."


def cross(state: GameState, cond: RiverConditions, method: str, rng: random.Random, place: str) -> CrossingResult:
    if method == "ferry":
        if not cond.has_ferry:
            raise ValueError("There is no ferry here.")
        state.inventory.cash -= cond.ferry_cost
    load = wagon_weight(state.inventory)
    days = 1 + (cond.ferry_wait if method == "ferry" else 0)

    if rng.random() >= failure_chance(cond, method, load):
        verb = {"ford": "forded", "caulk": "floated", "ferry": "were ferried"}[method]
        return CrossingResult("none", [f"You {verb} across the river safely."], days=days)

    weights = severity_weights(cond, method)
    severity = rng.choices(list(weights), weights=list(weights.values()))[0]
    result = CrossingResult(severity, days=days)
    inv = state.inventory
    msgs = result.messages

    if severity == "minor":
        lost = math.ceil(inv.food * rng.uniform(0.05, 0.2))
        inv.add("food", -lost)
        msgs.append("The wagon took on water and some supplies got soaked.")
        if lost:
            msgs.append(f"Lost: {quantity('food', lost)}. You lose a day drying everything out.")
        result.days += 1
        return result

    # Moderate and severe: the wagon tips over or is swept downstream.
    msgs.append("The wagon tipped over in the current!" if severity == "moderate"
                else "The current swept the wagon away downstream!")
    share = (0.15, 0.4) if severity == "moderate" else (0.3, 0.6)
    lost = []
    for item in ("food", "clothing", "ammo", "medicine", "wheel", "axle", "tongue"):
        if inv.get(item) and rng.random() < 0.7:
            amount = math.ceil(inv.get(item) * rng.uniform(*share))
            inv.add(item, -amount)
            lost.append(quantity(item, amount))
    if lost:
        msgs.append(f"Lost: {', '.join(lost)}.")
    if inv.oxen and rng.random() < (0.3 if severity == "moderate" else 0.6):
        inv.oxen -= 1
        del state.lame_oxen[inv.oxen:]
        msgs.append("One ox drowned.")
    if severity == "severe" and len(state.alive) > 0 and rng.random() < 0.6:
        victim = rng.choice(state.alive)
        kill(victim, "drowning", state, place)
        result.drowned.append(victim)
        msgs.append(f"{victim.name} drowned.")
    return result


def ferry_text(cond: RiverConditions) -> str:
    if not cond.has_ferry:
        return "There is no ferry here."
    wait = "no wait" if cond.ferry_wait == 0 else f"a wait of {cond.ferry_wait} day{'s' if cond.ferry_wait > 1 else ''}"
    return f"The ferry costs {money(cond.ferry_cost)}, with {wait}."

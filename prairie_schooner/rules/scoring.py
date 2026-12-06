"""Final score."""

from __future__ import annotations

from ..content import Background
from ..state import GameState
from .health import health_label

SURVIVOR_POINTS = {"Good": 500, "Fair": 400, "Poor": 300, "Very poor": 200}


def score(state: GameState, background: Background) -> tuple[int, list[tuple[str, int]]]:
    """Return (total, lines). Only a party that reached the goal scores."""
    if not state.finished:
        return 0, []
    inv = state.inventory
    lines: list[tuple[str, int]] = []
    for person in state.alive:
        label = health_label(person.health)
        lines.append((f"{person.name} ({label.lower()} health)", SURVIVOR_POINTS[label]))
    lines.append(("Wagon", 50))
    lines.append((f"{inv.oxen} oxen", inv.oxen * 4))
    spares = inv.wheel + inv.axle + inv.tongue
    lines.append((f"{spares} spare part{'' if spares == 1 else 's'}", spares * 2))
    lines.append((f"{inv.clothing} sets of clothing", inv.clothing * 2))
    lines.append((f"{inv.medicine} medicine kits", inv.medicine * 2))
    lines.append((f"{inv.ammo} cartridges", inv.ammo // 50))
    lines.append((f"{inv.food} lb of food", inv.food // 25))
    lines.append((f"${inv.cash / 100:,.2f} cash", inv.cash // 500))
    lines = [(label, points) for label, points in lines if points]
    subtotal = sum(points for _, points in lines)
    total = round(subtotal * background.multiplier)
    return total, lines

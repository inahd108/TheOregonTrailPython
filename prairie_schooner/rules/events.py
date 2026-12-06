"""Random events, driven by ``data/events.json``."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from ..content import Background, EventDef, events, illnesses
from ..state import SPARE_PARTS, GameState
from .health import make_ill, pick_illness
from .store import TradeOffer, make_trade_offer, quantity

BAD_EVENT_COOLDOWN = 2  # quiet days after a bad event


@dataclass
class EventContext:
    moving: bool
    region: str
    terrain: str
    flags: tuple[str, ...] = ()


@dataclass
class EventOutcome:
    event_id: str
    kind: str
    messages: list[str] = field(default_factory=list)
    offer: TradeOffer | None = None
    miles: float = 0.0


def is_eligible(ev: EventDef, state: GameState, ctx: EventContext) -> bool:
    if ev.moving_only and not ctx.moving:
        return False
    req = ev.requires
    if "regions" in req and ctx.region not in req["regions"]:
        return False
    if "months" in req and state.date.month not in req["months"]:
        return False
    if "min_temp" in req and state.weather.temp < req["min_temp"]:
        return False
    if "max_temp" in req and state.weather.temp > req["max_temp"]:
        return False
    if "min_oxen" in req and state.inventory.oxen < req["min_oxen"]:
        return False
    return True


def event_chance(ev: EventDef, state: GameState, ctx: EventContext) -> float:
    chance = ev.chance
    mods = ev.modifiers
    if ctx.moving:
        chance *= mods.get("pace", {}).get(state.pace, 1.0)
    chance *= mods.get("terrain", {}).get(ctx.terrain, 1.0)
    chance *= mods.get("region", {}).get(ctx.region, 1.0)
    chance *= mods.get("weather", {}).get(state.weather.label, 1.0)
    for flag in ctx.flags:
        chance *= mods.get("flags", {}).get(flag, 1.0)
    return chance


def roll_events(state: GameState, background: Background, rng: random.Random, ctx: EventContext) -> list[EventOutcome]:
    """Roll today's events: at most one bad one and one good or neutral one."""
    outcomes = []
    allow_bad = state.event_cooldown == 0
    if state.event_cooldown > 0:
        state.event_cooldown -= 1
    got_bad = got_good = False

    pool = list(events())
    rng.shuffle(pool)
    for ev in pool:
        is_bad = ev.kind == "bad"
        if (is_bad and (got_bad or not allow_bad)) or (not is_bad and got_good):
            continue
        if not is_eligible(ev, state, ctx):
            continue
        if rng.random() < event_chance(ev, state, ctx):
            outcome = apply_event(ev, state, background, rng, ctx)
            if outcome is None:
                continue
            outcomes.append(outcome)
            if is_bad:
                got_bad = True
                state.event_cooldown = BAD_EVENT_COOLDOWN
            else:
                got_good = True
    return outcomes


def apply_event(
    ev: EventDef, state: GameState, background: Background, rng: random.Random, ctx: EventContext
) -> EventOutcome | None:
    alive = state.alive
    if not alive:
        return None
    subject = rng.choice(alive)
    words = {"name": subject.name, "part": rng.choice(SPARE_PARTS), "illness": ""}

    # Injuries name the injury in the event text, so choose it first.
    injury = next((e for e in ev.effects if e["type"] == "injury"), None)
    if injury:
        injury_id = rng.choice(injury["options"])
        words["illness"] = illnesses()[injury_id].name

    outcome = EventOutcome(ev.id, ev.kind, [ev.text.format(**words)])
    msgs = outcome.messages

    for eff in ev.effects:
        kind = eff["type"]
        if "chance" in eff and rng.random() >= eff["chance"]:
            continue
        if eff.get("text"):
            msgs.append(eff["text"])

        if kind == "ox_death":
            if state.inventory.oxen > 0:
                state.inventory.oxen -= 1
                del state.lame_oxen[state.inventory.oxen:]
                if state.inventory.oxen == 0:
                    msgs.append("You have no oxen left to pull the wagon.")

        elif kind == "ox_lame":
            if state.working_oxen > 0:
                state.lame_oxen.append(rng.randint(*eff["days"]))

        elif kind == "breakdown":
            msgs.extend(breakdown(state, background, words["part"], rng))

        elif kind == "injury":
            msgs.extend(make_ill(subject, injury_id, state))

        elif kind == "delay":
            if not state.at_landmark:
                days = rng.randint(*eff["days"])
                state.delay_days += days
                state.delay_reason = eff["reason"].format(**words)
                msgs.append(f"You lose {days} day{'s' if days != 1 else ''}.")

        elif kind == "lose_supplies":
            msgs.extend(lose_supplies(state, eff, rng))

        elif kind == "gain_supplies":
            msgs.extend(gain_supplies(state, eff, rng))

        elif kind == "party_health":
            for p in alive:
                p.health = max(1, min(100, p.health + eff["amount"]))

        elif kind == "sicken":
            illness_id = pick_illness(ctx.region, rng)
            if subject.illness is None:
                msgs.append(f"{subject.name} has {illnesses()[illness_id].name}.")
                msgs.extend(make_ill(subject, illness_id, state))

        elif kind == "cure_lame":
            if state.lame_oxen:
                state.lame_oxen.clear()
                msgs.append("Your lame oxen are fit to work again.")

        elif kind == "advance":
            outcome.miles = rng.randint(*eff["miles"])

        elif kind == "trade_offer":
            outcome.offer = make_trade_offer(state, rng)
            if outcome.offer is None:
                return None

        else:  # pragma: no cover - a typo in events.json
            raise ValueError(f"Unknown event effect {kind!r} in event {ev.id!r}")

    return outcome


def breakdown(state: GameState, background: Background, part: str, rng: random.Random) -> list[str]:
    inv = state.inventory
    if inv.get(part) > 0:
        inv.add(part, -1)
        return [f"You replace it with your spare {part}."]
    if rng.random() < background.repair_chance:
        state.delay_days += 1
        state.delay_reason = f"mending the {part}"
        return [f"You have no spare {part}, but you manage to mend the old one. It takes a day."]
    days = rng.randint(3, 6)
    state.delay_days += days
    state.delay_reason = f"rigging a makeshift {part}"
    return [f"You have no spare {part} and can't mend it. Rigging a makeshift one will take {days} days."]


def lose_supplies(state: GameState, eff: dict, rng: random.Random) -> list[str]:
    inv = state.inventory
    candidates = [i for i in eff["items"] if inv.get(i) > 0]
    if "pick" in eff:
        candidates = rng.sample(candidates, min(eff["pick"], len(candidates)))
    lost = []
    for item in candidates:
        amount = math.ceil(inv.get(item) * rng.uniform(*eff["fraction"]))
        inv.add(item, -amount)
        lost.append(quantity(item, amount))
    return [f"Lost: {', '.join(lost)}."] if lost else []


def gain_supplies(state: GameState, eff: dict, rng: random.Random) -> list[str]:
    choices = list(eff["items"].items())
    if "pick" in eff:
        choices = rng.sample(choices, min(eff["pick"], len(choices)))
    found = []
    for item, (lo, hi) in choices:
        amount = rng.randint(lo, hi)
        state.inventory.add(item, amount)
        found.append(quantity(item, amount))
    if any(item == "food" for item, _ in choices):
        state.food_warning = 0
    return [f"Gained: {', '.join(found)}."] if found else []

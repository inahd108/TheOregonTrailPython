"""Health, illness, recovery and death."""

from __future__ import annotations

import math
import random

from ..content import Background, illnesses
from ..state import GameState, Person
from .travel import PACE_HEALTH, RESTING_HEALTH

BASE_ILLNESS_CHANCE = 0.0035  # per healthy person per day


def food_health(lb_eaten: float) -> int:
    """Health change from a day's food."""
    if lb_eaten >= 3:
        return 2
    if lb_eaten >= 2:
        return -1
    if lb_eaten >= 1:
        return -3
    if lb_eaten > 0:
        return -5
    return -7


def clothing_needed(temp: int) -> int:
    """Sets of clothing each person needs to stay warm."""
    if temp < 20:
        return 2
    if temp < 40:
        return 1
    return 0


def is_cold(state: GameState) -> bool:
    """True when there isn't enough clothing for the weather."""
    need = clothing_needed(state.weather.temp) * len(state.alive)
    return need > 0 and state.inventory.clothing < need


def weather_health(state: GameState) -> int:
    temp = state.weather.temp
    change = 0
    if temp >= 92:
        change -= 2
    if is_cold(state):
        change -= 4 if temp < 20 else 2
    if state.weather.label == "Blizzard":
        change -= 1
    return change


def health_label(health: float) -> str:
    if health >= 75:
        return "Good"
    if health >= 50:
        return "Fair"
    if health >= 25:
        return "Poor"
    return "Very poor"


def party_health(state: GameState) -> float:
    alive = state.alive
    return sum(p.health for p in alive) / len(alive) if alive else 0.0


def make_ill(person: Person, illness_id: str, state: GameState) -> list[str]:
    """Give someone an illness or injury. Uses a medicine kit if there is one."""
    ill = illnesses()[illness_id]
    if person.illness and not ill.injury:
        return []  # already sick; don't stack illnesses
    person.illness = illness_id
    person.illness_days = 0
    person.treated = False
    msgs = []
    if state.inventory.medicine > 0:
        state.inventory.medicine -= 1
        person.treated = True
        msgs.append(f"You use a medicine kit to treat {person.name}.")
    return msgs


def illness_chance(state: GameState, person: Person, lb_eaten: float, moving: bool, resting: bool) -> float:
    chance = BASE_ILLNESS_CHANCE
    if lb_eaten < 1:
        chance *= 2.5
    elif lb_eaten < 2:
        chance *= 1.8
    elif lb_eaten < 3:
        chance *= 1.2
    if moving:
        chance *= {"steady": 1.0, "strenuous": 1.3, "grueling": 1.8}[state.pace]
    if resting:
        chance *= 0.5
    if state.weather.label in ("Very hot", "Rain", "Heavy storm"):
        chance *= 1.3
    if is_cold(state):
        chance *= 1.6
    if person.health < 50:
        chance *= 1.5
    return chance


def pick_illness(region: str, rng: random.Random) -> str:
    choices = [(i.id, i.weights.get(region, 1.0)) for i in illnesses().values() if not i.injury]
    choices = [(i, w) for i, w in choices if w > 0]
    total = sum(w for _, w in choices)
    roll = rng.uniform(0, total)
    for illness_id, w in choices:
        roll -= w
        if roll <= 0:
            return illness_id
    return choices[-1][0]


def daily_health(
    state: GameState,
    background: Background,
    rng: random.Random,
    *,
    lb_eaten: float,
    moving: bool,
    resting: bool,
    region: str,
    place: str,
) -> tuple[list[str], list[Person]]:
    """Update everyone's health for one day. Returns (messages, people who died)."""
    messages: list[str] = []
    deaths: list[Person] = []

    if moving:
        activity = PACE_HEALTH[state.pace]
    elif resting:
        activity = RESTING_HEALTH
    else:
        activity = 0
    base = food_health(lb_eaten) + activity + weather_health(state)

    for person in state.alive:
        change = base
        if person.illness:
            ill = illnesses()[person.illness]
            damage = max(1, ill.damage - background.illness_damage_reduction)
            if person.treated:
                damage = math.ceil(damage / 2)
            change -= damage
            person.illness_days += 1
            recovery = ill.recovery + background.recovery_bonus
            if person.treated:
                recovery += 0.15
            if resting:
                recovery += 0.15
            if person.illness_days >= ill.min_days and rng.random() < recovery:
                messages.append(f"{person.name} has recovered from {ill.name}.")
                person.illness = None
                person.illness_days = 0
                person.treated = False
        elif rng.random() < illness_chance(state, person, lb_eaten, moving, resting):
            illness_id = pick_illness(region, rng)
            messages.append(f"{person.name} has {illnesses()[illness_id].name}.")
            messages.extend(make_ill(person, illness_id, state))

        before = person.health
        person.health = max(0, min(100, person.health + change))
        if person.health == 0:
            kill(person, cause_of_death(state, person, lb_eaten), state, place)
            deaths.append(person)
        elif before >= 25 > person.health:
            messages.append(f"{person.name} is in very poor health.")

    return messages, deaths


def cause_of_death(state: GameState, person: Person, lb_eaten: float) -> str:
    if person.illness:
        return illnesses()[person.illness].name
    if lb_eaten == 0:
        return "starvation"
    if is_cold(state):
        return "exposure"
    if state.weather.temp >= 92:
        return "heatstroke"
    return "exhaustion"


def kill(person: Person, cause: str, state: GameState, place: str) -> None:
    person.alive = False
    person.health = 0
    person.cause_of_death = cause
    person.death_date = state.date.isoformat()
    person.death_place = place
    person.illness = None

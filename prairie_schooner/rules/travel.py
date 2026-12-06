"""Daily movement, food use and weather."""

from __future__ import annotations

import random

from ..content import Edge
from ..state import WAGON_CAPACITY, GameState, Weather
from .store import wagon_weight

PACE_MILES = {"steady": 18, "strenuous": 22, "grueling": 26}
PACE_HEALTH = {"steady": 0, "strenuous": -1, "grueling": -2}
RESTING_HEALTH = 3

RATION_LB = {"full": 3, "light": 2, "scant": 1}

TERRAIN_SPEED = {"plains": 1.0, "hills": 0.9, "mountains": 0.75}
WEATHER_SPEED = {"Blizzard": 0.2, "Snow": 0.5, "Heavy storm": 0.5, "Rain": 0.8, "Very hot": 0.9}

FULL_TEAM = 6  # working oxen needed for full speed (three yoke)

# Average daytime temperature (F) by month, and an adjustment by region.
MONTH_TEMP = {1: 20, 2: 25, 3: 40, 4: 52, 5: 62, 6: 72, 7: 80, 8: 78, 9: 66, 10: 53, 11: 40, 12: 28}
REGION_TEMP = {"plains": 0, "mountains": -14, "high_desert": 3, "northwest": -6}
PRECIP_CHANCE = {1: .15, 2: .15, 3: .2, 4: .25, 5: .28, 6: .22, 7: .12, 8: .1, 9: .12, 10: .15, 11: .2, 12: .2}
REGION_PRECIP = {"plains": 1.0, "mountains": 1.0, "high_desert": 0.5, "northwest": 1.4}


def temperature_label(temp: float) -> str:
    if temp >= 92:
        return "Very hot"
    if temp >= 80:
        return "Hot"
    if temp >= 62:
        return "Warm"
    if temp >= 45:
        return "Cool"
    if temp >= 25:
        return "Cold"
    return "Very cold"


def roll_weather(month: int, region: str, rng: random.Random) -> Weather:
    temp = MONTH_TEMP[month] + REGION_TEMP.get(region, 0) + rng.gauss(0, 7)
    if rng.random() < PRECIP_CHANCE[month] * REGION_PRECIP.get(region, 1.0):
        heavy = rng.random() < 0.25
        if temp < 32:
            return Weather(round(temp), "Blizzard" if heavy else "Snow", "snow")
        return Weather(round(temp), "Heavy storm" if heavy else "Rain", "heavy" if heavy else "rain")
    return Weather(round(temp), temperature_label(temp), "none")


def update_wetness(wetness: float, weather: Weather) -> float:
    """Recent rain makes rivers deeper. It dries out over a week or so."""
    wetness *= 0.85
    if weather.precip == "rain":
        wetness += 0.3
    elif weather.precip in ("heavy", "snow"):
        wetness += 0.7
    return min(wetness, 3.0)


def oxen_factor(working_oxen: int) -> float:
    return min(1.0, working_oxen / FULL_TEAM)


def miles_today(state: GameState, edge: Edge, rng: random.Random) -> float:
    """How far the wagon moves today."""
    if state.working_oxen <= 0:
        return 0.0
    miles = PACE_MILES[state.pace]
    miles *= oxen_factor(state.working_oxen)
    miles *= TERRAIN_SPEED.get(edge.terrain, 1.0)
    miles *= WEATHER_SPEED.get(state.weather.label, 1.0)
    if wagon_weight(state.inventory) > WAGON_CAPACITY:
        miles *= 0.8
    miles *= rng.uniform(0.85, 1.1)
    return round(miles, 1)


def food_needed(state: GameState) -> int:
    return RATION_LB[state.rations] * len(state.alive)


def eat(state: GameState) -> float:
    """Use a day of food. Returns how many lb each person actually ate."""
    people = len(state.alive)
    if people == 0:
        return 0.0
    eaten = min(food_needed(state), state.inventory.food)
    state.inventory.food -= eaten
    return eaten / people


def days_of_food(state: GameState) -> float:
    need = food_needed(state)
    return float("inf") if need == 0 else state.inventory.food / need

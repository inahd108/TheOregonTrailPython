"""Prices, buying and trading."""

from __future__ import annotations

import random
from dataclasses import dataclass

from ..content import Background, Landmark, items
from ..state import ITEM_IDS, WAGON_CAPACITY, GameState, Inventory


def wagon_weight(inv: Inventory) -> float:
    """Weight of everything in the wagon, in lb. Oxen walk, so they weigh nothing here."""
    return sum(inv.get(i) * items()[i].weight_each for i in ITEM_IDS)


def unit_price(item_id: str, landmark: Landmark, background: Background) -> int:
    """Price in cents of one store unit at this landmark."""
    item = items()[item_id]
    return round(item.price * landmark.price_level * (1 - background.store_discount))


def max_affordable(state: GameState, item_id: str, landmark: Landmark, background: Background) -> int:
    """The most store units the player can pay for and fit in the wagon."""
    item = items()[item_id]
    price = unit_price(item_id, landmark, background)
    by_cash = state.inventory.cash // price if price else 10**6
    if item.weight:
        room = WAGON_CAPACITY - wagon_weight(state.inventory)
        by_weight = int(room // item.weight)
    else:
        by_weight = 10**6
    return max(0, min(by_cash, by_weight))


def buy(state: GameState, item_id: str, units: int, landmark: Landmark, background: Background) -> tuple[bool, str]:
    if units <= 0:
        return False, "Nothing bought."
    item = items()[item_id]
    cost = unit_price(item_id, landmark, background) * units
    if cost > state.inventory.cash:
        return False, f"You can't afford that. It would cost {money(cost)}."
    if item.weight and wagon_weight(state.inventory) + item.weight * units > WAGON_CAPACITY:
        return False, f"That won't fit. The wagon can carry {WAGON_CAPACITY:,} lb."
    state.inventory.cash -= cost
    state.inventory.add(item_id, units * item.per_unit)
    if item_id == "food":
        state.food_warning = 0
    return True, f"Bought {quantity(item_id, units * item.per_unit)} for {money(cost)}."


def money(cents: int) -> str:
    return f"${cents / 100:,.2f}"


# ------------------------------------------------------------------- trading

# How much of each item a trader deals in at once, and roughly what it is worth.
TRADE_LOTS = {
    "oxen": (1, 2),
    "food": (30, 120),
    "clothing": (1, 3),
    "ammo": (20, 80),
    "medicine": (1, 1),
    "wheel": (1, 1),
    "axle": (1, 1),
    "tongue": (1, 1),
}
LOT_STEP = {"food": 10, "ammo": 10}


def item_value(item_id: str) -> float:
    """Base value in cents of one inventory unit."""
    item = items()[item_id]
    return item.price / item.per_unit


@dataclass
class TradeOffer:
    want_item: str
    want_amount: int
    give_item: str
    give_amount: int

    def describe(self) -> str:
        return f"They offer {quantity(self.give_item, self.give_amount)} for {quantity(self.want_item, self.want_amount)}."


def quantity(item_id: str, amount: int) -> str:
    if item_id == "cash":
        return money(amount)
    names = {
        "oxen": ("ox", "oxen"),
        "food": ("lb of food", "lb of food"),
        "clothing": ("set of clothing", "sets of clothing"),
        "ammo": ("cartridge", "cartridges"),
        "medicine": ("medicine kit", "medicine kits"),
        "wheel": ("spare wheel", "spare wheels"),
        "axle": ("spare axle", "spare axles"),
        "tongue": ("spare tongue", "spare tongues"),
    }
    one, many = names[item_id]
    return f"{amount:,} {one if amount == 1 else many}"


def make_trade_offer(state: GameState, rng: random.Random, give: str | None = None) -> TradeOffer | None:
    """Another party wants something you have and offers something else for it.

    Pass ``give`` to fix what they offer (for example oxen, for a stranded party).
    """
    inv = state.inventory
    wanted = [i for i in ITEM_IDS if i != give and inv.get(i) >= TRADE_LOTS[i][0]]
    if give is not None and inv.cash >= 2000:
        wanted.append("cash")
    if not wanted:
        return None
    want = rng.choice(wanted)
    if want == "cash":
        give_amount = rng.randint(*TRADE_LOTS[give])
        price = give_amount * item_value(give) * rng.uniform(1.5, 2.5)
        want_amount = min(inv.cash, round(price / 100) * 100)
        return TradeOffer("cash", want_amount, give, give_amount)
    lo, hi = TRADE_LOTS[want]
    want_amount = min(inv.get(want), rng.randint(lo, hi))
    step = LOT_STEP.get(want, 1)
    want_amount = max(lo, want_amount // step * step)

    if give is None:
        give = rng.choice([i for i in ITEM_IDS if i != want])
    value = want_amount * item_value(want) * rng.uniform(0.7, 1.4)
    step = LOT_STEP.get(give, 1)
    give_amount = max(1, round(value / item_value(give) / step) * step)
    lo, hi = TRADE_LOTS[give]
    give_amount = max(lo, min(give_amount, hi * 2))
    return TradeOffer(want, want_amount, give, give_amount)


def accept_trade(state: GameState, offer: TradeOffer) -> tuple[bool, str]:
    inv = state.inventory
    if inv.get(offer.want_item) < offer.want_amount:
        return False, f"You don't have {quantity(offer.want_item, offer.want_amount)}."
    inv.add(offer.want_item, -offer.want_amount)
    inv.add(offer.give_item, offer.give_amount)
    if offer.give_item == "food":
        state.food_warning = 0
    return True, f"You traded {quantity(offer.want_item, offer.want_amount)} for {quantity(offer.give_item, offer.give_amount)}."

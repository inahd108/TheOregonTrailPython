"""Balance simulator: bots play thousands of games and report how they went.

    python -m prairie_schooner.sim --games 1000
    python -m prairie_schooner.sim --games 500 --strategy reckless --background teacher
"""

from __future__ import annotations

import argparse
import random
from collections import Counter
from dataclasses import dataclass

from . import content
from .engine import Engine
from .rules import rafting, travel
from .rules.health import party_health

NAMES = ["Ada", "Ben", "Cora", "Dell", "Ezra"]


@dataclass
class Strategy:
    name: str
    pace: str
    rations: str
    oxen_yoke: int
    food_per_person: int
    clothing_per_person: int
    ammo_boxes: int
    medicine: int
    spares: int
    rests: bool
    careful_rivers: bool
    hunts: bool
    reaction: tuple[float, float] = (0.3, 0.6)


STRATEGIES = {
    "careful": Strategy("careful", "steady", "full", 3, 200, 2, 6, 2, 1, True, True, True),
    "average": Strategy("average", "strenuous", "full", 3, 160, 1, 4, 1, 1, True, False, True),
    "reckless": Strategy("reckless", "grueling", "full", 2, 120, 1, 2, 0, 0, False, False, False),
}


def outfit(engine: Engine, st: Strategy) -> None:
    people = len(engine.state.alive)
    wanted = [
        ("oxen", st.oxen_yoke),
        ("ammo", st.ammo_boxes),
        ("food", st.food_per_person * people // 10),
        ("clothing", st.clothing_per_person * people),
        ("medicine", st.medicine),
        ("wheel", st.spares),
        ("axle", st.spares),
        ("tongue", st.spares),
    ]
    for item, units in wanted:
        units = min(units, engine.max_units(item))
        if units > 0:
            engine.buy(item, units)


def restock(engine: Engine, st: Strategy) -> None:
    s = engine.state
    people = len(s.alive)
    if s.inventory.oxen < 4:
        engine.buy("oxen", min(1, engine.max_units("oxen")))
    want_food = 120 * people - s.inventory.food
    if want_food > 0:
        engine.buy("food", min(want_food // 10 + 1, engine.max_units("food")))
    if s.inventory.clothing < people * st.clothing_per_person:
        engine.buy("clothing", min(people * st.clothing_per_person - s.inventory.clothing, engine.max_units("clothing")))


def cross(engine: Engine, st: Strategy, rng: random.Random) -> None:
    for _ in range(4):
        cond = engine.river_conditions()
        if cond.depth < 2.5:
            method = "ford"
        elif cond.has_ferry and cond.ferry_cost <= engine.state.inventory.cash:
            method = "ferry"
        elif st.careful_rivers and cond.current == "swift" and _ < 3:
            engine.wait_day()
            if engine.state.over:
                return
            continue
        else:
            method = "caulk" if cond.depth >= 2.5 and (cond.current != "swift" or cond.depth > 3.5) else "ford"
        engine.cross_river(method)
        return


def hunt(engine: Engine, st: Strategy, rng: random.Random) -> None:
    session = engine.hunt_start()
    if session is None:
        return
    for animal in session.encounters:
        if engine.state.inventory.ammo <= 0:
            break
        engine.hunt_shoot(session, animal, rng.uniform(*st.reaction))
    engine.hunt_end(session)


def handle_offer(engine: Engine, offer) -> None:
    s = engine.state
    if offer is None:
        return
    if offer.give_item == "oxen" and s.inventory.oxen < 6:
        engine.accept_offer(offer)
    elif offer.give_item == "food" and travel.days_of_food(s) < 20 and offer.want_item not in ("oxen", "food"):
        engine.accept_offer(offer)


def play(seed: int, strategy: str = "careful", background: str = "doctor", month: int = 4) -> dict:
    rng = random.Random(seed + 1_000_000)
    st = STRATEGIES[strategy]
    engine = Engine.new_game(background, NAMES, month, seed=seed)
    s = engine.state
    engine.set_pace(st.pace)
    engine.set_rations(st.rations)
    outfit(engine, st)

    while not s.over:
        if s.at_landmark:
            lm = engine.landmark
            if lm.has_store:
                restock(engine, st)
            options = engine.departure_options()
            index = 0
            if lm.id == "the_dalles":
                index = 1 if engine.can_depart(1)[0] and st.careful_rivers else 0
            if engine.needs_crossing(index):
                cross(engine, st, rng)
                if s.over:
                    break
            ok, _ = engine.can_depart(index)
            if not ok:
                engine.wait_for_help()
                continue
            engine.depart(index)
            if options[index].special == "raft":
                rapids, _ = engine.raft_start()
                for rapid in rapids:
                    if s.over:
                        break
                    # A careful bot reads the description; a reckless one guesses.
                    if st.careful_rivers:
                        channel = next(c for c, d in rapid.danger.items() if d == "safe")
                    else:
                        channel = rng.choice(rafting.CHANNELS)
                    engine.raft_run(rapid, channel)
                if not s.over:
                    engine.raft_finish()
            continue

        if s.inventory.oxen == 0:
            report = engine.wait_for_help()
            handle_offer(engine, report.offer)
            continue
        if st.rests and party_health(s) < 45:
            engine.rest(3)
            continue
        if st.hunts and travel.days_of_food(s) < 12 and s.inventory.ammo > 0 and s.hunts.get(engine.hunt_key, 0) < 2:
            hunt(engine, st, rng)
            continue
        report = engine.travel_day()
        handle_offer(engine, report.offer)

    deaths = [p.cause_of_death for p in s.party if not p.alive]
    return {
        "won": s.finished,
        "days": s.days_on_trail,
        "survivors": len(s.alive),
        "deaths": deaths,
        "score": engine.score()[0],
        "reason": s.game_over,
        "miles": s.total_miles,
    }


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--games", type=int, default=500)
    parser.add_argument("--strategy", choices=STRATEGIES, default=None, help="default: all")
    parser.add_argument("--background", choices=content.backgrounds(), default=None, help="default: all")
    parser.add_argument("--month", type=int, default=4)
    args = parser.parse_args(argv)

    strategies = [args.strategy] if args.strategy else list(STRATEGIES)
    backgrounds = [args.background] if args.background else list(content.backgrounds())
    for bg in backgrounds:
        for strat in strategies:
            results = [play(seed, strat, bg, args.month) for seed in range(args.games)]
            wins = [r for r in results if r["won"]]
            causes = Counter(c for r in results for c in r["deaths"])
            endings = Counter(r["reason"] for r in results if not r["won"])
            print(f"\n{bg} / {strat}: won {len(wins) / len(results):.0%}")
            if wins:
                print(f"  days to Oregon: avg {sum(r['days'] for r in wins) / len(wins):.0f}, "
                      f"survivors avg {sum(r['survivors'] for r in wins) / len(wins):.1f}, "
                      f"score avg {sum(r['score'] for r in wins) / len(wins):.0f}")
            print(f"  deaths per game: {sum(causes.values()) / len(results):.2f}  "
                  f"top causes: {', '.join(f'{c} {n}' for c, n in causes.most_common(5))}")
            if endings:
                print(f"  losses: {', '.join(f'{r} ({n})' for r, n in endings.most_common())}")


if __name__ == "__main__":
    main()

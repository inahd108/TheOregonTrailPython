import random

import pytest

from prairie_schooner import content
from prairie_schooner.engine import Engine
from prairie_schooner.rules import events, health, hunting, rafting, river, scoring, store, travel
from prairie_schooner.state import WAGON_CAPACITY, Weather

from .conftest import NAMES


def new_engine(background="doctor"):
    return Engine.new_game(background, NAMES, 4, seed=3)


# ------------------------------------------------------------------ content


def test_route_is_connected_and_reaches_the_goal():
    route = content.route()
    seen = set()

    def walk(lid):
        seen.add(lid)
        for edge in route[lid].next:
            walk(edge.to)

    walk(route.start)
    assert route.goal in seen
    assert seen == set(route.landmarks)


def test_route_is_about_two_thousand_miles():
    assert 1900 <= content.route().shortest_miles_from("independence") <= 2100


def test_every_event_uses_known_illnesses():
    known = set(content.illnesses())
    for ev in content.events():
        for eff in ev.effects:
            if eff["type"] == "injury":
                assert set(eff["options"]) <= known, ev.id


# -------------------------------------------------------------------- store


def test_buying_costs_money_and_adds_items():
    e = new_engine()
    cash = e.state.inventory.cash
    ok, _ = e.buy("oxen", 2)
    assert ok
    assert e.state.inventory.oxen == 4
    assert e.state.inventory.cash == cash - 2 * 5000


def test_cannot_overspend():
    e = new_engine("teacher")
    ok, msg = e.buy("oxen", 50)
    assert not ok and "afford" in msg
    assert e.state.inventory.oxen == 0


def test_wagon_capacity_is_enforced():
    e = new_engine("merchant")
    e.state.inventory.cash = 10_000_00
    ok, msg = e.buy("food", WAGON_CAPACITY // 10 + 1)
    assert not ok and "fit" in msg
    assert e.max_units("food") == WAGON_CAPACITY // 10


def test_prices_rise_further_west_and_merchants_get_a_discount():
    route = content.route()
    doctor = content.backgrounds()["doctor"]
    merchant = content.backgrounds()["merchant"]
    assert store.unit_price("food", route["fort_hall"], doctor) > store.unit_price("food", route["independence"], doctor)
    assert store.unit_price("food", route["independence"], merchant) < store.unit_price("food", route["independence"], doctor)


def test_trade_offers_are_well_formed():
    e = new_engine()
    e.buy("oxen", 3)
    e.buy("food", 50)
    e.buy("ammo", 3)
    rng = random.Random(0)
    for _ in range(200):
        offer = store.make_trade_offer(e.state, rng)
        assert offer.want_item != offer.give_item
        assert 0 < offer.want_amount <= e.state.inventory.get(offer.want_item)
        assert offer.give_amount > 0


def test_accepting_a_trade_swaps_items():
    e = new_engine()
    e.buy("food", 20)
    offer = store.TradeOffer("food", 50, "ammo", 20)
    ok, _ = e.accept_offer(offer)
    assert ok
    assert e.state.inventory.food == 150
    assert e.state.inventory.ammo == 20


# ------------------------------------------------------------------- travel


def test_no_oxen_means_no_movement(engine):
    engine.depart(0)
    engine.state.inventory.oxen = 0
    assert travel.miles_today(engine.state, engine.edge, random.Random(1)) == 0


def test_faster_pace_goes_further(engine):
    engine.depart(0)
    engine.state.weather = Weather(65, "Warm", "none")
    slow = travel.miles_today(engine.state, engine.edge, random.Random(1))
    engine.set_pace("grueling")
    fast = travel.miles_today(engine.state, engine.edge, random.Random(1))
    assert fast > slow


def test_eating_uses_food_by_ration(engine):
    food = engine.state.inventory.food
    assert travel.eat(engine.state) == 3
    assert engine.state.inventory.food == food - 15
    engine.set_rations("scant")
    assert travel.eat(engine.state) == 1


def test_running_out_of_food():
    e = new_engine()
    e.state.inventory.food = 7
    assert travel.eat(e.state) == pytest.approx(7 / 5)
    assert e.state.inventory.food == 0
    assert travel.eat(e.state) == 0


def test_weather_is_colder_in_the_mountains_in_winter():
    rng = random.Random(5)
    plains_july = sum(travel.roll_weather(7, "plains", rng).temp for _ in range(200)) / 200
    mountains_nov = sum(travel.roll_weather(11, "mountains", rng).temp for _ in range(200)) / 200
    assert plains_july > 70 > 40 > mountains_nov


# ------------------------------------------------------------------- health


def test_health_labels():
    assert health.health_label(100) == "Good"
    assert health.health_label(60) == "Fair"
    assert health.health_label(30) == "Poor"
    assert health.health_label(5) == "Very poor"


def test_starvation_kills(engine):
    s = engine.state
    s.party[0].health = 3
    msgs, deaths = health.daily_health(s, engine.background, random.Random(1), lb_eaten=0, moving=True,
                                       resting=False, region="plains", place="somewhere")
    assert s.party[0] in deaths
    assert not s.party[0].alive
    assert s.party[0].cause_of_death in ("starvation",) + tuple(i.name for i in content.illnesses().values())


def test_rest_and_food_restore_health(engine):
    s = engine.state
    for p in s.party:
        p.health = 50
    s.weather = Weather(65, "Warm", "none")
    health.daily_health(s, engine.background, random.Random(2), lb_eaten=3, moving=False, resting=True,
                        region="plains", place="x")
    assert all(p.health > 50 for p in s.alive if not p.illness)


def test_medicine_kit_is_used_on_illness(engine):
    person = engine.state.party[1]
    kits = engine.state.inventory.medicine
    health.make_ill(person, "cholera", engine.state)
    assert person.illness == "cholera"
    assert person.treated
    assert engine.state.inventory.medicine == kits - 1


def test_cold_without_clothing_hurts(engine):
    s = engine.state
    s.weather = Weather(10, "Very cold", "none")
    s.inventory.clothing = 0
    assert health.is_cold(s)
    assert health.weather_health(s) < 0
    s.inventory.clothing = 10
    assert not health.is_cold(s)


# ------------------------------------------------------------------- rivers


def test_deeper_water_is_riskier_to_ford():
    shallow = river.RiverConditions(300, 2.0, "moderate", None, 0)
    deep = river.RiverConditions(300, 4.0, "moderate", None, 0)
    assert river.failure_chance(deep, "ford", 500) > river.failure_chance(shallow, "ford", 500)


def test_ferry_is_safest():
    cond = river.RiverConditions(300, 4.0, "swift", 500, 0)
    assert river.failure_chance(cond, "ferry", 500) < river.failure_chance(cond, "caulk", 500)
    assert river.failure_chance(cond, "ferry", 500) < river.failure_chance(cond, "ford", 500)


def test_ferry_charges_money(engine):
    cond = river.RiverConditions(300, 4.0, "swift", 500, 0)
    cash = engine.state.inventory.cash
    river.cross(engine.state, cond, "ferry", random.Random(1), "here")
    assert engine.state.inventory.cash == cash - 500


def test_rivers_run_high_in_june():
    r = content.route()["kansas_river"].river
    rng = random.Random(0)
    june = sum(river.conditions(r, 6, 0, rng).depth for _ in range(100))
    september = sum(river.conditions(r, 9, 0, rng).depth for _ in range(100))
    assert june > september


# ------------------------------------------------------------------ hunting


def test_firing_too_early_always_misses():
    bison = content.animals()["bison"]
    assert hunting.hit_chance(bison, 0.05) == 0


def test_quicker_reactions_hit_more_often():
    deer = content.animals()["deer"]
    assert hunting.hit_chance(deer, 0.3) > hunting.hit_chance(deer, 0.9)


def test_meat_is_limited_by_who_can_carry_it(engine):
    session = hunting.HuntSession([], meat=900)
    carried, left = hunting.finish(engine.state, session, "here")
    assert carried == 250
    assert left == 650


def test_game_gets_scarce_where_you_hunt(engine):
    rng = random.Random(3)
    first = len(hunting.encounters_for(engine.state, "plains", "spot", rng))
    engine.state.hunts["spot"] = 4
    later = len(hunting.encounters_for(engine.state, "plains", "spot", rng))
    assert later < first or later == 1


def test_each_shot_uses_ammunition(engine):
    session = engine.hunt_start()
    ammo = engine.state.inventory.ammo
    engine.hunt_shoot(session, session.encounters[0], 0.4)
    assert engine.state.inventory.ammo == ammo - 1


# ------------------------------------------------------------------- events


def test_bad_events_respect_the_cooldown(engine):
    engine.depart(0)
    engine.state.event_cooldown = 5
    ctx = events.EventContext(moving=True, region="plains", terrain="plains")
    rng = random.Random(1)
    for _ in range(50):
        engine.state.event_cooldown = 5
        outcomes = events.roll_events(engine.state, engine.background, rng, ctx)
        assert all(o.kind != "bad" for o in outcomes)


def test_breakdown_uses_a_spare(engine):
    engine.state.inventory.wheel = 1
    msgs = events.breakdown(engine.state, engine.background, "wheel", random.Random(1))
    assert engine.state.inventory.wheel == 0
    assert "spare" in msgs[0]


def test_breakdown_without_a_spare_causes_a_delay(engine):
    engine.depart(0)
    events.breakdown(engine.state, engine.background, "axle", random.Random(1))
    assert engine.state.delay_days >= 1


def test_every_event_can_be_applied(engine):
    engine.depart(0)
    rng = random.Random(9)
    ctx = events.EventContext(moving=True, region="plains", terrain="plains")
    for ev in content.events():
        events.apply_event(ev, engine.state, engine.background, rng, ctx)


# ------------------------------------------------------------------ rafting


def test_each_rapid_has_one_safe_channel():
    for rapid in rafting.make_rapids(random.Random(4)):
        assert sorted(rapid.danger.values()) == ["deadly", "rough", "safe"]
        assert rapid.describe().count(".") == 3


# ------------------------------------------------------------------ scoring


def test_only_arrivals_score(engine):
    assert scoring.score(engine.state, engine.background)[0] == 0
    engine.state.finished = True
    total, lines = scoring.score(engine.state, engine.background)
    assert total > 0
    assert len(lines) >= 5

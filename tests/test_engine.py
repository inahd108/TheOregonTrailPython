import pytest

from prairie_schooner import save, sim
from prairie_schooner.engine import Engine

from .conftest import NAMES


def travel_to_next(engine, max_days=60):
    for _ in range(max_days):
        report = engine.travel_day()
        if report.arrived or engine.state.over:
            return report
    raise AssertionError("never arrived")


def test_new_game_starts_in_independence():
    e = Engine.new_game("teacher", NAMES, 5, seed=1)
    assert e.landmark.id == "independence"
    assert e.state.inventory.cash == 500_00
    assert e.state.date.month == 5
    assert len(e.state.alive) == 5


def test_cannot_leave_without_oxen():
    e = Engine.new_game("teacher", NAMES, 4, seed=1)
    ok, why = e.can_depart(0)
    assert not ok and "oxen" in why
    with pytest.raises(RuntimeError):
        e.depart(0)


def test_travel_reaches_the_kansas_river(engine):
    engine.depart(0)
    report = travel_to_next(engine)
    assert report.arrived == "kansas_river"
    assert engine.state.at_landmark
    assert engine.state.total_miles == pytest.approx(100)
    assert engine.needs_crossing(0)


def test_crossing_takes_at_least_a_day(engine):
    engine.depart(0)
    travel_to_next(engine)
    date = engine.state.date
    result, report = engine.cross_river("ferry")
    assert engine.state.date > date
    assert result.severity in ("none", "minor", "moderate", "severe")


def test_resting_passes_days(engine):
    date = engine.state.date
    report = engine.rest(3)
    assert report.days <= 3
    assert (engine.state.date - date).days == report.days


def test_same_seed_same_game():
    a = sim.play(42, "average", "doctor")
    b = sim.play(42, "average", "doctor")
    assert a == b


def test_save_and_load_continue_identically(engine):
    engine.depart(0)
    for _ in range(5):
        engine.travel_day()
    save.save_game(engine)
    loaded = save.load_game()
    assert loaded.state == engine.state
    for _ in range(10):
        if engine.state.at_landmark:
            break
        a = engine.travel_day()
        b = loaded.travel_day()
        assert a.messages == b.messages
    assert loaded.state == engine.state


def test_toll_on_the_barlow_road():
    e = Engine.new_game("merchant", NAMES, 4, seed=1)
    e.buy("oxen", 3)
    e.state.location = "the_dalles"
    barlow = next(i for i, edge in enumerate(e.departure_options()) if edge.toll)
    assert e.toll(barlow) == 500 + 6 * 10
    cash = e.state.inventory.cash
    e.depart(barlow)
    assert e.state.inventory.cash == cash - 560


def test_rafting_reaches_oregon_city():
    e = Engine.new_game("merchant", NAMES, 4, seed=2)
    e.buy("food", 50)
    e.state.location = "the_dalles"
    raft = next(i for i, edge in enumerate(e.departure_options()) if edge.special == "raft")
    e.depart(raft)
    rapids, _ = e.raft_start()
    for rapid in rapids:
        safe = next(c for c, d in rapid.danger.items() if d == "safe")
        e.raft_run(rapid, safe)
        if e.state.over:
            break
    if not e.state.over:
        e.raft_finish()
    assert e.state.location == "oregon_city"
    assert e.state.finished


def test_stranded_party_can_buy_oxen():
    e = Engine.new_game("merchant", NAMES, 4, seed=4)
    e.buy("oxen", 1)
    e.buy("food", 100)
    e.depart(0)
    e.state.inventory.oxen = 0
    for _ in range(40):
        report = e.wait_for_help()
        if report.offer and report.offer.give_item == "oxen":
            ok, _ = e.accept_offer(report.offer)
            if ok:
                break
    assert e.state.inventory.oxen > 0 or e.state.over


def test_everyone_dying_ends_the_game(engine):
    engine.depart(0)
    for p in engine.state.party:
        p.health = 1
    engine.state.inventory.food = 0
    for _ in range(5):
        engine.travel_day()
    assert engine.state.game_over


@pytest.mark.parametrize("strategy", ["careful", "average", "reckless"])
@pytest.mark.parametrize("background", ["merchant", "teacher"])
def test_bots_finish_games_without_errors(strategy, background):
    for seed in range(15):
        result = sim.play(seed, strategy, background)
        assert result["won"] or result["reason"]


def test_a_sensible_player_usually_wins():
    wins = sum(sim.play(seed, "average", "doctor")["won"] for seed in range(60))
    assert wins >= 40

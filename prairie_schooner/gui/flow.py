"""The order of screens in the pygame version, written as generators.

Each ``yield`` shows a scene and receives the scene's result when the player is
done with it. This mirrors game.py (the terminal version) step by step, so the
two versions play the same game.
"""

from __future__ import annotations

from .. import content, save
from ..engine import INFO, DayReport, Engine
from ..rules import health, rafting
from ..rules.store import money, quantity
from ..state import PACES, RATIONS
from ..words import DEFAULT_NAMES, MONTHS, PACE_HELP, RATION_HELP, date_text
from .scenes import (CampScene, ChoiceScene, EndingScene, GraveScene, HuntScene, MapScene, MessageScene,
                     NamesScene, RapidScene, RiverScene, ScoresScene, StoreScene, SuppliesScene, TitleScene,
                     TravelScene)


class BackToTitle(Exception):
    pass


def root(app):
    """The whole program: the title screen, and whatever the player picks there."""
    while True:
        choice = yield TitleScene(save.has_save(), can_quit=app.can_quit)
        try:
            if choice == "new":
                yield from new_game(app)
            elif choice == "continue":
                try:
                    app.engine = save.load_game()
                except (OSError, ValueError, KeyError) as err:
                    yield MessageScene("Couldn't load", [("bad", f"That saved game could not be loaded: {err}")])
                    continue
                yield from play(app, app.engine, arrived=False)
            elif choice == "learn":
                yield from learn()
            elif choice == "scores":
                yield ScoresScene(save.high_scores())
            elif choice == "quit":
                return
        except BackToTitle:
            pass


# ======================================================================= new game


def new_game(app):
    backgrounds = list(content.backgrounds().values())
    i = yield ChoiceScene(
        "Who are you?",
        "Less money makes the journey harder, but your final score is multiplied.",
        [(f"{b.name}: ${b.cash:,}", f"{b.perk} Score x{b.multiplier:g}.") for b in backgrounds],
    )
    background = backgrounds[i].id
    names = yield NamesScene(app.rng.sample(DEFAULT_NAMES, 5), DEFAULT_NAMES, app.rng)
    months = list(MONTHS)
    i = yield ChoiceScene("When will you leave Independence?", None,
                          [(MONTHS[m][0], MONTHS[m][1]) for m in months])
    engine = Engine.new_game(background, names, months[i], seed=app.seed)
    app.engine = engine

    people = len(engine.state.alive)
    yield MessageScene("Doyle & Sons, Outfitters", [
        "Hiram Doyle wipes his hands on his apron and looks over your party.",
        f"\"Heading for Oregon? For {people} people I'd say three or four yoke of oxen, about "
        f"{people * 200:,} lb of food, {people * 2} sets of clothing, a few boxes of ammunition, a medicine kit "
        "or two, and a spare wheel, axle and tongue.\"",
        f"\"You have {money(engine.state.inventory.cash)} to spend. Prices only go up from here.\"",
    ])
    yield StoreScene(engine, "Doyle & Sons, Outfitters")
    yield from play(app, engine, arrived=False)


# ======================================================================== playing


def play(app, engine: Engine, arrived: bool):
    while not engine.state.over:
        if engine.state.at_landmark:
            yield from landmark(app, engine, arrived)
        else:
            yield from travel(app, engine)
        arrived = engine.state.at_landmark
    yield from ending(engine)


COMMON = [("Supplies", "supplies"), ("Map", "map"), ("Pace", "pace"), ("Rations", "rations"),
          ("Rest", "rest"), ("Hunt", "hunt")]


def landmark(app, engine: Engine, arrived: bool):
    if arrived and engine.state.finished:
        return
    while engine.state.at_landmark and not engine.state.over:
        lm = engine.landmark
        actions = [("Continue on", "continue")] + COMMON + [("Talk to people", "talk")]
        if lm.has_store:
            actions += [("Buy supplies", "store"), ("Trade", "trade")]
        if lm.river:
            actions.append(("Look at the river", "river"))
        actions.append(("Save and quit", "save"))
        action = yield CampScene(engine, actions)
        if action == "continue":
            yield from leave_landmark(app, engine)
        elif action == "talk":
            quote = engine.talk()
            if quote:
                yield MessageScene(quote[0], [f"\"{quote[1]}\""])
            else:
                yield MessageScene(lm.name, ["There is no one here to talk to."])
        elif action == "store":
            yield StoreScene(engine, f"{lm.name} store" if lm.id != content.route().start else "Doyle & Sons, Outfitters")
        elif action == "trade":
            offer = engine.trade_offer()
            if offer is None:
                yield MessageScene("Trading", ["Nobody else wants to trade today."])
            else:
                yield from trade(engine, offer)
        elif action == "river":
            yield RiverScene(engine)
        else:
            yield from common(app, engine, action)


def common(app, engine: Engine, action: str):
    s = engine.state
    if action == "supplies":
        yield SuppliesScene(engine)
    elif action == "map":
        yield MapScene(engine)
    elif action == "pace":
        i = yield ChoiceScene(f"Your pace is {s.pace}", "Change it to:",
                              [(p.capitalize(), PACE_HELP[p]) for p in PACES], cancel="Keep it")
        if i is not None:
            engine.set_pace(PACES[i])
    elif action == "rations":
        i = yield ChoiceScene(f"Your rations are {s.rations}", "Change them to:",
                              [(r.capitalize(), RATION_HELP[r]) for r in RATIONS], cancel="Keep them")
        if i is not None:
            engine.set_rations(RATIONS[i])
    elif action == "rest":
        i = yield ChoiceScene("Rest", "How many days will you rest?", [str(d) for d in range(1, 10)], cancel="Cancel")
        if i is not None:
            yield from show_report(engine, engine.rest(i + 1))
    elif action == "hunt":
        yield from hunt(app, engine)
    elif action == "save":
        path = save.save_game(engine)
        yield MessageScene("Saved", [("good", "Your journey is saved. Continue it from the title screen."),
                                     ("info", str(path))])
        raise BackToTitle


def travel(app, engine: Engine):
    if engine.state.inventory.oxen == 0:
        yield from trail_menu(app, engine)
        return
    report, stopped = yield TravelScene(engine, app.fast)
    if report is not None and report.notable:
        buttons = None if engine.state.over or engine.state.at_landmark else ["Keep going", "Stop here"]
        choice = yield from show_report(engine, report, buttons=buttons)
        stopped = stopped or choice == 1
    if engine.state.over or engine.state.at_landmark:
        return
    if stopped or engine.state.inventory.oxen == 0:
        yield from trail_menu(app, engine)


def trail_menu(app, engine: Engine):
    while not engine.state.over and not engine.state.at_landmark:
        stranded = engine.state.inventory.oxen == 0
        first = ("Wait for help", "wait") if stranded else ("Continue on", "continue")
        action = yield CampScene(engine, [first] + COMMON + [("Save and quit", "save")])
        if action == "continue":
            return
        if action == "wait":
            yield from show_report(engine, engine.wait_for_help(), title="Waiting by the trail")
            continue
        yield from common(app, engine, action)


def show_report(engine: Engine, report: DayReport, title: str | None = None, buttons=None):
    """Show what happened, bury the dead and handle any trade offer. Returns the button index."""
    choice = 0
    if report.messages:
        choice = yield MessageScene(title or date_text(engine.state.date), report.messages, buttons)
    for person in report.deaths:
        epitaph = yield GraveScene(person)
        if epitaph:
            person.epitaph = epitaph
    if report.offer and not engine.state.over:
        yield from trade(engine, report.offer)
    return choice


def trade(engine: Engine, offer):
    have = engine.state.inventory.get(offer.want_item)
    lines = [offer.describe(), ("info", f"You have {quantity(offer.want_item, have)}.")]
    if have < offer.want_amount:
        yield MessageScene("A trade", lines + [("bad", "You don't have enough to make the trade.")])
        return
    i = yield ChoiceScene("A trade", " ".join(t if isinstance(t, str) else t[1] for t in lines),
                          ["Trade", "No, thank you"])
    if i == 0:
        ok, msg = engine.accept_offer(offer)
        yield MessageScene("A trade", [("good" if ok else "bad", msg)])


# ===================================================================== landmarks


def leave_landmark(app, engine: Engine):
    options = engine.departure_options()
    index = 0
    if len(options) > 1:
        index = yield ChoiceScene("The trail divides", "Which way will you go?",
                                  [road_choice(e.label) for e in options], cancel="Stay here for now")
        if index is None:
            return
    ok, why = engine.can_depart(index)
    if not ok:
        yield MessageScene("You can't leave yet", [("bad", why)])
        return
    toll = engine.toll(index)
    if toll:
        i = yield ChoiceScene("Toll road", f"The toll is {money(toll)}. Pay it and go on?", ["Pay the toll", "Not yet"])
        if i != 0:
            return
    if engine.needs_crossing(index):
        crossed = yield from cross_river(engine)
        if not crossed or engine.state.over:
            return
    msgs = engine.depart(index)
    if msgs:
        yield MessageScene("On your way", msgs)
    if options[index].special == "raft":
        yield from raft(engine)


def road_choice(label: str) -> tuple[str, str]:
    """'Take the cutoff (shorter, but dry)' becomes ('Take the cutoff', 'Shorter, but dry.')."""
    if " (" in label and label.endswith(")"):
        name, detail = label[:-1].split(" (", 1)
        return name, detail[0].upper() + detail[1:] + "."
    return label, ""


def cross_river(engine: Engine):
    while not engine.state.over:
        method = yield RiverScene(engine)
        if method is None:
            return False
        if method == "wait":
            report = engine.wait_day()
            report.messages.insert(0, (INFO, "You camp by the river for a day."))
            yield from show_report(engine, report)
            continue
        cond = engine.river_conditions()
        if method == "ferry" and cond.ferry_cost > engine.state.inventory.cash:
            yield MessageScene("The ferry", [("bad", "You can't afford the ferry.")])
            continue
        result, report = engine.cross_river(method)
        style = "good" if result.severity == "none" else ("death" if result.drowned else "bad")
        outcome = DayReport(messages=[(style, m) for m in result.messages] + report.messages, deaths=report.deaths)
        yield from show_report(engine, outcome, title=engine.landmark.name)
        return True
    return True


def raft(engine: Engine):
    rapids, report = engine.raft_start()
    yield from show_report(engine, report, title="Building a raft")
    if engine.state.over:
        return
    yield MessageScene("Down the Columbia", [
        "You lash the wagon onto a raft of logs and push off into the current.",
        "Read each stretch of water and tap the channel you want to steer through.",
    ])
    for rapid in rapids:
        lane = yield RapidScene(rapid, len(rapids))
        result, report = engine.raft_run(rapid, rafting.CHANNELS[lane])
        style = "good" if result.outcome == "none" else ("death" if result.drowned else "bad")
        outcome = DayReport(messages=[(style, m) for m in result.messages] + report.messages, deaths=report.deaths)
        yield from show_report(engine, outcome, title=f"Rapid {rapid.number}")
        if engine.state.over:
            return
    engine.raft_finish()


def hunt(app, engine: Engine):
    if engine.state.inventory.ammo <= 0:
        yield MessageScene("Hunting", [("bad", "You have no ammunition to hunt with.")])
        return
    session, carried, left, report = yield HuntScene(engine, app.rng)
    lines = []
    if session.meat == 0:
        lines.append(("bad", "You come back empty-handed."))
    else:
        lines.append(("good", f"You bring back {carried} lb of meat."))
        if left:
            lines.append(("info", f"You had to leave {left} lb behind. There aren't enough of you fit to carry more."))
    report.messages[:0] = lines
    yield from show_report(engine, report, title="Back from the hunt")


# ======================================================================== endings


def ending(engine: Engine):
    s = engine.state
    save.delete_save()
    total, lines = engine.score()
    high = s.finished and save.qualifies(total)
    if high:
        save.add_high_score(s.leader.name, total, engine.background.name)
    yield EndingScene(engine, lines, total, high)
    if s.finished:
        yield ScoresScene(save.high_scores())


def learn():
    pages = [
        ("The journey", [
            "In 1849 the Oregon Trail ran about 2,000 miles from Independence, Missouri, to the Willamette Valley "
            "in Oregon. Families crossed prairie, mountains and desert in wagons pulled by oxen, walking most of "
            "the way beside them.",
            "Most parties left in April or May, once the grass was up to feed the oxen, and aimed to cross the "
            "Blue Mountains before the first snow. The trip took four to six months.",
        ]),
        ("How to play", [
            "Buy oxen, food, clothing, ammunition, medicine and spare parts before you leave. Forts sell more, "
            "but prices rise the farther west you go.",
            "Choose your pace and food rations. Faster travel and smaller rations save time and food, but wear "
            "people down and make illness more likely. Rest when people are sick.",
            "Hunt when food runs low by tapping the animals. Each healthy person can carry about 50 lb of meat.",
            "At rivers, check the depth. Fording is free but risky in deep water. Caulking works in deep, slow "
            "water. Ferries are safest but cost money.",
        ]),
        ("Dangers", [
            "Disease killed more travelers than anything else. Cholera was the worst, spreading at crowded "
            "campsites along the Platte River. Accidents, drowning, cold and hunger took many more.",
            "Many emigrants were helped by Native peoples along the way: Shoshone, Cayuse, Nez Perce and others "
            "traded food and horses, guided wagon trains and helped them across rivers.",
        ]),
    ]
    for title, paragraphs in pages:
        yield MessageScene(title, paragraphs, size=24)

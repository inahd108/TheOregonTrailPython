"""The terminal version of the game: every screen and the flow between them."""

from __future__ import annotations

import datetime as dt
import random

from rich.live import Live
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from . import content, save
from .engine import DEATH, INFO, DayReport, Engine
from .rules import health, rafting, river, travel
from .rules.store import money, quantity, wagon_weight
from .state import PACES, RATIONS, WAGON_CAPACITY, Person
from .ui import art
from .ui.console import QuitGame, Terminal

DEFAULT_NAMES = [
    "Ada", "Ben", "Clara", "Daniel", "Eliza", "Frank", "Grace", "Henry", "Ida", "Jacob",
    "Kate", "Levi", "Mary", "Nathan", "Olive", "Peter", "Ruth", "Samuel", "Tessa", "Will",
]

MONTHS = {
    3: ("March", "Early. Cold nights, muddy roads and thin grass for the oxen."),
    4: ("April", "A good time to leave. The new grass is coming up."),
    5: ("May", "The most popular month. Crowded trails, but plenty of grass."),
    6: ("June", "Getting late. You may meet snow in the mountains."),
    7: ("July", "Very late. A hard race against winter."),
}

PACE_HELP = {
    "steady": "About 8 hours a day. Easy on people and oxen.",
    "strenuous": "10 to 12 hours a day. Faster, but tiring.",
    "grueling": "From first light to dark. Fastest, but it wears everyone down and breaks things.",
}
RATION_HELP = {
    "full": "3 lb of food a person each day. Keeps everyone strong.",
    "light": "2 lb a person each day. Food lasts longer, but people slowly weaken.",
    "scant": "1 lb a person each day. People weaken quickly and fall ill more easily.",
}

KIND_STYLE = {"good": "good", "bad": "bad", "death": "death", "warn": "warn", "info": "info"}


class BackToTitle(Exception):
    """Leave the current game and return to the title screen."""


def date_text(d: dt.date) -> str:
    return f"{d:%B} {d.day}, {d.year}"


class TerminalGame:
    def __init__(self, term: Terminal, seed: int | None = None):
        self.t = term
        self.seed = seed
        self.engine: Engine | None = None
        self.ui_rng = random.Random(seed)  # for screen-only randomness, like the hunting pause

    @property
    def e(self) -> Engine:
        assert self.engine is not None
        return self.engine

    # ================================================================ title

    def run(self) -> None:
        try:
            while True:
                if not self.title_screen():
                    break
        except QuitGame:
            pass
        self.t.blank()
        self.t.say("Safe travels.", "accent")

    def title_screen(self) -> bool:
        t = self.t
        t.clear()
        t.print(Text(art.SMALL_TITLE if t.narrow else art.TITLE, style="title"))
        t.say("    A journey on the Oregon Trail, 1849", "accent")
        t.blank()
        options = ["Start a new journey"]
        actions = [self.new_game]
        if save.has_save():
            options.append("Continue your saved journey")
            actions.append(self.continue_game)
        options += ["Learn about the trail", "See the high scores", "Quit"]
        actions += [self.learn_screen, self.high_scores_screen, None]
        choice = t.choose("What would you like to do?", options)
        action = actions[choice]
        if action is None:
            return False
        try:
            action()
        except BackToTitle:
            pass
        return True

    def continue_game(self) -> None:
        try:
            self.engine = save.load_game()
        except (OSError, ValueError, KeyError) as err:
            self.t.say(f"That saved game could not be loaded: {err}", "bad")
            self.t.pause()
            return
        self.play(arrived=False)

    # ================================================================ setup

    def new_game(self) -> None:
        t = self.t
        t.clear()
        t.heading("A new journey")
        t.say("It is 1849. Thousands of families are heading west on the Oregon Trail, "
              "2,000 miles from Missouri to the green Willamette Valley in Oregon.")
        t.say("You will lead a wagon party of five. Buy your supplies wisely, look after your "
              "people, and get to Oregon before the snow.")
        t.blank()

        background_id = self.choose_background()
        names = self.choose_names()
        month = self.choose_month()
        self.engine = Engine.new_game(background_id, names, month, seed=self.seed)

        self.show_landmark_arrival()
        self.outfitter_intro()
        self.store_screen()
        self.play(arrived=False)

    def choose_background(self) -> str:
        t = self.t
        backgrounds = list(content.backgrounds().values())
        if t.narrow:
            t.say("Who are you?", "heading")
            for i, b in enumerate(backgrounds, 1):
                t.print(f"  [key]{i}.[/] [text]{b.name}[/]  [accent]${b.cash:,}[/]  [muted]score x{b.multiplier:g}[/]")
                t.say(f"     {b.perk}", "muted")
            t.say("Less money makes the journey harder, but your final score is multiplied.", "muted")
            while True:
                answer = t.ask("Choose your background (1-4):")
                if answer.isdigit() and 1 <= int(answer) <= len(backgrounds):
                    return backgrounds[int(answer) - 1].id
        table = Table(title="Who are you?", title_style="heading", border_style="accent", header_style="accent")
        table.add_column("#", style="key")
        table.add_column("Background", style="text")
        table.add_column("Money", style="text", justify="right")
        table.add_column("Perk", style="text")
        table.add_column("Score", style="muted", justify="right")
        for i, b in enumerate(backgrounds, 1):
            table.add_row(str(i), b.name, f"${b.cash:,}", b.perk, f"x{b.multiplier:g}")
        t.print(table)
        t.say("Less money makes the journey harder, but your final score is multiplied.", "muted")
        while True:
            answer = t.ask("Choose your background (1-4):")
            if answer.isdigit() and 1 <= int(answer) <= len(backgrounds):
                return backgrounds[int(answer) - 1].id

    def choose_names(self) -> list[str]:
        t = self.t
        t.blank()
        defaults = self.ui_rng.sample(DEFAULT_NAMES, 5)
        names = []
        labels = ["What is your name, wagon leader?"] + [f"Name of companion {i}?" for i in range(1, 5)]
        for label, default in zip(labels, defaults):
            answer = t.ask(f"{label} [muted](Enter for {default})[/]")
            # Square brackets would be read as color codes, so swap them out.
            answer = answer.replace("[", "(").replace("]", ")").strip()[:20]
            names.append(answer or default)
        return names

    def choose_month(self) -> int:
        t = self.t
        t.blank()
        t.say("When will you leave Independence?", "heading")
        months = list(MONTHS)
        choice = t.choose("Choose a month:", [f"{MONTHS[m][0]}: {MONTHS[m][1]}" for m in months])
        return months[choice]

    def outfitter_intro(self) -> None:
        t = self.t
        people = len(self.e.state.alive)
        t.clear()
        t.heading("Doyle & Sons, Outfitters")
        t.say("Hiram Doyle wipes his hands on his apron and looks over your party.", "accent")
        t.blank()
        t.say(f"\"Heading for Oregon, are you? Then you'll want a proper outfit. For {people} people I'd say:\"")
        t.say("  - three or four yoke of oxen to pull the wagon,")
        t.say(f"  - about {people * 200:,} lb of food,")
        t.say(f"  - {people * 2} sets of clothing for the mountains,")
        t.say("  - a few boxes of ammunition for hunting,")
        t.say("  - a medicine kit or two,")
        t.say("  - and a spare wheel, axle and tongue.")
        t.blank()
        t.say(f"\"You have {money(self.e.state.inventory.cash)} to spend. Prices only go up from here, "
              "so buy what you need now.\"")
        t.blank()
        t.pause()

    # ================================================================ main loop

    def play(self, arrived: bool) -> None:
        e = self.e
        while not e.state.over:
            if e.state.at_landmark:
                self.landmark_screen(arrived)
            else:
                self.travel()
            arrived = e.state.at_landmark
        self.ending()

    # ============================================================== status

    def status_table(self) -> Table:
        s = self.e.state
        food_days = travel.days_of_food(s)
        food = f"{s.inventory.food:,} lb" + (f" ({food_days:.0f} days)" if food_days != float("inf") else "")
        if self.e.state.at_landmark:
            where = ("Location", self.e.landmark.name)
        else:
            where = ("Next stop", f"{self.e.heading.name}, {self.e.miles_to_next():.0f} miles")
        rows = [
            ("Date", date_text(s.date)),
            ("Weather", f"{s.weather.label} ({s.weather.temp}°F)"),
            ("Health", health.health_label(health.party_health(s))),
            ("Food", food),
            where,
            ("Miles traveled", f"{s.total_miles:,.0f}"),
            ("Pace", s.pace.capitalize()),
            ("Rations", s.rations.capitalize()),
        ]
        table = Table.grid(padding=(0, 2 if self.t.narrow else 3))
        if self.t.narrow:
            # One label and value per line, so nothing wraps on a phone.
            table.add_column(style="accent")
            table.add_column(style="text")
            for row in rows:
                table.add_row(*row)
            return table
        table.add_column(style="accent")
        table.add_column(style="text")
        table.add_column(style="accent")
        table.add_column(style="text")
        for left, right in zip(rows[::2], rows[1::2]):
            table.add_row(*left, *right)
        return table

    def status_panel(self, title: str = "") -> Panel:
        return Panel(self.status_table(), title=title or None, border_style="accent", title_align="left")

    def travel_view(self, note: str = "") -> Panel:
        s = self.e.state
        width = max(20, min(60, self.t.width - 4))
        scene = Text("\n".join(art.travel_scene(self.e.terrain, s.days_on_trail, width)), style="accent")
        parts = Table.grid()
        parts.add_row(scene)
        parts.add_row(self.status_table())
        parts.add_row(Text(note or "Press Enter to stop and open the menu.", style="muted"))
        return Panel(parts, title="On the trail", border_style="accent", title_align="left")

    def show_messages(self, report: DayReport, title: str | None = None) -> None:
        if not report.messages:
            return
        lines = Text()
        for style, msg in report.messages:
            if lines:
                lines.append("\n")
            lines.append(msg, style=KIND_STYLE.get(style, "text"))
        self.t.print(Panel(lines, title=title or date_text(self.e.state.date), border_style="accent", title_align="left"))

    def after_report(self, report: DayReport, title: str | None = None) -> None:
        """Show what happened, bury the dead and handle any trade offer."""
        self.show_messages(report, title)
        for person in report.deaths:
            self.burial_screen(person)
        if report.offer and not self.e.state.over:
            self.offer_screen(report.offer)

    # ============================================================== travel

    def travel(self) -> None:
        e = self.e
        t = self.t
        t.clear()
        report = DayReport()
        stopped_by_player = False

        if t.delay > 0:
            with Live(self.travel_view(), console=t.console, refresh_per_second=8, transient=False) as live:
                while True:
                    report = e.travel_day()
                    note = next((m for s, m in report.messages if s == INFO), "")
                    live.update(self.travel_view(note))
                    if report.notable or e.state.over or e.state.at_landmark:
                        break
                    t.sleep(t.delay)
                    if t.key_pressed():
                        stopped_by_player = True
                        break
        else:
            while True:
                report = e.travel_day()
                if report.notable or e.state.over or e.state.at_landmark:
                    break
            t.print(self.travel_view())

        if report.notable:
            self.after_report(report)
        if e.state.over:
            t.pause()
            return
        if e.state.at_landmark:
            if not stopped_by_player and report.notable:
                t.pause()
            return
        self.trail_menu()

    def trail_menu(self) -> None:
        e = self.e
        t = self.t
        while not e.state.over and not e.state.at_landmark:
            t.blank()
            stranded = e.state.inventory.oxen == 0
            options = ["Wait for another wagon party (you have no oxen)" if stranded else "Continue on the trail",
                       "Check supplies", "Look at the map", "Change pace", "Change food rations",
                       "Stop to rest", "Go hunting", "Save and quit to the title screen"]
            choice = t.choose("What would you like to do?", options)
            if choice == 0:
                if stranded:
                    report = e.wait_for_help()
                    self.after_report(report)
                    continue
                return
            self.common_action(choice)
            if choice in (1, 2):
                t.clear()
                t.print(self.status_panel())

    def common_action(self, choice: int) -> None:
        """Menu actions shared by the trail menu and landmark menu (same numbering)."""
        if choice == 1:
            self.supplies_screen()
        elif choice == 2:
            self.map_screen()
        elif choice == 3:
            self.pace_screen()
        elif choice == 4:
            self.rations_screen()
        elif choice == 5:
            self.rest_screen()
        elif choice == 6:
            self.hunt_screen()
        elif choice == 7:
            self.save_and_quit()

    # ============================================================ landmarks

    def show_landmark_arrival(self) -> None:
        e = self.e
        lm = e.landmark
        t = self.t
        t.clear()
        body = Table.grid()
        body.add_row(Text("\n".join(art.KIND_ART.get(lm.kind, art.KIND_ART["landmark"])), style="accent"))
        body.add_row(Text(""))
        body.add_row(Text(lm.description, style="text"))
        t.print(Panel(body, title=f"{lm.name}  -  {date_text(e.state.date)}", border_style="accent", title_align="left"))

    def landmark_screen(self, arrived: bool) -> None:
        e = self.e
        t = self.t
        if arrived:
            self.show_landmark_arrival()
            if e.state.finished:
                return
            t.pause()
        lm = e.landmark
        while e.state.at_landmark and not e.state.over:
            t.clear()
            t.print(self.status_panel(lm.name))
            options = ["Continue on the trail", "Check supplies", "Look at the map", "Change pace",
                       "Change food rations", "Rest here", "Go hunting", "Save and quit to the title screen",
                       "Talk to people"]
            if lm.has_store:
                options += ["Buy supplies", "Trade with other travelers"]
            if lm.river:
                options.append("Look at the river")
            choice = t.choose("What would you like to do?", options)
            label = options[choice]
            if choice == 0:
                self.leave_landmark()
            elif choice <= 7:
                self.common_action(choice)
            elif label == "Talk to people":
                self.talk_screen()
            elif label == "Buy supplies":
                self.store_screen()
            elif label == "Trade with other travelers":
                self.trade_screen()
            elif label == "Look at the river":
                self.show_river(e.river_conditions())
                t.pause()

    def leave_landmark(self) -> None:
        e = self.e
        t = self.t
        options = e.departure_options()
        index = 0
        if len(options) > 1:
            t.blank()
            t.say("The trail divides here.", "heading")
            choice = t.choose("Which way will you go?", [edge.label for edge in options], back="Stay here for now")
            if choice is None:
                return
            index = choice
        ok, why = e.can_depart(index)
        if not ok:
            t.say(why, "bad")
            t.pause()
            return
        toll = e.toll(index)
        if toll and not t.ask_yes(f"The toll is {money(toll)}. Pay it and go on?"):
            return
        if e.needs_crossing(index):
            if not self.river_screen():
                return
            if e.state.over:
                return
        for msg in e.depart(index):
            t.say(msg)
        if options[index].special == "raft":
            self.rafting_screen()

    def talk_screen(self) -> None:
        quote = self.e.talk()
        if quote is None:
            self.t.say("There is no one here to talk to.", "muted")
        else:
            who, said = quote
            self.t.print(Panel(Text(f"\"{said}\"", style="text"), title=who, border_style="accent", title_align="left"))
        self.t.pause()

    # ============================================================== rivers

    def show_river(self, cond: river.RiverConditions) -> None:
        e = self.e
        table = Table.grid(padding=(0, 3))
        table.add_column(style="accent")
        table.add_column(style="text")
        table.add_row("Weather", f"{e.state.weather.label} ({e.state.weather.temp}°F)")
        table.add_row("Width", f"{cond.width:,} feet")
        table.add_row("Depth", f"{cond.depth:.1f} feet")
        table.add_row("Current", cond.current)
        table.add_row("Ferry", river.ferry_text(cond))
        body = Table.grid()
        body.add_row(Text("\n".join(art.KIND_ART["river"]), style="accent"))
        body.add_row(table)
        body.add_row(Text(river.advice(cond), style="muted"))
        self.t.print(Panel(body, title=f"{e.landmark.name}  -  {date_text(e.state.date)}",
                           border_style="accent", title_align="left"))

    def river_screen(self) -> bool:
        """Cross the river. Returns False if the player decides not to cross yet."""
        e = self.e
        t = self.t
        while not e.state.over:
            t.clear()
            cond = e.river_conditions()
            self.show_river(cond)
            options = ["Ford the river (drive the wagon through)", "Caulk the wagon and float it across"]
            methods = ["ford", "caulk"]
            if cond.has_ferry:
                options.append(f"Take the ferry ({money(cond.ferry_cost)})")
                methods.append("ferry")
            options.append("Wait a day to see if the river changes")
            methods.append("wait")
            choice = t.choose("How will you cross?", options, back="Not yet")
            if choice is None:
                return False
            method = methods[choice]
            if method == "wait":
                report = e.wait_day()
                report.messages.insert(0, (INFO, "You camp by the river for a day."))
                self.after_report(report)
                t.pause()
                continue
            if method == "ferry" and cond.ferry_cost > e.state.inventory.cash:
                t.say("You can't afford the ferry.", "bad")
                t.pause()
                continue
            result, report = e.cross_river(method)
            style = "good" if result.severity == "none" else ("death" if result.drowned else "bad")
            outcome = DayReport(messages=[(style, m) for m in result.messages] + report.messages,
                                deaths=report.deaths)
            self.after_report(outcome)
            t.pause()
            return True
        return True

    # ============================================================= rafting

    def rafting_screen(self) -> None:
        e = self.e
        t = self.t
        t.clear()
        t.heading("Down the Columbia")
        rapids, report = e.raft_start()
        self.after_report(report)
        if e.state.over:
            return
        t.say("You lash the wagon onto a raft of logs and push off into the current. "
              "Read each stretch of water carefully and choose your channel.")
        t.pause()
        for rapid in rapids:
            t.clear()
            t.heading(f"Rapid {rapid.number} of {len(rapids)}")
            t.say(rapid.describe())
            t.blank()
            choice = t.choose("Which way will you steer?", ["Left", "Center", "Right"])
            result, report = e.raft_run(rapid, rafting.CHANNELS[choice])
            style = "good" if result.outcome == "none" else ("death" if result.drowned else "bad")
            self.after_report(DayReport(messages=[(style, m) for m in result.messages] + report.messages,
                                        deaths=report.deaths))
            t.pause()
            if e.state.over:
                return
        e.raft_finish()

    # =============================================================== store

    def store_screen(self) -> None:
        e = self.e
        t = self.t
        lm = e.landmark
        ids = list(content.items())
        while True:
            t.clear()
            title = "Doyle & Sons, Outfitters" if lm.id == content.route().start else f"{lm.name} store"
            table = Table(title=title, title_style="heading", border_style="accent", header_style="accent")
            table.add_column("#", style="key")
            table.add_column("Item", style="text")
            if not t.narrow:
                table.add_column("Sold by the", style="text")
            table.add_column("Price", style="text", justify="right")
            table.add_column("You have", style="text", justify="right")
            for i, item_id in enumerate(ids, 1):
                item = content.items()[item_id]
                have = e.state.inventory.get(item_id)
                if t.narrow:
                    table.add_row(str(i), item.name, money(e.unit_price(item_id)),
                                  f"{have:,} lb" if item_id == "food" else f"{have:,}")
                else:
                    table.add_row(str(i), item.name, item.unit, money(e.unit_price(item_id)),
                                  quantity(item_id, have))
            t.print(table)
            gap = "\n" if t.narrow else "    "
            t.say(f"Money: {money(e.state.inventory.cash)}{gap}"
                  f"Wagon load: {wagon_weight(e.state.inventory):,.0f} of {WAGON_CAPACITY:,} lb", "accent")
            if t.narrow:
                t.say("Prices are for a yoke of 2 oxen, 10 lb of food, a box of 20 cartridges, "
                      "or one of anything else.", "muted")
            answer = t.ask("Which item would you like to buy? (number, or Enter to leave the store)")
            if answer == "":
                if lm.id == content.route().start and e.state.inventory.oxen == 0:
                    t.say("You'll need oxen before you can leave Independence. You can come back to the store "
                          "from the town menu.", "warn")
                    t.pause()
                return
            if not (answer.isdigit() and 1 <= int(answer) <= len(ids)):
                continue
            item_id = ids[int(answer) - 1]
            item = content.items()[item_id]
            most = e.max_units(item_id)
            t.say(item.advice, "muted")
            if most == 0:
                t.say("You can't buy any more of that: you're out of money or out of room.", "bad")
                t.pause()
                continue
            units = t.ask_int(f"How many? Sold by the {item.unit}. You can buy up to {most}.", 0, most)
            if units:
                ok, msg = e.buy(item_id, units)
                t.say(msg, "good" if ok else "bad")
                t.pause()

    def trade_screen(self) -> None:
        offer = self.e.trade_offer()
        if offer is None:
            self.t.say("Nobody else wants to trade today.", "muted")
            self.t.pause()
            return
        self.offer_screen(offer)

    def offer_screen(self, offer) -> None:
        t = self.t
        t.say(offer.describe(), "accent")
        have = self.e.state.inventory.get(offer.want_item)
        t.say(f"You have {quantity(offer.want_item, have)}.", "muted")
        if have < offer.want_amount:
            t.say("You don't have enough to make the trade.", "muted")
            t.pause()
            return
        if t.ask_yes("Will you trade?", default=False):
            ok, msg = self.e.accept_offer(offer)
            t.say(msg, "good" if ok else "bad")
            t.pause()

    # ============================================================= screens

    def supplies_screen(self) -> None:
        e = self.e
        s = e.state
        t = self.t
        t.clear()
        inv = s.inventory
        table = Table(title="Supplies", title_style="heading", border_style="accent", header_style="accent")
        table.add_column("Item", style="text")
        table.add_column("Amount", style="text", justify="right")
        oxen = f"{inv.oxen}" + (f" ({len(s.lame_oxen)} lame)" if s.lame_oxen else "")
        table.add_row("Oxen", oxen)
        table.add_row("Food", f"{inv.food:,} lb")
        table.add_row("Clothing", f"{inv.clothing} sets")
        table.add_row("Ammunition", f"{inv.ammo} cartridges")
        table.add_row("Medicine kits", str(inv.medicine))
        table.add_row("Spare wheels", str(inv.wheel))
        table.add_row("Spare axles", str(inv.axle))
        table.add_row("Spare tongues", str(inv.tongue))
        table.add_row("Money", money(inv.cash))
        table.add_row("Wagon load", f"{wagon_weight(inv):,.0f} of {WAGON_CAPACITY:,} lb")

        people = Table(title="Your party", title_style="heading", border_style="accent", header_style="accent")
        people.add_column("Name", style="text")
        people.add_column("Health", style="text")
        people.add_column("Condition", style="text")
        for p in s.party:
            if p.alive:
                condition = content.illnesses()[p.illness].name if p.illness else "-"
                people.add_row(p.name, health.health_label(p.health), condition)
            else:
                people.add_row(f"[muted]{p.name}[/]", "[muted]died[/]", f"[muted]{p.cause_of_death}[/]")
        if t.narrow:
            t.print(table)
            t.print(people)
        else:
            grid = Table.grid(padding=(0, 4))
            grid.add_row(table, people)
            t.print(grid)
        if health.is_cold(s):
            t.say("You don't have enough clothing for this cold.", "warn")
        t.pause()

    def map_screen(self) -> None:
        e = self.e
        s = e.state
        t = self.t
        t.clear()
        table = Table(title="Your route", title_style="heading", border_style="accent", header_style="accent")
        table.add_column("", style="key", width=2)
        table.add_column("Landmark", style="text")
        table.add_column("", style="muted")
        for lid in s.path:
            here = lid == s.location and s.at_landmark
            table.add_row(">" if here else "+", content.route()[lid].name, "you are here" if here else "passed")
        if not s.at_landmark:
            table.add_row(">", f"[accent]{s.edge_progress:.0f} miles past {e.landmark.name}[/]",
                          f"{e.miles_to_next():.0f} miles to go")
        # Show the road ahead, following the first fork at each choice.
        lid = e.edge.to if e.edge else (e.landmark.next[0].to if e.landmark.next else None)
        forks_noted = s.at_landmark and len(e.landmark.next) > 1
        while lid:
            lm = content.route()[lid]
            table.add_row(" ", f"[muted]{lm.name}[/]", "route choice ahead" if len(lm.next) > 1 else "")
            lid = lm.next[0].to if lm.next else None
        t.print(table)
        if forks_noted:
            t.say("The trail divides here. You'll choose your way when you leave.", "muted")
        t.say(f"You have come {s.total_miles:,.0f} miles. About {e.miles_to_goal():,.0f} miles to go.", "accent")
        t.pause()

    def pace_screen(self) -> None:
        t = self.t
        t.blank()
        options = [f"{p.capitalize()}: {PACE_HELP[p]}" for p in PACES]
        choice = t.choose(f"Your pace is {self.e.state.pace}. Change it to:", options, back="Keep it")
        if choice is not None:
            self.e.set_pace(PACES[choice])

    def rations_screen(self) -> None:
        t = self.t
        t.blank()
        options = [f"{r.capitalize()}: {RATION_HELP[r]}" for r in RATIONS]
        choice = t.choose(f"Your rations are {self.e.state.rations}. Change them to:", options, back="Keep them")
        if choice is not None:
            self.e.set_rations(RATIONS[choice])

    def rest_screen(self) -> None:
        t = self.t
        days = t.ask_int("How many days will you rest? (1-9, or Enter to cancel)", 1, 9)
        if not days:
            return
        report = self.e.rest(days)
        self.after_report(report)
        t.pause()

    # ============================================================= hunting

    def hunt_screen(self) -> None:
        e = self.e
        t = self.t
        t.clear()
        t.heading("Hunting")
        session = e.hunt_start()
        if session is None:
            t.say("You have no ammunition to hunt with.", "bad")
            t.pause()
            return
        t.say(f"You take your rifle and {e.state.inventory.ammo} cartridges and head out.")
        t.say("When you see [key]FIRE![/key], press Enter as fast as you can. "
              "Press too soon and the animal runs off.", "muted")
        if e.state.hunts.get(e.hunt_key):
            t.say("You've hunted around here before. Game is getting scarce.", "warn")
        t.blank()
        for animal in session.encounters:
            if e.state.inventory.ammo <= 0:
                t.say("You're out of ammunition.", "bad")
                break
            size = "big" if animal.meat >= 150 else ("good-sized" if animal.meat >= 40 else "small")
            t.say(f"You spot a {animal.name} ({size} game).", "accent")
            if not t.ask_yes("Take a shot?"):
                continue
            t.say("Steady...", "muted")
            t.flush_input()
            t.sleep(self.ui_rng.uniform(1.0, 3.0))
            t.console.print("[key]FIRE![/key] ", end="")
            start = t.clock()
            t.read()
            reaction = t.clock() - start
            result = e.hunt_shoot(session, animal, reaction)
            timing = "" if result.spooked else f" [muted]({reaction:.2f} s)[/]"
            t.say(result.message + timing, "good" if result.hit else "bad")
            t.blank()
        carried, left, report = e.hunt_end(session)
        if session.meat == 0:
            t.say("You come back empty-handed.", "bad")
        else:
            t.say(f"You bring back {carried} lb of meat.", "good")
            if left:
                t.say(f"You had to leave {left} lb behind. There aren't enough of you fit to carry more.", "muted")
        self.after_report(report)
        t.pause()

    # ======================================================= death and end

    def burial_screen(self, person: Person) -> None:
        t = self.t
        died = dt.date.fromisoformat(person.death_date)
        stone = art.gravestone(person.name, f"{died:%b} {died.day}, {died.year}", person.cause_of_death or "")
        t.print(Text("\n".join(stone), style="muted"))
        t.say(f"{person.name} is buried {self._place_phrase(person.death_place)}.", "muted")
        epitaph = t.ask("Words for the grave marker? (Enter to skip)")
        if epitaph:
            person.epitaph = epitaph[:60]

    @staticmethod
    def _place_phrase(place: str | None) -> str:
        if not place:
            return "beside the trail"
        return place if place.startswith("on the trail") else f"at {place}"

    def ending(self) -> None:
        e = self.e
        s = e.state
        t = self.t
        save.delete_save()
        t.clear()
        if s.finished:
            self.show_landmark_arrival()
            t.say(f"You reached Oregon City on {date_text(s.date)}, after {s.days_on_trail} days on the trail.",
                  "good")
            survivors = ", ".join(p.name for p in s.alive)
            t.say(f"Arrived safely: {survivors}.")
            lost = [p for p in s.party if not p.alive]
            if lost:
                t.say("Lost along the way: " + ", ".join(f"{p.name} ({p.cause_of_death})" for p in lost) + ".",
                      "muted")
            total, lines = e.score()
            table = Table(title="Your score", title_style="heading", border_style="accent", header_style="accent")
            table.add_column("", style="text")
            table.add_column("Points", style="text", justify="right")
            for label, points in lines:
                table.add_row(label, str(points))
            table.add_row(f"x{e.background.multiplier:g} for the {e.background.name.lower()}", "")
            table.add_row("[heading]Total[/]", f"[heading]{total:,}[/]")
            t.print(table)
            if save.qualifies(total):
                t.say("That's a high score!", "good")
                save.add_high_score(s.leader.name, total, e.background.name)
            t.pause()
            self.high_scores_screen()
        else:
            t.heading("The end of the trail")
            t.say(s.game_over or "", "death")
            leader = s.leader
            if not leader.alive and leader.death_date:
                died = dt.date.fromisoformat(leader.death_date)
                stone = art.gravestone(leader.name, f"{died:%b} {died.day}, {died.year}", leader.epitaph or "")
                t.print(Text("\n".join(stone), style="muted"))
            t.say(f"You traveled {s.total_miles:,.0f} miles in {s.days_on_trail} days.", "muted")
            t.pause()

    def save_and_quit(self) -> None:
        path = save.save_game(self.e)
        self.t.say(f"Your journey is saved ({path}).", "good")
        self.t.pause()
        raise BackToTitle

    # ============================================================== extras

    def high_scores_screen(self) -> None:
        t = self.t
        t.clear()
        table = Table(title="Pioneers of the trail", title_style="heading", border_style="accent", header_style="accent")
        table.add_column("#", style="key")
        table.add_column("Name", style="text")
        table.add_column("Background", style="text")
        table.add_column("Score", style="text", justify="right")
        for i, row in enumerate(save.high_scores(), 1):
            table.add_row(str(i), row["name"], row.get("background", ""), f"{row['score']:,}")
        t.print(table)
        t.pause()

    def learn_screen(self) -> None:
        t = self.t
        pages = [
            ("The journey", [
                "In 1849 the Oregon Trail ran about 2,000 miles from Independence, Missouri, to the "
                "Willamette Valley in Oregon. Families crossed prairie, mountains and desert in wagons "
                "pulled by oxen, walking most of the way beside them.",
                "Most parties left in April or May, once the grass was up to feed the oxen, and aimed to "
                "cross the Blue Mountains before the first snow. The trip took four to six months.",
            ]),
            ("How to play", [
                "Buy oxen, food, clothing, ammunition, medicine and spare parts before you leave. Forts "
                "along the way sell more, but prices rise the farther west you go.",
                "On the trail, choose your pace and your food rations. Faster travel and smaller rations "
                "save time and food, but wear people down and make illness more likely.",
                "Stop to rest when people are sick. Hunt when food runs low, but you can only carry back "
                "about 50 lb of meat for each healthy person.",
                "At rivers, check the depth. Fording is free but risky in deep water. Caulking the wagon "
                "works in deep, slow water. Ferries are safest but cost money.",
            ]),
            ("Dangers", [
                "Disease killed more travelers than anything else. Cholera was the worst, spreading at "
                "crowded campsites along the Platte River. Accidents, drowning, cold and hunger took many "
                "more.",
                "Many emigrants were helped by Native peoples along the way: Shoshone, Cayuse, Nez Perce "
                "and others traded food and horses, guided wagon trains and helped them across rivers.",
            ]),
        ]
        for title, paragraphs in pages:
            t.clear()
            t.heading(title)
            for paragraph in paragraphs:
                t.say(paragraph)
                t.blank()
            t.pause()

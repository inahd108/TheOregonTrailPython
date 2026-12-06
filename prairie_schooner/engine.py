"""The game engine: runs days and applies the rules. No printing, no input.

The terminal UI (and the tests, and the balance simulator) all drive the game
through this class.
"""

from __future__ import annotations

import datetime as dt
import random
from dataclasses import dataclass, field

from . import content
from .content import Edge, Landmark
from .rules import events as ev_rules
from .rules import health, hunting, rafting, river, scoring, store, travel
from .state import GameState, Inventory, Person

GAME_YEAR = 1849
MAX_DAYS = 400            # nobody survives a second winter on the trail
MAX_STRANDED_DAYS = 30
FOOD_WARNING_DAYS = 4

# Message styles. Anything but INFO stops automatic travel so the player sees it.
INFO, GOOD, BAD, DEATH, WARN = "info", "good", "bad", "death", "warn"


@dataclass
class DayReport:
    messages: list[tuple[str, str]] = field(default_factory=list)   # (style, text)
    miles: float = 0.0
    arrived: str | None = None
    deaths: list[Person] = field(default_factory=list)
    offer: store.TradeOffer | None = None
    days: int = 0

    def add(self, style: str, *texts: str) -> None:
        self.messages.extend((style, t) for t in texts if t)

    def merge(self, other: "DayReport") -> None:
        self.messages.extend(other.messages)
        self.miles += other.miles
        self.arrived = other.arrived or self.arrived
        self.deaths.extend(other.deaths)
        self.offer = other.offer or self.offer
        self.days += other.days

    @property
    def notable(self) -> bool:
        return bool(self.arrived or self.offer or self.deaths or any(s != INFO for s, _ in self.messages))


class Engine:
    def __init__(self, state: GameState, rng: random.Random | None = None):
        self.state = state
        self.rng = rng or random.Random()
        self.route = content.route()
        self.background = content.backgrounds()[state.background]
        self._river: tuple[dt.date, str, river.RiverConditions] | None = None
        self._trade_day: tuple[dt.date, str] | None = None

    # ------------------------------------------------------------- new game

    @classmethod
    def new_game(cls, background_id: str, names: list[str], month: int, seed: int | None = None) -> "Engine":
        background = content.backgrounds()[background_id]
        start = dt.date(GAME_YEAR, month, 1)
        state = GameState(
            background=background_id,
            party=[Person(name) for name in names],
            inventory=Inventory(cash=background.cash * 100),
            date=start,
            start_date=start,
            location=content.route().start,
            path=[content.route().start],
        )
        engine = cls(state, random.Random(seed))
        state.weather = travel.roll_weather(month, engine.region, engine.rng)
        return engine

    # ---------------------------------------------------------- where are we

    @property
    def landmark(self) -> Landmark:
        """The last landmark reached."""
        return self.route[self.state.location]

    @property
    def edge(self) -> Edge | None:
        """The stretch of trail we're on, or None while stopped at a landmark."""
        if self.state.at_landmark:
            return None
        return self.landmark.next[self.state.edge_index]

    @property
    def heading(self) -> Landmark | None:
        edge = self.edge
        return self.route[edge.to] if edge else None

    @property
    def _here_edge(self) -> Edge | None:
        """The edge that describes the land we're on now (for weather and hunting)."""
        if self.edge:
            return self.edge
        if self.landmark.next:
            return self.landmark.next[0]
        return None

    @property
    def region(self) -> str:
        e = self._here_edge
        return e.region if e else "northwest"

    @property
    def terrain(self) -> str:
        e = self._here_edge
        return e.terrain if e else "plains"

    @property
    def place(self) -> str:
        """A description of where we are, for gravestones."""
        if self.state.at_landmark:
            return self.landmark.name
        edge = self.edge
        if self.state.edge_progress > edge.miles / 2:
            return f"on the trail near {self.heading.name}"
        return f"on the trail past {self.landmark.name}"

    def miles_to_next(self) -> float:
        edge = self.edge
        return 0.0 if edge is None else max(0.0, edge.miles - self.state.edge_progress)

    def miles_to_goal(self) -> float:
        if self.edge:
            return self.miles_to_next() + self.route.shortest_miles_from(self.edge.to)
        return float(self.route.shortest_miles_from(self.state.location))

    @property
    def hunt_key(self) -> str:
        if self.edge:
            return f"{self.state.location}>{self.edge.to}"
        return self.state.location

    # ----------------------------------------------------------- one day

    def _day(self, *, moving: bool, resting: bool = False, events: bool = True) -> DayReport:
        s = self.state
        report = DayReport(days=1)
        if s.over:
            return report

        s.weather = travel.roll_weather(s.date.month, self.region, self.rng)
        s.wetness = travel.update_wetness(s.wetness, s.weather)

        if moving:
            miles = travel.miles_today(s, self.edge, self.rng)
            report.miles += miles
            self._advance(miles, report)

        lb_eaten = travel.eat(s)
        msgs, deaths = health.daily_health(
            s, self.background, self.rng,
            lb_eaten=lb_eaten, moving=moving, resting=resting,
            region=self.region, place=self.place,
        )
        report.add(BAD, *msgs)
        for person in deaths:
            report.deaths.append(person)
            report.add(DEATH, f"{person.name} has died of {person.cause_of_death}.")

        if events and s.alive:
            edge = self.edge
            ctx = ev_rules.EventContext(
                moving=moving and not report.arrived,
                region=self.region,
                terrain=self.terrain,
                flags=edge.flags if edge else (),
            )
            for outcome in ev_rules.roll_events(s, self.background, self.rng, ctx):
                style = {"bad": BAD, "good": GOOD}.get(outcome.kind, INFO if outcome.offer else GOOD)
                report.add(style, *outcome.messages)
                if outcome.offer:
                    report.offer = outcome.offer
                if outcome.miles and self.edge:
                    report.miles += outcome.miles
                    self._advance(outcome.miles, report)

        if s.lame_oxen:
            s.lame_oxen = [d - 1 for d in s.lame_oxen]
            healed = s.lame_oxen.count(0)
            s.lame_oxen = [d for d in s.lame_oxen if d > 0]
            if healed:
                report.add(INFO, "A lame ox is fit to pull again.")

        s.date += dt.timedelta(days=1)
        s.days_on_trail += 1

        if s.alive:
            food_days = travel.days_of_food(s)
            if s.inventory.food == 0:
                if s.food_warning < 2:
                    report.add(WARN, "You have run out of food!")
                s.food_warning = 2
            elif food_days < FOOD_WARNING_DAYS:
                if s.food_warning < 1:
                    report.add(WARN, "Food is running low.")
                s.food_warning = max(s.food_warning, 1)
            else:
                s.food_warning = 0

        self._check_game_over()
        return report

    def _advance(self, miles: float, report: DayReport) -> None:
        s = self.state
        edge = self.edge
        if edge is None:
            return
        s.edge_progress += miles
        s.total_miles += miles
        if s.edge_progress >= edge.miles:
            s.total_miles -= s.edge_progress - edge.miles
            self._arrive(edge.to, report)

    def _arrive(self, landmark_id: str, report: DayReport) -> None:
        s = self.state
        s.location = landmark_id
        s.at_landmark = True
        s.next_stop = None
        s.edge_progress = 0.0
        s.delay_days = 0
        s.path.append(landmark_id)
        report.arrived = landmark_id
        if landmark_id == self.route.goal and s.alive:
            s.finished = True

    def _check_game_over(self) -> None:
        s = self.state
        if s.finished:
            return
        if not s.alive:
            s.game_over = "Everyone in your party has died."
        elif s.stranded_days >= MAX_STRANDED_DAYS:
            s.game_over = "With no oxen to pull the wagon, your party is stranded on the trail."
        elif s.days_on_trail >= MAX_DAYS:
            s.game_over = "Winter has closed the trail. Your party will not reach Oregon."

    # ---------------------------------------------------- player actions

    def travel_day(self) -> DayReport:
        """Spend a day on the trail."""
        s = self.state
        if s.at_landmark or self.edge is None:
            raise RuntimeError("Depart from the landmark before traveling.")
        if self.edge.special == "raft":
            raise RuntimeError("This stretch is traveled by raft.")
        if s.inventory.oxen == 0:
            report = DayReport()
            report.add(WARN, "You have no oxen to pull the wagon.")
            return report
        if s.delay_days > 0:
            s.delay_days -= 1
            report = self._day(moving=False)
            report.messages.insert(0, (INFO, f"Delayed: {s.delay_reason}."))
            return report
        if s.working_oxen == 0:
            report = self._day(moving=False)
            report.messages.insert(0, (INFO, "All your oxen are lame. You wait for them to recover."))
            return report
        return self._day(moving=True)

    def rest(self, days: int) -> DayReport:
        """Rest in camp. Stops early if someone dies."""
        total = DayReport()
        for _ in range(days):
            report = self._day(moving=False, resting=True)
            total.merge(report)
            if report.deaths or self.state.over:
                break
        total.messages.insert(0, (INFO, f"You rested for {total.days} day{'s' if total.days != 1 else ''}."))
        return total

    def wait_day(self) -> DayReport:
        """Stay put for a day without resting properly (waiting at a river, for example)."""
        return self._day(moving=False)

    def wait_for_help(self) -> DayReport:
        """Stranded without oxen: wait by the trail and hope someone sells you some."""
        self.state.stranded_days += 1
        report = self._day(moving=False)
        if not self.state.over and self.rng.random() < 0.3:
            offer = store.make_trade_offer(self.state, self.rng, give="oxen")
            if offer:
                report.add(GOOD, "A passing wagon party has oxen to spare.")
                report.offer = offer
        self._check_game_over()
        return report

    def set_pace(self, pace: str) -> None:
        self.state.pace = pace

    def set_rations(self, rations: str) -> None:
        self.state.rations = rations

    # ------------------------------------------------------- landmarks

    def departure_options(self) -> tuple[Edge, ...]:
        return self.landmark.next

    def needs_crossing(self, edge_index: int) -> bool:
        return self.landmark.crosses(self.landmark.next[edge_index])

    def toll(self, edge_index: int) -> int:
        edge = self.landmark.next[edge_index]
        if not edge.toll:
            return 0
        return edge.toll.get("wagon", 0) + edge.toll.get("per_ox", 0) * self.state.inventory.oxen

    def can_depart(self, edge_index: int) -> tuple[bool, str]:
        edge = self.landmark.next[edge_index]
        if edge.special != "raft" and self.state.inventory.oxen == 0:
            return False, "You need oxen to pull the wagon."
        cost = self.toll(edge_index)
        if cost > self.state.inventory.cash:
            return False, f"You can't pay the toll of {store.money(cost)}."
        return True, ""

    def depart(self, edge_index: int) -> list[str]:
        ok, why = self.can_depart(edge_index)
        if not ok:
            raise RuntimeError(why)
        s = self.state
        edge = self.landmark.next[edge_index]
        msgs = []
        cost = self.toll(edge_index)
        if cost:
            s.inventory.cash -= cost
            msgs.append(f"You pay the toll of {store.money(cost)}.")
        s.edge_index = edge_index
        s.roads.append(edge_index)
        s.next_stop = edge.to
        s.edge_progress = 0.0
        s.at_landmark = False
        return msgs

    def talk(self) -> tuple[str, str] | None:
        quotes = self.landmark.quotes
        return self.rng.choice(quotes) if quotes else None

    # ----------------------------------------------------------- rivers

    def river_conditions(self) -> river.RiverConditions:
        lm = self.landmark
        if lm.river is None:
            raise RuntimeError("There is no river here.")
        key = (self.state.date, lm.id)
        if self._river is None or self._river[:2] != key:
            cond = river.conditions(lm.river, self.state.date.month, self.state.wetness, self.rng)
            self._river = (*key, cond)
        return self._river[2]

    def cross_river(self, method: str) -> tuple[river.CrossingResult, DayReport]:
        cond = self.river_conditions()
        if method == "ferry" and cond.ferry_cost is not None and cond.ferry_cost > self.state.inventory.cash:
            raise RuntimeError("You can't afford the ferry.")
        result = river.cross(self.state, cond, method, self.rng, self.landmark.name)
        report = DayReport()
        for person in result.drowned:
            report.deaths.append(person)
        for _ in range(result.days):
            report.merge(self._day(moving=False, events=False))
            if self.state.over:
                break
        self._check_game_over()
        return result, report

    # ------------------------------------------------------------ stores

    def unit_price(self, item_id: str) -> int:
        return store.unit_price(item_id, self.landmark, self.background)

    def max_units(self, item_id: str) -> int:
        return store.max_affordable(self.state, item_id, self.landmark, self.background)

    def buy(self, item_id: str, units: int) -> tuple[bool, str]:
        if not self.state.at_landmark or not self.landmark.has_store:
            return False, "There is no store here."
        return store.buy(self.state, item_id, units, self.landmark, self.background)

    def trade_offer(self) -> store.TradeOffer | None:
        """Ask around camp for a trade. One offer per place per day."""
        key = (self.state.date, self.state.location)
        if self._trade_day == key:
            return None
        self._trade_day = key
        return store.make_trade_offer(self.state, self.rng)

    def accept_offer(self, offer: store.TradeOffer) -> tuple[bool, str]:
        ok, msg = store.accept_trade(self.state, offer)
        if ok and offer.give_item == "oxen":
            self.state.stranded_days = 0
        return ok, msg

    # ----------------------------------------------------------- hunting

    def hunt_start(self) -> hunting.HuntSession | None:
        if self.state.inventory.ammo <= 0:
            return None
        animals = hunting.encounters_for(self.state, self.region, self.hunt_key, self.rng)
        return hunting.HuntSession(animals)

    def hunt_shoot(self, session: hunting.HuntSession, animal: content.Animal, reaction: float) -> hunting.ShotResult:
        if self.state.inventory.ammo <= 0:
            return hunting.ShotResult(False, False, "You're out of ammunition.")
        return hunting.shoot(self.state, session, animal, reaction, self.rng)

    def hunt_shoot_aimed(self, session: hunting.HuntSession, animal: content.Animal | None,
                         on_target: bool) -> hunting.ShotResult:
        """A shot in the graphical version: did the player's tap land on the animal?"""
        if self.state.inventory.ammo <= 0:
            return hunting.ShotResult(False, False, "You're out of ammunition.")
        return hunting.shoot_aimed(self.state, session, animal, on_target, self.rng)

    def hunt_end(self, session: hunting.HuntSession) -> tuple[int, int, DayReport]:
        carried, left = hunting.finish(self.state, session, self.hunt_key)
        report = self._day(moving=False)
        return carried, left, report

    # ----------------------------------------------------------- rafting

    def raft_start(self) -> tuple[list[rafting.Rapid], DayReport]:
        edge = self.edge
        if edge is None or edge.special != "raft":
            raise RuntimeError("You are not at the river.")
        report = DayReport()
        report.add(INFO, f"You spend {rafting.RAFT_BUILD_DAYS} days building a raft.")
        for _ in range(rafting.RAFT_BUILD_DAYS):
            report.merge(self._day(moving=False))
            if self.state.over:
                break
        return rafting.make_rapids(self.rng), report

    def raft_run(self, rapid: rafting.Rapid, channel: str) -> tuple[rafting.RapidResult, DayReport]:
        result = rafting.run_rapid(self.state, rapid, channel, self.rng, "the Columbia River")
        report = self._day(moving=False, events=False)
        report.deaths.extend(result.drowned)
        self._check_game_over()
        return result, report

    def raft_finish(self) -> DayReport:
        report = DayReport()
        edge = self.edge
        self.state.total_miles += edge.miles - self.state.edge_progress
        self._arrive(edge.to, report)
        return report

    # ------------------------------------------------------------- end

    def score(self) -> tuple[int, list[tuple[str, int]]]:
        return scoring.score(self.state, self.background)

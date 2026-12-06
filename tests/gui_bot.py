"""A bot that plays the pygame version by clicking buttons, for tests.

It runs with SDL's dummy video driver, so no window opens. It sends the same
mouse and text events a player would, through App.tick.
"""

from __future__ import annotations

import os
import random
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame  # noqa: E402

from prairie_schooner import content  # noqa: E402
from prairie_schooner.gui import scenes  # noqa: E402
from prairie_schooner.gui.app import App  # noqa: E402
from prairie_schooner.rules import travel  # noqa: E402

START_KIT = {"oxen": 3, "food": 70, "clothing": 5, "ammo": 5, "medicine": 1, "wheel": 1, "axle": 1}
DT = 1 / 30


class Stuck(Exception):
    pass


class GuiBot:
    def __init__(self, seed: int, background: int = 0, shots: Path | None = None, save_once: bool = False,
                 size: tuple[int, int] | None = None):
        self.app = App(seed=seed, fast=True, size=size)
        self.rng = random.Random(seed)
        self.background = background
        self.shots = shots
        self.save_once = save_once
        self.saved = False
        self.seen: dict[str, int] = {}       # scene name -> times shown
        self.camp_visits: dict[str, int] = {}
        self.games_ended = 0
        self.scene_id = None
        self.scene_ticks = 0
        self.looked = False

    # ------------------------------------------------------------ input

    def click(self, pos) -> None:
        rect, scale = self.app.view()
        window_pos = (int(rect.x + pos[0] * scale), int(rect.y + pos[1] * scale))
        self.app.tick([pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": window_pos, "button": 1})], DT)

    def button(self, prefix: str) -> pygame.Rect | None:
        for b in self.app.scene.buttons:
            if b.label.startswith(prefix) and b.enabled:
                return b.rect
        return None

    def press(self, *prefixes: str) -> None:
        """Click the first button whose label starts with one of these."""
        for prefix in prefixes:
            rect = self.button(prefix)
            if rect:
                self.click(rect.center)
                return
        labels = [b.label for b in self.app.scene.buttons]
        raise Stuck(f"No button {prefixes} on {type(self.app.scene).__name__}: {labels}")

    def type_text(self, chars: str) -> None:
        self.app.tick([pygame.event.Event(pygame.TEXTINPUT, {"text": chars})], DT)

    # ------------------------------------------------------------ play

    def run(self, max_ticks: int = 60_000) -> None:
        for _ in range(max_ticks):
            if not self.app.running:
                return
            scene = self.app.scene
            if id(scene) != self.scene_id:
                self.scene_id = id(scene)
                self.scene_ticks = 0
                self.app.tick([], DT)  # draw it once before acting, as a player would see it
                self.snapshot(scene)
                continue
            self.scene_ticks += 1
            if self.scene_ticks > 3000:
                raise Stuck(f"Stayed on {type(scene).__name__} too long")
            self.act(scene)
        raise Stuck("The game did not finish")

    def snapshot(self, scene) -> None:
        name = type(scene).__name__
        if name in ("ChoiceScene", "MessageScene"):
            name += "-" + "".join(ch for ch in scene.title if ch.isalnum())[:24]
        count = self.seen.get(name, 0)
        self.seen[name] = count + 1
        if self.shots and count == 0:
            pygame.image.save(self.app.canvas, str(self.shots / f"{len(self.seen):02d}-{name}.png"))

    def act(self, scene) -> None:
        handler = getattr(self, "on_" + type(scene).__name__)
        handler(scene)

    # ------------------------------------------------------------ scenes

    def on_TitleScene(self, scene):
        if self.games_ended or self.saved and not scene.has_save:
            self.press("Quit")
        elif scene.has_save:
            self.press("Continue your saved")
        else:
            self.press("Start a new journey")

    def on_ChoiceScene(self, scene):
        title = scene.title
        e = self.app.engine
        if title == "Who are you?":
            self.click(scene.buttons[self.background].rect.center)
        elif title.startswith("When will you leave"):
            self.press("April")
        elif title.startswith("Your pace"):
            self.press("Steady")
        elif title.startswith("Your rations"):
            self.press("Full")
        elif title == "Rest":
            self.press("2")
        elif title == "A trade":
            offer_oxen = "ox" in scene.body.split(" for ")[0]
            self.press("Trade" if offer_oxen and e.state.inventory.oxen < 4 else "No, thank you")
        elif title == "Toll road":
            self.press("Pay")
        else:
            self.click(scene.buttons[0].rect.center)

    def on_MessageScene(self, scene):
        self.click(scene.buttons[0].rect.center)

    def on_NamesScene(self, scene):
        if self.scene_ticks == 1:
            self.click(scene.fields[0].rect.center)  # tap the leader's name to retype it
        elif self.scene_ticks == 2:
            self.type_text("Bot")
        else:
            self.press("Done")

    def on_StoreScene(self, scene):
        e = self.app.engine
        if getattr(scene, "_bot_done", False):
            if any(scene.cart.values()):
                raise Stuck(f"Store refused the purchase: {scene.note}")
            self.press("Leave store")
            return
        scene._bot_done = True
        at_start = e.state.location == content.route().start and e.state.inventory.oxen == 0
        wanted = dict(START_KIT) if at_start else {}
        if not at_start and travel.days_of_food(e.state) < 25:
            wanted["food"] = 20
        cash = e.state.inventory.cash
        for item_id, units in wanted.items():
            price = e.unit_price(item_id)
            units = min(units, cash // price, e.max_units(item_id))
            cash -= units * price
            row = scene.ids.index(item_id)
            plus, plus10 = scene.buttons[row * 4 + 2], scene.buttons[row * 4 + 3]
            for _ in range(units // 10):
                self.click(plus10.rect.center)
            for _ in range(units % 10):
                self.click(plus.rect.center)
        if any(scene.cart.values()):
            self.press("Buy")
        self.press("Leave store")

    def on_CampScene(self, scene):
        e = self.app.engine
        s = e.state
        where = s.location if s.at_landmark else f"trail-{s.total_miles:.0f}"
        visits = self.camp_visits.get(where, 0)
        self.camp_visits[where] = visits + 1
        labels = [b.label for b in scene.buttons]
        if not self.looked:
            self.looked = True
            self.press("Supplies")
            return
        if visits == 1 and "Map" in labels and self.seen.get("MapScene", 0) == 0:
            self.press("Map")
            return
        if self.save_once and not self.saved and s.at_landmark and s.location != content.route().start:
            self.saved = True
            self.press("Save and quit")
            return
        if visits > 12:
            self.press("Continue on", "Wait for help")
            return
        sick = any(p.illness for p in s.alive)
        if s.inventory.oxen == 0:
            self.press("Wait for help")
        elif "Buy supplies" in labels and travel.days_of_food(s) < 25 and visits < 3:
            self.press("Buy supplies")
        elif travel.days_of_food(s) < 12 and s.inventory.ammo > 0 and s.hunts.get(e.hunt_key, 0) < 2 and visits < 4:
            self.press("Hunt")
        elif sick and visits < 3:
            self.press("Rest")
        elif "Talk to people" in labels and self.seen.get("MessageScene-talk", 0) == 0 and visits == 0:
            self.seen["MessageScene-talk"] = 1
            self.press("Talk")
        else:
            self.press("Continue on")

    def on_TravelScene(self, scene):
        self.app.tick([], 0.2)

    def on_SuppliesScene(self, scene):
        self.press("Back")

    on_MapScene = on_SuppliesScene
    on_ScoresScene = on_SuppliesScene

    def on_RiverScene(self, scene):
        c = scene.cond
        cash = self.app.engine.state.inventory.cash
        if c.depth < 2.5:
            self.press("Ford")
        elif c.has_ferry and c.ferry_cost <= cash:
            self.press("Take the ferry")
        else:
            self.press("Caulk")

    def on_RapidScene(self, scene):
        if scene.choice is None:
            lane = next(i for i, ch in enumerate(("left", "center", "right")) if scene.rapid.danger[ch] == "safe")
            if self.rng.random() < 0.2:
                lane = self.rng.randrange(3)
            self.press(("Left", "Center", "Right")[lane])
        else:
            self.app.tick([], DT)

    def on_HuntScene(self, scene):
        if scene.time > 12 or scene.e.state.inventory.ammo <= 0:
            self.press("Stop hunting")
            return
        targets = [a for a in scene.running if a["box"].width and 0 < a["box"].centerx < 960]
        if targets and self.scene_ticks % 8 == 0:
            self.click(targets[0]["box"].center)
        else:
            self.app.tick([], DT)

    def on_GraveScene(self, scene):
        if not scene.field.value:
            self.type_text("Gone but not forgotten")
        else:
            self.press("Continue")

    def on_EndingScene(self, scene):
        self.games_ended += 1
        self.press("Continue")

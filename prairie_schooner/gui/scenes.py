"""The screens of the pygame version.

Each scene draws itself, handles taps and keys, and calls ``finish(result)`` when
the player is done. The game flow (flow.py) decides what comes next.
"""

from __future__ import annotations

import datetime as dt
import math
import random

import pygame

from .. import content
from ..engine import INFO, DayReport, Engine
from ..rules import health, hunting, river, travel
from ..rules.store import money, quantity, wagon_weight
from ..state import WAGON_CAPACITY, Person
from ..words import date_text
from . import art
from .widgets import (ACCENT, BAD, DARK, GOOD, INK, MUTED, PAPER, PARCHMENT, STYLE_COLORS, WARN, Button, H, W,
                      button_grid, dim, font, panel, paragraph, text, wrap)


class Scene:
    modal = False  # modal scenes draw over a dimmed picture of the previous screen

    def __init__(self) -> None:
        self.app = None
        self.buttons: list[Button] = []
        self.done = False
        self.result = None
        self.time = 0.0
        self.frame = 0
        self.background: pygame.Surface | None = None

    def enter(self, app) -> None:
        self.app = app
        self.background = app.snapshot
        self.layout()

    def layout(self) -> None:
        """Create the buttons. Called on entry and whenever things change."""

    def finish(self, result=None) -> None:
        self.done = True
        self.result = result

    # -- input

    def handle(self, event: pygame.event.Event) -> None:
        if event.type == pygame.MOUSEMOTION:
            for b in self.buttons:
                b.hover = b.hit(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for b in list(self.buttons):
                if b.hit(event.pos):
                    b.action()
                    return
            self.click(event.pos)
        elif event.type == pygame.KEYDOWN:
            for b in self.buttons:
                if b.key is not None and b.key == event.key and b.enabled:
                    b.action()
                    return
            self.key(event)
        elif event.type == pygame.TEXTINPUT:
            self.typed(event.text)

    def click(self, pos) -> None:
        """A tap that didn't land on a button."""

    def key(self, event) -> None:
        pass

    def typed(self, chars: str) -> None:
        pass

    # -- frame

    def update(self, dt_seconds: float) -> None:
        self.time += dt_seconds
        self.frame += 1

    def draw(self, surface: pygame.Surface) -> None:
        if self.modal and self.background is not None:
            surface.blit(self.background, (0, 0))
            dim(surface)
        self.draw_scene(surface)
        for b in self.buttons:
            b.draw(surface)

    def draw_scene(self, surface: pygame.Surface) -> None:
        pass


# ======================================================================= shared bits


def status_bar(surface: pygame.Surface, engine: Engine) -> None:
    s = engine.state
    bar = pygame.Rect(0, 0, W, 34)
    pygame.draw.rect(surface, PARCHMENT, bar)
    pygame.draw.line(surface, ACCENT, (0, bar.bottom), (W, bar.bottom), 2)
    food_days = travel.days_of_food(s)
    days = f" ({food_days:.0f} days)" if food_days != float("inf") else ""
    parts = [
        date_text(s.date),
        f"{s.weather.label} {s.weather.temp}°F",
        f"Health: {health.health_label(health.party_health(s))}",
        f"Food: {s.inventory.food:,} lb{days}",
        f"{s.total_miles:,.0f} miles",
        f"{s.pace.capitalize()} / {s.rations}",
    ]
    x = 12
    for i, part in enumerate(parts):
        if i:
            text(surface, "|", (x, 8), 22, MUTED)
            x += 14
        r = text(surface, part, (x, 8), 22, INK)
        x = r.right + 10


def message_lines(surface, lines, rect, size=24) -> int:
    y = rect.top
    for style, msg in lines:
        y = paragraph(surface, msg, pygame.Rect(rect.x, y, rect.width, rect.height), size, STYLE_COLORS.get(style, INK))
        y += 8
    return y


# ============================================================================ title


class TitleScene(Scene):
    def __init__(self, has_save: bool, can_quit: bool = True):
        super().__init__()
        self.has_save = has_save
        self.can_quit = can_quit

    def layout(self):
        options = [("Start a new journey", lambda: self.finish("new"))]
        if self.has_save:
            options.append(("Continue your saved journey", lambda: self.finish("continue")))
        options += [("Learn about the trail", lambda: self.finish("learn")),
                    ("See the high scores", lambda: self.finish("scores"))]
        if self.can_quit:
            options.append(("Quit", lambda: self.finish("quit")))
        self.buttons = button_grid(options, pygame.Rect(48, 214, 360, 0), 1, height=44, gap=10)

    def draw_scene(self, surface):
        scroll = self.time * 40
        art.draw_sky(surface, "Warm", scroll)
        art.draw_land(surface, "plains", "hills", scroll)
        art.draw_wagon(surface, 760, scroll, self.frame)
        banner = pygame.Rect(W // 2 - 330, 28, 660, 150)
        panel(surface, banner, alpha=230)
        text(surface, "PRAIRIE SCHOONER", (W // 2, 56), 72, ACCENT, align="center", bold=True)
        text(surface, "A journey on the Oregon Trail, 1849", (W // 2, 122), 30, INK, align="center")


# ===================================================================== dialogs


class ChoiceScene(Scene):
    """A question with several answers. Returns the index chosen, or None for cancel."""

    modal = True

    def __init__(self, title: str, body: str | None, options: list, cancel: str | None = None):
        super().__init__()
        self.title = title
        self.body = body
        # Each option is a label or (label, detail).
        self.options = [o if isinstance(o, tuple) else (o, "") for o in options]
        self.cancel = cancel

    def layout(self):
        detailed = any(detail for _, detail in self.options)
        n = len(self.options) + (1 if self.cancel else 0)
        body_h = len(wrap(self.body, 24, 760)) * 22 + 10 if self.body else 0
        row = 54 if detailed else 48
        cols = 1 if detailed or n <= 5 else 2
        rows = math.ceil(n / cols)
        height = min(H - 20, 80 + body_h + rows * row + 20)
        self.box = pygame.Rect(0, 0, 820, height)
        self.box.center = (W // 2, H // 2)
        top = self.box.y + 62 + body_h
        actions = [(label, (lambda i=i: self.finish(i))) for i, (label, _) in enumerate(self.options)]
        if self.cancel:
            actions.append((self.cancel, lambda: self.finish(None)))
        if detailed:
            self.buttons = button_grid(actions, pygame.Rect(self.box.x + 24, top, 250, 0), 1, height=row - 10, gap=10,
                                       size=24)
        else:
            width = 560 if cols == 1 else self.box.width - 48
            x = self.box.centerx - width // 2
            self.buttons = button_grid(actions, pygame.Rect(x, top, width, 0), cols, height=row - 8, gap=8, size=24)
        if self.cancel:
            self.buttons[-1].key = pygame.K_0

    def key(self, event):
        if event.key == pygame.K_ESCAPE and self.cancel:
            self.finish(None)

    def draw_scene(self, surface):
        panel(surface, self.box, self.title)
        if self.body:
            paragraph(surface, self.body, pygame.Rect(self.box.x + 24, self.box.y + 56, self.box.width - 48, 200), 24, INK)
        for b, (_, detail) in zip(self.buttons, self.options):
            if detail:
                paragraph(surface, detail, pygame.Rect(b.rect.right + 16, b.rect.y + 4, self.box.right - b.rect.right - 40, 60),
                          20, MUTED)


class MessageScene(Scene):
    """Show some lines of text. Returns the index of the button pressed."""

    modal = True

    def __init__(self, title: str, lines: list, buttons: list[str] | None = None, size: int = 24):
        super().__init__()
        self.title = title
        self.lines = [line if isinstance(line, tuple) else ("info", line) for line in lines]
        self.labels = buttons or ["Continue"]
        self.size = size

    def layout(self):
        line_h = font(self.size).get_linesize()
        n = sum(len(wrap(msg, self.size, 772)) for _, msg in self.lines)
        height = min(H - 20, 70 + n * line_h + len(self.lines) * 8 + 74)
        self.box = pygame.Rect(0, 0, 820, height)
        self.box.center = (W // 2, H // 2)
        width = min(260, (self.box.width - 48 - 12 * (len(self.labels) - 1)) // len(self.labels))
        total = width * len(self.labels) + 12 * (len(self.labels) - 1)
        x = self.box.centerx - total // 2
        self.buttons = [Button(pygame.Rect(x + i * (width + 12), self.box.bottom - 60, width, 44), label,
                               (lambda i=i: self.finish(i)), key=pygame.K_1 + i)
                        for i, label in enumerate(self.labels)]

    def key(self, event):
        if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
            self.finish(0)

    def draw_scene(self, surface):
        panel(surface, self.box, self.title)
        message_lines(surface, self.lines, pygame.Rect(self.box.x + 24, self.box.y + 58, self.box.width - 48, 400),
                      self.size)


class TextField:
    def __init__(self, rect: pygame.Rect, value: str = "", limit: int = 20):
        self.rect = rect
        self.value = value
        self.limit = limit
        self.focused = False

    def draw(self, surface, frame):
        pygame.draw.rect(surface, (255, 250, 238), self.rect, border_radius=6)
        pygame.draw.rect(surface, ACCENT if self.focused else MUTED, self.rect, 2, border_radius=6)
        r = text(surface, self.value, (self.rect.x + 10, self.rect.y + 10), 26, INK)
        if self.focused and (frame // 15) % 2 == 0:
            pygame.draw.line(surface, INK, (r.right + 2, self.rect.y + 8), (r.right + 2, self.rect.bottom - 8), 2)


class NamesScene(Scene):
    """Name the wagon leader and four companions. Returns a list of five names."""

    def __init__(self, defaults: list[str], pool: list[str], rng: random.Random):
        super().__init__()
        self.pool = pool
        self.rng = rng
        labels = ["Wagon leader", "Companion 1", "Companion 2", "Companion 3", "Companion 4"]
        self.labels = labels
        self.fields = [TextField(pygame.Rect(360, 120 + i * 62, 300, 46), name) for i, name in enumerate(defaults)]

    def layout(self):
        self.buttons = [
            Button(pygame.Rect(690, 120, 180, 44), "New names", self.shuffle),
            Button(pygame.Rect(W // 2 - 130, 450, 260, 50), "Done", self.done_naming, key=pygame.K_RETURN),
        ]

    def shuffle(self):
        for field, name in zip(self.fields, self.rng.sample(self.pool, 5)):
            field.value = name

    def done_naming(self):
        names = []
        for field, fallback in zip(self.fields, self.rng.sample(self.pool, 5)):
            names.append(field.value.strip() or fallback)
        self.finish(names)

    def click(self, pos):
        for field in self.fields:
            field.focused = field.rect.collidepoint(pos)
            if field.focused:
                field.value = ""

    def typed(self, chars):
        for field in self.fields:
            if field.focused and len(field.value) < field.limit:
                field.value += chars

    def key(self, event):
        focused = [f for f in self.fields if f.focused]
        if event.key == pygame.K_BACKSPACE and focused:
            focused[0].value = focused[0].value[:-1]
        elif event.key == pygame.K_TAB:
            i = next((n for n, f in enumerate(self.fields) if f.focused), -1)
            for f in self.fields:
                f.focused = False
            self.fields[(i + 1) % len(self.fields)].focused = True

    def draw_scene(self, surface):
        surface.fill(PARCHMENT)
        text(surface, "Name your party", (W // 2, 40), 44, ACCENT, align="center", bold=True)
        text(surface, "Tap a name to type a new one, or keep these.", (W // 2, 84), 24, MUTED, align="center")
        for label, field in zip(self.labels, self.fields):
            text(surface, label, (180, field.rect.y + 12), 26, INK)
            field.draw(surface, self.frame)


class StoreScene(Scene):
    """Buy supplies. Pick amounts with + and -, then press Buy."""

    def __init__(self, engine: Engine, title: str):
        super().__init__()
        self.e = engine
        self.title = title
        self.ids = list(content.items())
        self.cart = {i: 0 for i in self.ids}
        self.note: tuple[str, tuple] | None = None

    def cost(self) -> int:
        return sum(self.e.unit_price(i) * n for i, n in self.cart.items())

    def weight_after(self) -> float:
        return wagon_weight(self.e.state.inventory) + sum(content.items()[i].weight * n for i, n in self.cart.items())

    def change(self, item_id: str, amount: int):
        self.cart[item_id] = max(0, self.cart[item_id] + amount)
        self.note = (content.items()[item_id].advice, MUTED)

    def buy(self):
        if not any(self.cart.values()):
            self.note = ("Choose some items first.", MUTED)
            return
        if self.cost() > self.e.state.inventory.cash:
            self.note = ("You don't have enough money for all that.", BAD)
            return
        if self.weight_after() > WAGON_CAPACITY:
            self.note = (f"That won't fit. The wagon carries {WAGON_CAPACITY:,} lb.", BAD)
            return
        for item_id, units in self.cart.items():
            if units:
                self.e.buy(item_id, units)
        self.cart = {i: 0 for i in self.ids}
        self.note = ("Bought. It's loaded in the wagon.", GOOD)

    def leave(self):
        if any(self.cart.values()):
            self.note = ("Press Buy first, or clear your choices with the - buttons.", WARN)
            return
        self.finish()

    def layout(self):
        self.buttons = []
        for row, item_id in enumerate(self.ids):
            y = 112 + row * 44
            for dx, amount, label in ((640, -10, "-10"), (700, -1, "-"), (820, 1, "+"), (880, 10, "+10")):
                self.buttons.append(Button(pygame.Rect(dx - 14, y, 54, 36), label,
                                           (lambda i=item_id, a=amount: self.change(i, a)), size=24))
        self.buttons.append(Button(pygame.Rect(560, 478, 170, 48), "Buy", self.buy, key=pygame.K_b))
        self.buttons.append(Button(pygame.Rect(750, 478, 170, 48), "Leave store", self.leave, key=pygame.K_ESCAPE))

    def draw_scene(self, surface):
        surface.fill(PARCHMENT)
        status_bar(surface, self.e)
        text(surface, self.title, (24, 46), 36, ACCENT, bold=True)
        for x, label in ((24, "Item"), (210, "Sold by the"), (390, "Price"), (490, "You have"), (760, "Buy")):
            text(surface, label, (x, 88), 22, MUTED, align="center" if label == "Buy" else "left")
        inv = self.e.state.inventory
        for row, item_id in enumerate(self.ids):
            item = content.items()[item_id]
            y = 112 + row * 44
            if row % 2 == 0:
                pygame.draw.rect(surface, PAPER, (12, y - 4, W - 24, 44))
            text(surface, item.name, (24, y + 8), 26, INK)
            text(surface, item.unit, (210, y + 8), 22, MUTED)
            text(surface, money(self.e.unit_price(item_id)), (390, y + 8), 24, INK)
            have = inv.get(item_id)
            text(surface, f"{have:,} lb" if item_id == "food" else f"{have:,}", (490, y + 8), 24, INK)
            text(surface, str(self.cart[item_id]), (762, y + 8), 28, ACCENT if self.cart[item_id] else MUTED,
                 align="center", bold=True)
        y = 470
        cash = inv.cash
        cost = self.cost()
        text(surface, f"Money: {money(cash)}", (24, y), 26, INK)
        text(surface, f"Cost: {money(cost)}", (24, y + 28), 26, BAD if cost > cash else INK)
        weight = self.weight_after()
        text(surface, f"Wagon load: {weight:,.0f} of {WAGON_CAPACITY:,} lb", (260, y), 24,
             BAD if weight > WAGON_CAPACITY else INK)
        if self.note:
            paragraph(surface, self.note[0], pygame.Rect(260, y + 28, 290, 50), 20, self.note[1])


# ===================================================================== camp & travel


class CampScene(Scene):
    """Stopped at a landmark or beside the trail. Returns the action chosen."""

    LIFT = 46  # the picture is drawn this much higher, so the wagon shows above the menu

    def __init__(self, engine: Engine, actions: list[tuple[str, str]]):
        super().__init__()
        self.e = engine
        self.actions = actions  # (label, key)
        self.picture = pygame.Surface((W, H))

    def layout(self):
        grid = pygame.Rect(418, 352, 526, 0)
        self.buttons = button_grid([(label, (lambda k=key: self.finish(k))) for label, key in self.actions],
                                   grid, 3, height=38, gap=8, size=22)

    def draw_scene(self, surface):
        e = self.e
        s = e.state
        pic = self.picture
        if s.at_landmark:
            lm = e.landmark
            art.draw_landmark(pic, lm.id, lm.kind, e.region, e.terrain, s.weather.label, self.frame)
            art.draw_wagon(pic, 330, 0, 0, s.working_oxen, moving=False)
            title, body = lm.name, lm.description
        else:
            art.draw_sky(pic, s.weather.label, 0)
            art.draw_land(pic, e.region, e.terrain, s.total_miles * 40)
            art.draw_wagon(pic, 560, s.total_miles * 40, 0, s.working_oxen, moving=False)
            art.draw_weather(pic, s.weather.label, self.frame)
            title = "Beside the trail"
            body = f"{e.miles_to_next():.0f} miles to {e.heading.name}. About {e.miles_to_goal():,.0f} miles to Oregon City."
        surface.blit(pic, (0, -self.LIFT))
        surface.blit(pic, (0, H - self.LIFT), pygame.Rect(0, H - self.LIFT, W, self.LIFT))  # more ground
        status_bar(surface, e)
        box = pygame.Rect(8, 340, W - 16, H - 348)
        panel(surface, box)
        text(surface, title, (24, 352), 30, ACCENT, bold=True)
        paragraph(surface, body, pygame.Rect(24, 384, 380, 150), 21, INK)


class TravelScene(Scene):
    """The wagon rolls on, a day at a time, until something happens or the player stops.

    Returns (report, stopped_by_player).
    """

    DAY_SECONDS = {False: 0.5, True: 0.15}

    def __init__(self, engine: Engine, fast: bool = False):
        super().__init__()
        self.e = engine
        self.fast = fast
        self.timer = 0.0
        self.scroll = engine.state.total_miles * 40
        self.speed = 0.0       # pixels per second
        self.note = ""
        self.report: DayReport | None = None

    def layout(self):
        self.buttons = [
            Button(pygame.Rect(W - 190, 470, 170, 50), "Stop", lambda: self.finish((None, True)), key=pygame.K_SPACE),
            Button(pygame.Rect(W - 370, 470, 170, 50), "Slower" if self.fast else "Faster", self.toggle_speed,
                   key=pygame.K_f),
        ]

    def toggle_speed(self):
        self.fast = not self.fast
        if self.app:
            self.app.fast = self.fast
        self.layout()

    def update(self, dt_seconds):
        super().update(dt_seconds)
        if self.done:
            return
        self.scroll += self.speed * dt_seconds
        self.timer += dt_seconds
        if self.timer < self.DAY_SECONDS[self.fast]:
            return
        self.timer = 0.0
        report = self.e.travel_day()
        self.note = next((m for s, m in report.messages if s == INFO), "")
        self.speed = report.miles * 40 / self.DAY_SECONDS[self.fast]
        if report.notable or self.e.state.over or self.e.state.at_landmark:
            self.speed = 0
            self.finish((report, False))

    def draw_scene(self, surface):
        e = self.e
        s = e.state
        moving = self.speed > 0
        art.draw_sky(surface, s.weather.label, self.scroll)
        art.draw_land(surface, e.region, e.terrain, self.scroll)
        art.draw_wagon(surface, 560, self.scroll, self.frame if moving else 0, s.working_oxen, moving)
        art.draw_weather(surface, s.weather.label, self.frame)
        status_bar(surface, e)
        box = pygame.Rect(8, 458, 560, 74)
        panel(surface, box, alpha=230)
        if e.heading:
            text(surface, f"Next: {e.heading.name}", (24, 470), 26, INK, bold=True)
            text(surface, f"{e.miles_to_next():.0f} miles", (550, 470), 26, INK, align="right")
            edge = e.edge
            bar = pygame.Rect(24, 500, 526, 14)
            pygame.draw.rect(surface, PARCHMENT, bar, border_radius=7)
            done = bar.copy()
            done.width = int(bar.width * min(1.0, s.edge_progress / edge.miles))
            pygame.draw.rect(surface, ACCENT, done, border_radius=7)
        if self.note:
            text(surface, self.note, (W // 2, 50), 26, DARK, align="center", bold=True)


# =========================================================================== info


class SuppliesScene(Scene):
    def __init__(self, engine: Engine):
        super().__init__()
        self.e = engine

    def layout(self):
        self.buttons = [Button(pygame.Rect(W - 200, H - 64, 180, 48), "Back", lambda: self.finish(),
                               key=pygame.K_ESCAPE)]

    def draw_scene(self, surface):
        e = self.e
        s = e.state
        inv = s.inventory
        surface.fill(PARCHMENT)
        status_bar(surface, e)
        text(surface, "Supplies", (40, 50), 36, ACCENT, bold=True)
        rows = [
            ("Oxen", f"{inv.oxen}" + (f" ({len(s.lame_oxen)} lame)" if s.lame_oxen else "")),
            ("Food", f"{inv.food:,} lb"),
            ("Clothing", f"{inv.clothing} sets"),
            ("Ammunition", f"{inv.ammo} cartridges"),
            ("Medicine kits", str(inv.medicine)),
            ("Spare wheels", str(inv.wheel)),
            ("Spare axles", str(inv.axle)),
            ("Spare tongues", str(inv.tongue)),
            ("Money", money(inv.cash)),
            ("Wagon load", f"{wagon_weight(inv):,.0f} of {WAGON_CAPACITY:,} lb"),
        ]
        for i, (label, value) in enumerate(rows):
            y = 100 + i * 36
            text(surface, label, (40, y), 26, MUTED)
            text(surface, value, (420, y), 26, INK, align="right")
        text(surface, "Your party", (500, 50), 36, ACCENT, bold=True)
        for i, p in enumerate(s.party):
            y = 104 + i * 70
            if not p.alive:
                text(surface, p.name, (500, y), 28, MUTED)
                text(surface, f"died of {p.cause_of_death}", (500, y + 28), 22, MUTED)
                continue
            text(surface, p.name, (500, y), 28, INK, bold=True)
            bar = pygame.Rect(680, y + 4, 240, 18)
            pygame.draw.rect(surface, (220, 206, 180), bar, border_radius=9)
            fill = bar.copy()
            fill.width = max(4, int(bar.width * p.health / 100))
            color = GOOD if p.health >= 75 else WARN if p.health >= 50 else (200, 110, 40) if p.health >= 25 else BAD
            pygame.draw.rect(surface, color, fill, border_radius=9)
            condition = content.illnesses()[p.illness].name if p.illness else "well"
            text(surface, f"{health.health_label(p.health)} health, {condition}", (500, y + 30), 22, MUTED)
        if health.is_cold(s):
            text(surface, "You don't have enough clothing for this cold.", (40, 470), 24, WARN, bold=True)


# Where each landmark is: latitude and longitude, nudged a little where places crowd together.
MAP_PLACES = {
    "independence": (39.09, -94.42), "kansas_river": (39.06, -95.69), "big_blue": (39.84, -96.65),
    "fort_kearny": (40.64, -99.00), "south_platte": (40.95, -101.55), "ash_hollow": (41.35, -102.10),
    "chimney_rock": (41.62, -103.25), "scotts_bluff": (41.90, -103.80), "fort_laramie": (42.21, -104.70),
    "independence_rock": (42.49, -107.13), "south_pass": (42.36, -108.92), "green_river": (41.75, -109.80),
    "green_river_upper": (42.40, -110.25), "fort_bridger": (41.32, -110.39), "soda_springs": (42.65, -111.60),
    "fort_hall": (43.15, -112.43), "three_island": (42.95, -115.31), "fort_boise": (43.80, -116.95),
    "blue_mountains": (45.30, -118.25), "umatilla_river": (45.72, -119.15), "the_dalles": (45.60, -121.18),
    "oregon_city": (45.36, -122.61),
}
MOUNTAINS = [(43.4, -109.7), (43.6, -110.5), (43.1, -111.0), (44.9, -117.6), (45.0, -118.7),
             (45.37, -121.70), (44.6, -121.85)]
MAP_NAMES = {"green_river_upper": "Green River (cutoff)", "independence": "Independence"}
LABEL_SIZE = 18
KEEP_CLEAR = [pygame.Rect(0, 36, 230, 46), pygame.Rect(0, H - 60, W, 60), pygame.Rect(W - 210, 36, 210, 60),
              pygame.Rect(W - 110, 110, 110, 90)]


def map_point(lat: float, lon: float) -> tuple[int, int]:
    """A simple flat map with west on the left."""
    return int(40 + (lon + 123.2) / 29.2 * 880), int(100 + (45.9 - lat) * 52)


def _label_options(name: str) -> list[list[str]]:
    words = name.split()
    options = [[name]]
    if len(words) > 1:
        cut = min(range(1, len(words)), key=lambda i: abs(len(" ".join(words[:i])) - len(" ".join(words[i:]))))
        options.append([" ".join(words[:cut]), " ".join(words[cut:])])
    return options


def place_labels(positions: dict, roads: list[list[tuple[int, int]]], names: dict) -> dict:
    """Put each name beside its dot where it covers the fewest other things. Returns id -> (lines, rect)."""
    dots = [pygame.Rect(x - 9, y - 9, 18, 18) for x, y in positions.values()]
    hills = [pygame.Rect(x - 13, y - 11, 26, 20) for x, y in (map_point(*m) for m in MOUNTAINS)]
    road_points = []
    for pts in roads:
        for a, b in zip(pts, pts[1:]):
            steps = max(1, int(math.dist(a, b) // 5))
            road_points += [(a[0] + (b[0] - a[0]) * i / steps, a[1] + (b[1] - a[1]) * i / steps) for i in range(steps)]
    placed: dict[str, tuple[list[str], pygame.Rect]] = {}
    line_h = font(LABEL_SIZE).get_linesize() - 2
    for lid, (x, y) in positions.items():
        best = None
        for extra, lines in enumerate(_label_options(names[lid])):
            w = max(font(LABEL_SIZE).size(line)[0] for line in lines)
            h = line_h * len(lines)
            spots = [("midbottom", (x, y - 9)), ("midtop", (x, y + 9)), ("midleft", (x + 12, y)),
                     ("midright", (x - 12, y)), ("bottomleft", (x + 5, y - 5)), ("topright", (x - 5, y + 5)),
                     ("bottomright", (x - 5, y - 5)), ("topleft", (x + 5, y + 5))]
            for rank, (anchor, point) in enumerate(spots):
                rect = pygame.Rect(0, 0, w, h)
                setattr(rect, anchor, point)
                cost = rank + extra * 6
                if rect.left < 36 or rect.right > W - 4 or rect.top < 40 or rect.bottom > H - 4:
                    cost += 1000
                cost += 1000 * sum(rect.colliderect(r) for r in KEEP_CLEAR)
                cost += 600 * sum(rect.colliderect(r) for _, r in placed.values())
                cost += 400 * sum(rect.colliderect(d) for d in dots)
                cost += 60 * sum(rect.colliderect(m) for m in hills)
                cost += 6 * sum(rect.collidepoint(pt) for pt in road_points)
                if best is None or cost < best[0]:
                    best = (cost, lines, rect)
        placed[lid] = (best[1], best[2])
    return placed


class MapScene(Scene):
    _labels: dict | None = None  # worked out once: the map never changes

    def __init__(self, engine: Engine):
        super().__init__()
        self.e = engine
        self.positions = {lid: map_point(lat, lon) for lid, (lat, lon) in MAP_PLACES.items()}
        if MapScene._labels is None:
            route = content.route()
            roads = [self.road_points(lm.id, k, edge) for lm in route.landmarks.values()
                     for k, edge in enumerate(lm.next)]
            names = {lid: MAP_NAMES.get(lid, route[lid].name.replace(" crossing", "").replace(" Crossing", ""))
                     for lid in self.positions}
            MapScene._labels = place_labels(self.positions, roads, names)

    def layout(self):
        self.buttons = [Button(pygame.Rect(W - 200, 46, 180, 44), "Back", lambda: self.finish(),
                               key=pygame.K_ESCAPE)]

    def roads_taken(self) -> set[tuple[str, int]]:
        s = self.e.state
        taken = set()
        for i, here in enumerate(s.path[:-1]):
            taken.add((here, s.roads[i] if i < len(s.roads) else 0))
        return taken

    def road_points(self, here: str, k: int, edge) -> list[tuple[int, int]]:
        a, b = self.positions[here], self.positions[edge.to]
        if k == 0:
            return [a, b]
        # A second road to the same place: bend it to one side.
        mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dy) or 1
        mid = (int(mx - dy / length * 24), int(my + dx / length * 24))
        return [a, mid, b]

    def draw_scene(self, surface):
        e = self.e
        s = e.state
        route = content.route()
        surface.fill((232, 216, 178))
        for i in range(0, W, 48):  # faint map grid
            pygame.draw.line(surface, (222, 204, 164), (i, 36), (i, H), 1)
        for i in range(36, H, 48):
            pygame.draw.line(surface, (222, 204, 164), (0, i), (W, i), 1)
        # The Pacific, a few mountains and a compass.
        pygame.draw.polygon(surface, (150, 184, 196), [(0, 36), (30, 36), (24, 160), (18, 300), (26, H), (0, H)])
        for lat, lon in MOUNTAINS:
            x, y = map_point(lat, lon)
            pygame.draw.polygon(surface, (184, 162, 126), [(x - 12, y + 8), (x, y - 10), (x + 12, y + 8)])
            pygame.draw.polygon(surface, (150, 126, 92), [(x - 12, y + 8), (x, y - 10), (x + 12, y + 8)], 1)
        cx, cy = W - 56, 160
        pygame.draw.polygon(surface, ACCENT, [(cx, cy - 22), (cx - 7, cy), (cx + 7, cy)])
        pygame.draw.polygon(surface, MUTED, [(cx, cy + 22), (cx - 7, cy), (cx + 7, cy)])
        text(surface, "N", (cx, cy - 46), 22, ACCENT, align="center", bold=True)
        status_bar(surface, e)
        text(surface, "Your route", (24, 44), 34, ACCENT, bold=True)
        taken = self.roads_taken()
        for lm in route.landmarks.values():
            for k, edge in enumerate(lm.next):
                pts = self.road_points(lm.id, k, edge)
                if (lm.id, k) in taken:
                    pygame.draw.lines(surface, ACCENT, False, pts, 5)
                else:
                    pygame.draw.lines(surface, (150, 130, 100), False, pts, 2)
        line_h = font(LABEL_SIZE).get_linesize() - 2
        for lid, (x, y) in self.positions.items():
            reached = lid in s.path
            pygame.draw.circle(surface, ACCENT if reached else PAPER, (x, y), 7)
            pygame.draw.circle(surface, INK, (x, y), 7, 2)
            lines, rect = MapScene._labels[lid]
            for i, line in enumerate(lines):
                text(surface, line, (rect.centerx, rect.y + i * line_h), LABEL_SIZE, INK if reached else MUTED,
                     align="center")
        # The wagon's position.
        if s.at_landmark:
            wx, wy = self.positions[s.location]
        else:
            pts = self.road_points(s.location, s.edge_index, e.edge)
            f = min(1.0, s.edge_progress / e.edge.miles) * (len(pts) - 1)
            seg = min(len(pts) - 2, int(f))
            a, b = pts[seg], pts[seg + 1]
            wx, wy = a[0] + (b[0] - a[0]) * (f - seg), a[1] + (b[1] - a[1]) * (f - seg)
        pygame.draw.circle(surface, BAD, (int(wx), int(wy)), 12, 4)
        text(surface, f"You have come {s.total_miles:,.0f} miles. About {e.miles_to_goal():,.0f} miles to go.",
             (24, H - 44), 26, INK)


# ========================================================================= rivers


class RiverScene(Scene):
    """Choose how to cross. Returns ford, caulk, ferry, wait, or None."""

    def __init__(self, engine: Engine):
        super().__init__()
        self.e = engine
        self.cond = engine.river_conditions()

    def layout(self):
        c = self.cond
        options = [("Ford the river", "ford"), ("Caulk the wagon and float", "caulk")]
        if c.has_ferry:
            options.append((f"Take the ferry ({money(c.ferry_cost)})", "ferry"))
        options += [("Wait a day", "wait"), ("Not yet", None)]
        self.buttons = button_grid([(label, (lambda k=key: self.finish(k))) for label, key in options],
                                   pygame.Rect(470, 300, 470, 0), 2, height=46, gap=10, size=24)
        self.advice = river.advice(c)
        self.ferry = river.ferry_text(c)

    def draw_scene(self, surface):
        e = self.e
        c = self.cond
        art.draw_river_crossing(surface, e.state.weather.label, c.depth, self.frame)
        status_bar(surface, e)
        box = pygame.Rect(16, 290, 440, 238)
        panel(surface, box, e.landmark.name)
        rows = [("Width", f"{c.width:,} feet"), ("Depth", f"{c.depth:.1f} feet"), ("Current", c.current)]
        for i, (label, value) in enumerate(rows):
            text(surface, label, (36, 336 + i * 28), 24, MUTED)
            text(surface, value, (160, 336 + i * 28), 24, INK, bold=label == "Depth")
        paragraph(surface, self.ferry, pygame.Rect(36, 424, 400, 50), 22, INK)
        paragraph(surface, self.advice, pygame.Rect(36, 474, 400, 50), 22, ACCENT)


class RapidScene(Scene):
    """Steer the raft. Tap a channel. Returns 0, 1 or 2 (left, center, right)."""

    def __init__(self, rapid, count: int):
        super().__init__()
        self.rapid = rapid
        self.count = count
        self.choice: int | None = None
        self.raft_y = 430.0
        self.lanes: list[pygame.Rect] = []

    def layout(self):
        self.buttons = button_grid([(label, (lambda i=i: self.steer(i))) for i, label in
                                    enumerate(("Left", "Center", "Right"))],
                                   pygame.Rect(170, H - 58, W - 340, 0), 3, height=44, gap=12)

    def steer(self, lane: int):
        if self.choice is None:
            self.choice = lane
            self.buttons = []

    def click(self, pos):
        for i, lane in enumerate(self.lanes):
            if lane.collidepoint(pos) and pos[1] < H - 70:
                self.steer(i)

    def update(self, dt_seconds):
        super().update(dt_seconds)
        if self.choice is not None:
            self.raft_y -= 320 * dt_seconds
            if self.raft_y < -40:
                self.finish(self.choice)

    def draw_scene(self, surface):
        self.lanes = art.draw_rapids(surface, self.rapid, self.frame, self.choice if self.choice is not None else 1,
                                     self.raft_y)
        box = pygame.Rect(16, 12, W - 32, 96)
        panel(surface, box, alpha=235)
        text(surface, f"Rapid {self.rapid.number} of {self.count}", (32, 22), 28, ACCENT, bold=True)
        paragraph(surface, self.rapid.describe(), pygame.Rect(32, 52, W - 64, 60), 22, INK)


# ======================================================================== hunting


class HuntScene(Scene):
    """Tap the animals as they run past. Returns (session, carried, left_behind, report)."""

    SPAWN_EVERY = 1.6

    def __init__(self, engine: Engine, rng: random.Random):
        super().__init__()
        self.e = engine
        self.rng = rng
        self.session = engine.hunt_start()
        self.queue = list(self.session.encounters)
        self.running: list[dict] = []
        self.dead: list[dict] = []
        self.popups: list[list] = []   # [text, x, y, color, time left]
        self.spawn_timer = 0.6
        self.flash = 0.0
        self.aim = (W // 2, H // 2)

    def layout(self):
        self.buttons = [Button(pygame.Rect(W - 200, H - 60, 180, 46), "Stop hunting", self.stop, key=pygame.K_ESCAPE)]

    def stop(self):
        carried, left, report = self.e.hunt_end(self.session)
        self.finish((self.session, carried, left, report))

    def handle(self, event):
        if event.type == pygame.MOUSEMOTION:
            self.aim = event.pos
        super().handle(event)

    def click(self, pos):
        if pos[1] < 44:
            return  # the top bar
        if self.e.state.inventory.ammo <= 0:
            self.popups.append(["Out of ammunition!", pos[0], pos[1], BAD, 1.2])
            return
        self.aim = pos
        if not self.running:
            return  # nothing in sight: don't waste a cartridge
        self.flash = 0.08
        target = None
        for a in self.running:
            if a["box"].inflate(24, 24).collidepoint(pos):
                target = a
                break
        nearest = target or (min(self.running, key=lambda a: abs(a["x"] - pos[0])) if self.running else None)
        result = self.e.hunt_shoot_aimed(self.session, nearest["animal"] if nearest else None, target is not None)
        if result.hit:
            self.running.remove(target)
            self.dead.append(target)
            self.popups.append([f"+{target['animal'].meat} lb", pos[0], pos[1] - 20, GOOD, 1.2])
        else:
            words = "Missed!" if "charged" not in result.message else "It charged!"
            self.popups.append([words, pos[0], pos[1] - 20, BAD, 1.0])
            if "charged" in result.message:
                self.popups.append([result.message.split(". ", 1)[-1], W // 2, 110, BAD, 3.0])

    def update(self, dt_seconds):
        super().update(dt_seconds)
        if self.done:
            return
        self.flash = max(0.0, self.flash - dt_seconds)
        self.spawn_timer -= dt_seconds
        if self.spawn_timer <= 0 and self.queue:
            animal = self.queue.pop(0)
            direction = self.rng.choice((-1, 1))
            speed = (110 + (1 - animal.skill) * 260) * self.rng.uniform(0.8, 1.2)
            self.running.append({
                "animal": animal,
                "x": -60.0 if direction > 0 else W + 60.0,
                "y": float(self.rng.randint(art.GROUND_Y + 40, 430)),
                "dir": direction,
                "speed": speed,
                "box": pygame.Rect(0, 0, 0, 0),
            })
            self.spawn_timer = self.SPAWN_EVERY
        for a in list(self.running):
            a["x"] += a["dir"] * a["speed"] * dt_seconds
            if a["x"] < -100 or a["x"] > W + 100:
                self.running.remove(a)
        for p in self.popups:
            p[4] -= dt_seconds
            p[2] -= 30 * dt_seconds
        self.popups = [p for p in self.popups if p[4] > 0]
        if not self.queue and not self.running and self.spawn_timer < -1.0:
            self.stop()

    def draw_scene(self, surface):
        e = self.e
        art.draw_sky(surface, e.state.weather.label, 0)
        art.draw_land(surface, e.region, "plains" if e.terrain == "plains" else "hills", 300)
        for a in sorted(self.dead + self.running, key=lambda a: a["y"]):
            a["box"] = art.draw_animal(surface, a["animal"].id, a["x"], a["y"], a["dir"], self.frame,
                                       dead=a in self.dead)
        x, y = self.aim
        pygame.draw.circle(surface, DARK, (x, y), 18, 2)
        pygame.draw.line(surface, DARK, (x - 26, y), (x + 26, y), 2)
        pygame.draw.line(surface, DARK, (x, y - 26), (x, y + 26), 2)
        if self.flash > 0:
            pygame.draw.circle(surface, (255, 240, 180), (x, y), 30)
        for msg, px, py, color, _ in self.popups:
            text(surface, msg, (int(px), int(py)), 30, color, align="center", bold=True)
        bar = pygame.Rect(0, 0, W, 40)
        pygame.draw.rect(surface, PARCHMENT, bar)
        pygame.draw.line(surface, ACCENT, (0, 40), (W, 40), 2)
        text(surface, f"Cartridges: {e.state.inventory.ammo}", (16, 10), 26, INK)
        text(surface, f"Meat: {self.session.meat} lb", (260, 10), 26, INK)
        text(surface, f"You can carry {hunting.carry_limit(e.state)} lb back", (460, 10), 24, MUTED)
        if self.time < 3:
            text(surface, "Tap the animals to shoot.", (W // 2, 60), 30, DARK, align="center", bold=True)
            if self.e.state.hunts.get(self.e.hunt_key):
                text(surface, "You've hunted here before. Game is getting scarce.", (W // 2, 94), 24, BAD,
                     align="center")


# ===================================================================== endings


class GraveScene(Scene):
    """A burial. Returns the epitaph typed (or an empty string)."""

    def __init__(self, person: Person):
        super().__init__()
        self.person = person
        self.field = TextField(pygame.Rect(W // 2 - 260, 430, 520, 44), "", limit=40)
        self.field.focused = True

    def layout(self):
        self.buttons = [Button(pygame.Rect(W // 2 - 90, 484, 180, 44), "Continue",
                               lambda: self.finish(self.field.value.strip()), key=pygame.K_RETURN)]

    def click(self, pos):
        self.field.focused = True

    def typed(self, chars):
        if self.field.focused and len(self.field.value) < self.field.limit:
            self.field.value += chars

    def key(self, event):
        if event.key == pygame.K_BACKSPACE:
            self.field.value = self.field.value[:-1]

    def draw_scene(self, surface):
        art.draw_sky(surface, "Cold", 0)
        art.draw_land(surface, "plains", "hills", 0)
        p = self.person
        died = dt.date.fromisoformat(p.death_date)
        art.draw_gravestone(surface, (W // 2, 230), [p.name, f"{died:%b} {died.day}, {died.year}",
                                                     p.cause_of_death or ""])
        place = p.death_place or "beside the trail"
        place = place if place.startswith("on the trail") else f"at {place}"
        text(surface, f"{p.name} is buried {place}.", (W // 2, 372), 26, DARK, align="center")
        text(surface, "Words for the grave marker (tap to type, or leave empty):", (W // 2, 402), 22, DARK,
             align="center")
        self.field.draw(surface, self.frame)


class EndingScene(Scene):
    def __init__(self, engine: Engine, score_lines: list[tuple[str, int]], total: int, high_score: bool):
        super().__init__()
        self.e = engine
        self.lines = score_lines
        self.total = total
        self.high_score = high_score

    def layout(self):
        self.buttons = [Button(pygame.Rect(W - 210, H - 62, 190, 48), "Continue", lambda: self.finish(),
                               key=pygame.K_RETURN)]

    def draw_scene(self, surface):
        e = self.e
        s = e.state
        if s.finished:
            art.draw_landmark(surface, "oregon_city", "goal", "northwest", "plains", "Warm", self.frame)
            box = pygame.Rect(20, 20, 560, H - 40)
            panel(surface, box, "Oregon City!")
            y = paragraph(surface, f"You reached the Willamette Valley on {date_text(s.date)}, after "
                          f"{s.days_on_trail} days on the trail.", pygame.Rect(40, 66, 520, 80), 24, INK)
            lost = [p for p in s.party if not p.alive]
            if lost:
                y = paragraph(surface, "Lost along the way: " + ", ".join(f"{p.name} ({p.cause_of_death})" for p in lost),
                              pygame.Rect(40, y + 4, 520, 80), 22, MUTED)
            y += 10
            for label, points in self.lines:
                text(surface, label, (40, y), 22, INK)
                text(surface, str(points), (540, y), 22, INK, align="right")
                y += 22
            text(surface, f"x{e.background.multiplier:g} for the {e.background.name.lower()}", (40, y), 22, MUTED)
            y += 30
            text(surface, "Total", (40, y), 30, ACCENT, bold=True)
            text(surface, f"{self.total:,}", (540, y), 30, ACCENT, align="right", bold=True)
            if self.high_score:
                text(surface, "A new high score!", (40, y + 40), 28, GOOD, bold=True)
        else:
            art.draw_sky(surface, "Heavy storm", 0)
            art.draw_land(surface, e.region, e.terrain, 0)
            leader = s.leader
            if not leader.alive and leader.death_date:
                died = dt.date.fromisoformat(leader.death_date)
                art.draw_gravestone(surface, (W // 2, 200), [leader.name, f"{died:%b} {died.day}, {died.year}",
                                                             leader.epitaph or ""])
            box = pygame.Rect(60, 380, W - 120, 90)
            panel(surface, box)
            paragraph(surface, s.game_over or "", pygame.Rect(80, 394, W - 160, 40), 26, BAD, bold=True)
            text(surface, f"You traveled {s.total_miles:,.0f} miles in {s.days_on_trail} days.", (80, 430), 24, MUTED)


class ScoresScene(Scene):
    def __init__(self, scores: list[dict]):
        super().__init__()
        self.scores = scores

    def layout(self):
        self.buttons = [Button(pygame.Rect(W - 200, H - 62, 180, 48), "Back", lambda: self.finish(),
                               key=pygame.K_ESCAPE)]

    def draw_scene(self, surface):
        surface.fill(PARCHMENT)
        text(surface, "Pioneers of the trail", (W // 2, 30), 44, ACCENT, align="center", bold=True)
        for i, row in enumerate(self.scores):
            y = 96 + i * 38
            text(surface, f"{i + 1}.", (220, y), 28, MUTED, align="right")
            text(surface, row["name"], (240, y), 28, INK)
            text(surface, row.get("background", ""), (520, y), 24, MUTED)
            text(surface, f"{row['score']:,}", (740, y), 28, INK, align="right")

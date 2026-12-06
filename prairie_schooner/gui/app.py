"""The pygame window and main loop.

The game draws on a fixed 960x540 canvas, which is scaled to fit the window with
bars at the sides if the shapes don't match. Taps and clicks are mapped back to
canvas coordinates, so every scene can work in one size.

The loop is async so the same code can run in a web browser with pygbag.
"""

from __future__ import annotations

import asyncio
import random

import pygame

from . import flow
from .widgets import DARK, H, W


class App:
    def __init__(self, seed: int | None = None, fast: bool = False, size: tuple[int, int] | None = None,
                 can_quit: bool = True):
        pygame.init()
        pygame.display.set_caption("Prairie Schooner")
        self.window = pygame.display.set_mode(size or (W, H), pygame.RESIZABLE)
        self.canvas = pygame.Surface((W, H)).convert()
        self.canvas.fill(DARK)
        self.snapshot = self.canvas.copy()
        self.seed = seed
        self.rng = random.Random(seed)  # for screen-only randomness: which animals appear, default names
        self.fast = fast
        self.can_quit = can_quit
        self.engine = None
        self.running = True
        self.scene = None
        self.flow = flow.root(self)
        self._advance(None, first=True)
        pygame.key.start_text_input()

    # -------------------------------------------------------------- scenes

    def _advance(self, value, first: bool = False) -> None:
        """Send the finished scene's result to the game flow and show the next scene."""
        old = self.scene
        if old is not None and old.modal and old.background is not None:
            self.snapshot = old.background  # don't stack one dimmed screen on another
        else:
            self.snapshot = self.canvas.copy()
        try:
            self.scene = next(self.flow) if first else self.flow.send(value)
        except StopIteration:
            self.running = False
            return
        self.scene.enter(self)

    # -------------------------------------------------------------- frames

    def view(self) -> tuple[pygame.Rect, float]:
        """Where the canvas sits in the window, and its scale."""
        ww, wh = self.window.get_size()
        scale = min(ww / W, wh / H)
        rect = pygame.Rect(0, 0, round(W * scale), round(H * scale))
        rect.center = (ww // 2, wh // 2)
        return rect, scale

    def to_canvas(self, pos: tuple[int, int]) -> tuple[int, int]:
        rect, scale = self.view()
        return int((pos[0] - rect.x) / scale), int((pos[1] - rect.y) / scale)

    def _canvas_event(self, event: pygame.event.Event) -> pygame.event.Event | None:
        """Turn window events into canvas events. Finger touches become clicks."""
        if event.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.MOUSEMOTION):
            if getattr(event, "touch", False):
                return None  # the matching FINGER event is handled instead
            data = dict(event.__dict__)
            data["pos"] = self.to_canvas(event.pos)
            return pygame.event.Event(event.type, data)
        if event.type == pygame.FINGERDOWN:
            ww, wh = self.window.get_size()
            pos = self.to_canvas((int(event.x * ww), int(event.y * wh)))
            return pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": pos, "button": 1})
        return event

    def tick(self, events: list[pygame.event.Event], dt: float) -> None:
        """One frame: handle input, update, draw."""
        for event in events:
            if event.type == pygame.QUIT:
                self.running = False
                return
            event = self._canvas_event(event)
            if event is None:
                continue
            self.scene.handle(event)
            if self.scene.done:
                break
        if not self.scene.done:
            self.scene.update(dt)
        self.canvas.fill(DARK)
        self.scene.draw(self.canvas)
        if self.scene.done:
            self._advance(self.scene.result)
        self.present()

    def present(self) -> None:
        self.window = pygame.display.get_surface()
        self.window.fill((0, 0, 0))
        rect, scale = self.view()
        if rect.size == (W, H):
            self.window.blit(self.canvas, rect)
        else:
            self.window.blit(pygame.transform.smoothscale(self.canvas, rect.size), rect)
        pygame.display.flip()

    # ---------------------------------------------------------------- loop

    async def run_async(self) -> None:
        clock = pygame.time.Clock()
        while self.running:
            dt = clock.tick(30) / 1000
            self.tick(pygame.event.get(), min(dt, 0.1))
            await asyncio.sleep(0)
        pygame.quit()


def run(seed: int | None = None, fast: bool = False) -> None:
    asyncio.run(App(seed=seed, fast=fast).run_async())

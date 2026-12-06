"""Colors, fonts, text and buttons for the pygame version."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Callable

import pygame

W, H = 960, 540  # the game draws at this size and scales to fit the window

# A warm, old-map palette.
PARCHMENT = (238, 225, 194)
PAPER = (246, 236, 212)
INK = (58, 40, 26)
MUTED = (125, 104, 82)
ACCENT = (172, 92, 38)
DARK = (34, 26, 20)
GOOD = (58, 116, 56)
BAD = (164, 48, 38)
WARN = (176, 124, 20)
BUTTON = (208, 172, 118)
BUTTON_HOVER = (226, 194, 142)
BUTTON_OFF = (196, 186, 166)
SHADOW = (0, 0, 0, 90)

STYLE_COLORS = {"good": GOOD, "bad": BAD, "death": BAD, "warn": WARN, "info": INK}


@lru_cache(maxsize=None)
def font(size: int, bold: bool = False) -> pygame.font.Font:
    f = pygame.font.Font(None, size)
    f.set_bold(bold)
    return f


@lru_cache(maxsize=2048)
def _render(text: str, size: int, color: tuple, bold: bool) -> pygame.Surface:
    return font(size, bold).render(text, True, color)


def text(surface: pygame.Surface, msg: str, pos: tuple[int, int], size: int = 24, color=INK,
         align: str = "left", bold: bool = False) -> pygame.Rect:
    """Draw one line of text. ``align`` is left, center or right of ``pos``."""
    img = _render(msg, size, tuple(color), bold)
    rect = img.get_rect()
    if align == "center":
        rect.midtop = pos
    elif align == "right":
        rect.topright = pos
    else:
        rect.topleft = pos
    surface.blit(img, rect)
    return rect


def wrap(msg: str, size: int, width: int, bold: bool = False) -> list[str]:
    f = font(size, bold)
    lines: list[str] = []
    for paragraph in msg.split("\n"):
        words = paragraph.split(" ")
        line = ""
        for word in words:
            trial = f"{line} {word}".strip()
            if f.size(trial)[0] <= width or not line:
                line = trial
            else:
                lines.append(line)
                line = word
        lines.append(line)
    return lines


def paragraph(surface: pygame.Surface, msg: str, rect: pygame.Rect, size: int = 24, color=INK,
              bold: bool = False, align: str = "left") -> int:
    """Draw wrapped text inside ``rect``. Returns the y just below the last line."""
    y = rect.top
    line_height = font(size, bold).get_linesize()
    for line in wrap(msg, size, rect.width, bold):
        x = rect.centerx if align == "center" else rect.left
        text(surface, line, (x, y), size, color, align=align, bold=bold)
        y += line_height
    return y


def panel(surface: pygame.Surface, rect: pygame.Rect, title: str | None = None, alpha: int = 255) -> None:
    shade = pygame.Surface(rect.size, pygame.SRCALPHA)
    shade.fill((0, 0, 0, 70))
    surface.blit(shade, rect.move(4, 5))
    body = pygame.Surface(rect.size, pygame.SRCALPHA)
    body.fill((*PAPER, alpha))
    surface.blit(body, rect)
    pygame.draw.rect(surface, ACCENT, rect, 3, border_radius=6)
    pygame.draw.rect(surface, (*MUTED,), rect.inflate(-10, -10), 1, border_radius=4)
    if title:
        text(surface, title, (rect.x + 18, rect.y + 14), 32, ACCENT, bold=True)


def dim(surface: pygame.Surface, amount: int = 120) -> None:
    shade = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
    shade.fill((20, 14, 10, amount))
    surface.blit(shade, (0, 0))


@dataclass
class Button:
    rect: pygame.Rect
    label: str
    action: Callable[[], None]
    enabled: bool = True
    key: int | None = None       # optional keyboard shortcut
    size: int = 26
    hover: bool = False

    def draw(self, surface: pygame.Surface) -> None:
        color = BUTTON_OFF if not self.enabled else (BUTTON_HOVER if self.hover else BUTTON)
        pygame.draw.rect(surface, (90, 60, 35), self.rect.move(0, 3), border_radius=8)
        pygame.draw.rect(surface, color, self.rect, border_radius=8)
        pygame.draw.rect(surface, (120, 78, 40), self.rect, 2, border_radius=8)
        color = MUTED if not self.enabled else INK
        room = self.rect.width - 16
        size = self.size
        while font(size).size(self.label)[0] > room and size > self.size - 4:
            size -= 1
        lines = [self.label]
        if font(size).size(self.label)[0] > room:
            # Too long for one line: use two, shrinking only if it must.
            size = self.size - 2
            while True:
                lines = wrap(self.label, size, room)
                height = len(lines) * font(size).get_linesize()
                if (len(lines) <= 2 and height <= self.rect.height - 4) or size <= 14:
                    break
                size -= 1
        line_h = font(size).get_linesize()
        y = self.rect.centery - line_h * len(lines) / 2
        for line in lines:
            img = _render(line, size, color, False)
            surface.blit(img, img.get_rect(midtop=(self.rect.centerx, round(y))))
            y += line_h

    def hit(self, pos: tuple[int, int]) -> bool:
        return self.enabled and self.rect.collidepoint(pos)


def button_column(labels_actions: list[tuple[str, Callable[[], None]]], x: int, y: int, width: int,
                  height: int = 44, gap: int = 10, size: int = 26) -> list[Button]:
    """Stack buttons top to bottom. Number keys 1-9 work as shortcuts."""
    buttons = []
    for i, (label, action) in enumerate(labels_actions):
        key = pygame.K_1 + i if i < 9 else None
        buttons.append(Button(pygame.Rect(x, y + i * (height + gap), width, height), label, action, key=key, size=size))
    return buttons


def button_grid(labels_actions: list[tuple[str, Callable[[], None]]], rect: pygame.Rect, cols: int,
                height: int = 46, gap: int = 10, size: int = 24) -> list[Button]:
    width = (rect.width - gap * (cols - 1)) // cols
    buttons = []
    for i, (label, action) in enumerate(labels_actions):
        r, c = divmod(i, cols)
        key = pygame.K_1 + i if i < 9 else None
        box = pygame.Rect(rect.x + c * (width + gap), rect.y + r * (height + gap), width, height)
        buttons.append(Button(box, label, action, key=key, size=size))
    return buttons

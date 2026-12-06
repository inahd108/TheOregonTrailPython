"""Terminal helpers built on rich: styled output, menus and keyboard input.

Input, sleeping and the clock are passed in, so tests can script a whole game.
"""

from __future__ import annotations

import os
import sys
import time
from typing import Callable, Sequence

from rich.console import Console
from rich.theme import Theme

# A warm "old map" palette.
THEME = Theme({
    "heading": "bold dark_orange",
    "title": "bold dark_orange3",
    "text": "wheat1",
    "muted": "grey58",
    "accent": "tan",
    "info": "wheat1",
    "good": "pale_green3",
    "bad": "indian_red1",
    "death": "bold red3",
    "warn": "bold gold3",
    "key": "bold dark_orange",
})


class QuitGame(Exception):
    """The player closed the input (Ctrl+D) or asked to quit."""


class Terminal:
    def __init__(
        self,
        console: Console | None = None,
        input_func: Callable[[], str] | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
        delay: float = 0.35,
        interactive: bool | None = None,
    ):
        self.console = console or Console(theme=THEME, highlight=False)
        self._input = input_func or input
        self.sleep = sleep
        self.clock = clock
        self.delay = delay
        self.interactive = sys.stdin.isatty() if interactive is None else interactive

    # ----------------------------------------------------------- output

    @property
    def width(self) -> int:
        return self.console.width

    @property
    def narrow(self) -> bool:
        """True on small screens, such as a phone held upright."""
        return self.console.width < 72

    def print(self, *args, **kwargs) -> None:
        self.console.print(*args, **kwargs)

    def say(self, text: str = "", style: str = "text") -> None:
        self.console.print(text, style=style)

    def blank(self) -> None:
        self.console.print()

    def heading(self, text: str) -> None:
        self.console.rule(f"[heading]{text}[/]", style="accent")

    def clear(self) -> None:
        if self.interactive:
            self.console.clear()
        else:
            self.console.print()

    # ------------------------------------------------------------ input

    def read(self) -> str:
        try:
            return self._input()
        except EOFError:
            raise QuitGame from None

    def ask(self, prompt: str) -> str:
        self.console.print(f"[key]>[/] [text]{prompt}[/] ", end="")
        return self.read().strip()

    def pause(self, prompt: str = "Press Enter to continue.") -> None:
        self.console.print(f"[muted]{prompt}[/] ", end="")
        self.read()

    def choose(self, prompt: str, options: Sequence[str], back: str | None = None) -> int | None:
        """Show a numbered menu. Returns the chosen index, or None for ``back``."""
        for i, option in enumerate(options, 1):
            self.console.print(f"  [key]{i}.[/] [text]{option}[/]")
        if back:
            self.console.print(f"  [key]0.[/] [muted]{back}[/]")
        while True:
            answer = self.ask(prompt)
            if back and answer in ("0", ""):
                return None
            if answer.isdigit() and 1 <= int(answer) <= len(options):
                return int(answer) - 1
            self.say(f"Please type a number from {0 if back else 1} to {len(options)}.", "muted")

    def ask_int(self, prompt: str, low: int, high: int) -> int | None:
        """Ask for a whole number. Returns None if the player just presses Enter."""
        while True:
            answer = self.ask(prompt)
            if answer == "":
                return None
            if answer.isdigit() and low <= int(answer) <= high:
                return int(answer)
            self.say(f"Please type a number from {low} to {high}, or press Enter to cancel.", "muted")

    def ask_yes(self, prompt: str, default: bool = True) -> bool:
        hint = "Y/n" if default else "y/N"
        while True:
            answer = self.ask(f"{prompt} ({hint})").lower()
            if answer == "":
                return default
            if answer in ("y", "yes"):
                return True
            if answer in ("n", "no"):
                return False

    # -------------------------------------------------- real-time input

    def key_pressed(self) -> bool:
        """True if the player pressed Enter since the last check. Never blocks."""
        if not self.interactive:
            return False
        try:
            if os.name == "nt":
                import msvcrt

                hit = False
                while msvcrt.kbhit():
                    msvcrt.getwch()
                    hit = True
                return hit
            import select

            ready, _, _ = select.select([sys.stdin], [], [], 0)
            if ready:
                sys.stdin.readline()
                return True
        except (OSError, ValueError, ImportError):
            pass
        return False

    def flush_input(self) -> None:
        """Throw away anything typed ahead, so it isn't read as an answer."""
        if not self.interactive:
            return
        try:
            if os.name == "nt":
                import msvcrt

                while msvcrt.kbhit():
                    msvcrt.getwch()
            else:
                import termios

                termios.tcflush(sys.stdin, termios.TCIFLUSH)
        except (OSError, ValueError, ImportError):
            pass

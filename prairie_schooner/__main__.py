"""Run the game: ``python -m prairie_schooner``."""

from __future__ import annotations

import argparse

from rich.console import Console

from .game import TerminalGame
from .ui.console import THEME, Terminal


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="prairie-schooner", description="A wagon-trail survival game set in 1849.")
    parser.add_argument("--fast", action="store_true", help="skip the travel animation")
    parser.add_argument("--delay", type=float, default=0.35, help="seconds per day of travel animation")
    parser.add_argument("--seed", type=int, default=None, help="random seed, for a repeatable game")
    parser.add_argument("--no-color", action="store_true", help="plain text, no colors")
    args = parser.parse_args(argv)

    console = Console(theme=THEME, highlight=False, no_color=args.no_color)
    term = Terminal(console=console, delay=0 if args.fast else args.delay)
    try:
        TerminalGame(term, seed=args.seed).run()
    except KeyboardInterrupt:
        console.print("\nSafe travels.")


if __name__ == "__main__":
    main()

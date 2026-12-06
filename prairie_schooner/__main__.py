"""Run the game: ``python -m prairie_schooner`` (add ``--gui`` for the graphical version)."""

from __future__ import annotations

import argparse
import os
import sys


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="prairie-schooner", description="A wagon-trail survival game set in 1849.")
    parser.add_argument("--gui", action="store_true", help="play the graphical version (needs pygame)")
    parser.add_argument("--fast", action="store_true", help="skip the travel animation")
    parser.add_argument("--delay", type=float, default=0.35, help="seconds per day of travel animation")
    parser.add_argument("--seed", type=int, default=None, help="random seed, for a repeatable game")
    parser.add_argument("--no-color", action="store_true", help="plain text, no colors")
    args = parser.parse_args(argv)

    if args.gui:
        run_gui(args)
    else:
        run_terminal(args)


def run_gui(args: argparse.Namespace) -> None:
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
    try:
        import pygame  # noqa: F401
    except ImportError:
        sys.exit("The graphical version needs pygame. Install it with:\n\n"
                 "    pip install pygame-ce\n\n"
                 "or play in the terminal by leaving out --gui.")
    from .gui.app import run

    try:
        run(seed=args.seed, fast=args.fast)
    except KeyboardInterrupt:
        pass


def run_terminal(args: argparse.Namespace) -> None:
    from rich.console import Console

    from .game import TerminalGame
    from .ui.console import THEME, Terminal

    console = Console(theme=THEME, highlight=False, no_color=args.no_color)
    term = Terminal(console=console, delay=0 if args.fast else args.delay)
    try:
        TerminalGame(term, seed=args.seed).run()
    except KeyboardInterrupt:
        console.print("\nSafe travels.")


if __name__ == "__main__":
    main()

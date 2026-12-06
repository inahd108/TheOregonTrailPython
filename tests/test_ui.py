"""Play whole games through the real terminal screens, with a bot answering every prompt."""

import io
import random

from rich.console import Console

from prairie_schooner import save
from prairie_schooner.game import TerminalGame
from prairie_schooner.ui.console import THEME, QuitGame, Terminal


class BotTerminal(Terminal):
    """Answers menus like a reasonable player, based on the prompt and options shown."""

    def __init__(self, seed, max_prompts=5000, quit_after_game=True, save_at=None, width=100):
        self.out = io.StringIO()
        console = Console(file=self.out, theme=THEME, width=width, force_terminal=False, color_system=None)
        self.now = 0.0
        super().__init__(console=console, input_func=self._read, sleep=lambda s: None,
                         clock=self._clock, delay=0, interactive=False)
        self.rng = random.Random(seed)
        self.prompts = 0
        self.max_prompts = max_prompts
        self.games_started = 0
        self.save_at = save_at
        self.shopping = []
        self.shopped_at = set()
        self.game = None

    # Hunting reads a bare line after "FIRE!" and times it.
    def _read(self):
        self.now += self.rng.uniform(0.25, 0.7)
        return ""

    def _clock(self):
        return self.now

    def _tick(self):
        self.prompts += 1
        if self.prompts > self.max_prompts:
            raise AssertionError("The bot got stuck in a loop of prompts.")

    @property
    def state(self):
        return self.game.engine.state if self.game and self.game.engine else None

    def pause(self, prompt="Press Enter to continue."):
        self._tick()

    def ask(self, prompt):
        self._tick()
        if "background" in prompt:
            return "2"
        if "Which item" in prompt:
            if self.shopping:
                return self.shopping.pop(0)
            return ""
        if "grave" in prompt:
            return "Gone but not forgotten"
        return ""

    def ask_int(self, prompt, low, high):
        self._tick()
        if "How many?" in prompt:
            return min(high, self._want)
        if "rest" in prompt:
            return 2
        return low

    def ask_yes(self, prompt, default=True):
        self._tick()
        if "shot" in prompt:
            return True
        if "toll" in prompt:
            return True
        if "trade" in prompt:
            return self.rng.random() < 0.3
        return default

    def choose(self, prompt, options, back=None):
        self._tick()
        s = self.state
        labels = list(options)

        def pick(text):
            return next(i for i, o in enumerate(labels) if o.startswith(text))

        if prompt == "What would you like to do?" and labels[0] == "Start a new journey":
            if self.games_started:
                raise QuitGame
            self.games_started += 1
            return 0
        if prompt == "Choose a month:":
            return 1
        if prompt == "How will you cross?":
            ferry = [i for i, o in enumerate(labels) if o.startswith("Take the ferry")]
            if ferry:
                cost = float(labels[ferry[0]].split("$")[1].rstrip(")").replace(",", ""))
                if cost * 100 <= s.inventory.cash:
                    return ferry[0]
            return 1 if "Fording would be risky" in self.out.getvalue()[-400:] else 0
        if prompt == "Which way will you steer?":
            return self.rng.randrange(3)
        if prompt == "Which way will you go?":
            return self.rng.randrange(len(labels))
        if prompt == "What would you like to do?" and s is not None:
            if self.save_at is not None and s.days_on_trail >= self.save_at and "Save and quit to the title screen" in labels:
                self.save_at = None
                return pick("Save and quit")
            if "Buy supplies" in labels and s.location not in self.shopped_at:
                self.shopped_at.add(s.location)
                self._queue_shopping()
                return pick("Buy supplies")
            if s.inventory.food < 60 and s.inventory.ammo > 0 and s.hunts.get(self.game.engine.hunt_key, 0) < 2:
                return pick("Go hunting")
            if s.alive and min(p.health for p in s.alive) < 30 and self.rng.random() < 0.5:
                return pick("Stop to rest") if "Stop to rest" in labels else pick("Rest here")
            roll = self.rng.random()
            if roll < 0.03:
                return pick("Check supplies")
            if roll < 0.06:
                return pick("Look at the map")
            if roll < 0.08 and "Talk to people" in labels:
                return pick("Talk to people")
            if roll < 0.1:
                return pick("Change pace")
            return 0
        return 0

    def _queue_shopping(self):
        s = self.state
        plan = []
        if s.inventory.oxen < 6:
            plan.append(("1", 3 if s.location == "independence" else 1))
        if s.inventory.food < 600:
            plan.append(("2", (800 - s.inventory.food) // 10))
        if s.inventory.clothing < 10:
            plan.append(("3", 10 - s.inventory.clothing))
        if s.inventory.ammo < 100:
            plan.append(("4", 5))
        if s.inventory.medicine < 1:
            plan.append(("5", 1))
        self.shopping = [num for num, _ in plan]
        self._amounts = [amount for _, amount in plan]

    @property
    def _want(self):
        return self._amounts.pop(0) if getattr(self, "_amounts", None) else 1


def play(seed, **kwargs):
    term = BotTerminal(seed, **kwargs)
    game = TerminalGame(term, seed=seed)
    term.game = game
    term.shopping = []
    # Shopping at Independence happens before the bot sees a menu, so queue it up front.
    term.shopped_at.add("independence")
    term.shopping = ["1", "2", "3", "4", "5", "6"]
    term._amounts = [3, 100, 10, 6, 2, 1]
    game.run()
    return term, game


def test_whole_games_play_through_the_screens():
    endings = []
    for seed in range(12):
        term, game = play(seed)
        s = game.engine.state
        assert s.over
        endings.append(s.finished)
        text = term.out.getvalue()
        assert "Doyle & Sons" in text
        assert ("You reached Oregon City" in text) or ("The end of the trail" in text)
    assert any(endings), "The bot should reach Oregon at least once in 12 games."


def test_save_and_continue_through_the_screens():
    term, game = play(3, save_at=20)
    # The bot saved and went back to the title, where it quits.
    assert save.has_save()
    saved_day = game.engine.state.days_on_trail

    term2 = BotTerminal(3)
    game2 = TerminalGame(term2, seed=3)
    term2.game = game2
    term2.games_started = 1  # don't start a new game; continue instead
    original_choose = term2.choose

    def choose(prompt, options, back=None):
        if "Continue your saved journey" in options:
            if not getattr(term2, "_continued", False):
                term2._continued = True
                return options.index("Continue your saved journey")
            raise QuitGame
        return original_choose(prompt, options, back)

    term2.choose = choose
    game2.run()
    assert game2.engine.state.days_on_trail >= saved_day
    assert game2.engine.state.over
    assert not save.has_save()  # a finished game removes its save


def test_high_score_is_recorded_on_arrival():
    for seed in range(20):
        term, game = play(seed)
        if game.engine.state.finished:
            total, _ = game.engine.score()
            lowest_default = min(row["score"] for row in save.DEFAULT_SCORES)
            if total > lowest_default:
                assert game.engine.state.leader.name in [row["name"] for row in save.high_scores()]
            return
    raise AssertionError("No bot game reached Oregon in 20 tries.")


def test_games_play_on_a_phone_sized_screen():
    for seed in range(3):
        term, game = play(seed, width=44)
        assert game.engine.state.over
        assert "PRAIRIE SCHOONER" in term.out.getvalue()

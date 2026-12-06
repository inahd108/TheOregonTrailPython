"""Saving games and keeping the high-score table, as JSON files in the player's home folder.

Set the PRAIRIE_SCHOONER_HOME environment variable to keep them somewhere else.
"""

from __future__ import annotations

import json
import os
import random
from pathlib import Path

from .engine import Engine
from .state import GameState

SAVE_VERSION = 1

# Fictional pioneers so the table isn't empty the first time.
DEFAULT_SCORES = [
    {"name": "Ezekiel Moss", "score": 7200, "background": "Schoolteacher"},
    {"name": "Hannah Price", "score": 5400, "background": "Blacksmith"},
    {"name": "Josiah Webb", "score": 4100, "background": "Doctor"},
    {"name": "Lydia Crane", "score": 3000, "background": "Doctor"},
    {"name": "Amos Tuttle", "score": 2200, "background": "Merchant"},
    {"name": "Mercy Holt", "score": 1500, "background": "Merchant"},
    {"name": "Obadiah Finch", "score": 900, "background": "Merchant"},
]
MAX_SCORES = 10


def home() -> Path:
    path = Path(os.environ.get("PRAIRIE_SCHOONER_HOME") or Path.home() / ".prairie_schooner")
    path.mkdir(parents=True, exist_ok=True)
    return path


def save_path() -> Path:
    return home() / "save.json"


def scores_path() -> Path:
    return home() / "highscores.json"


# ---------------------------------------------------------------- saved games


def save_game(engine: Engine) -> Path:
    payload = {
        "version": SAVE_VERSION,
        "state": engine.state.to_dict(),
        "rng": _encode_rng(engine.rng.getstate()),
    }
    path = save_path()
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, indent=1), encoding="utf-8")
    tmp.replace(path)
    return path


def has_save() -> bool:
    return save_path().exists()


def load_game() -> Engine:
    payload = json.loads(save_path().read_text(encoding="utf-8"))
    if payload.get("version") != SAVE_VERSION:
        raise ValueError("This saved game is from a different version of the game.")
    rng = random.Random()
    rng.setstate(_decode_rng(payload["rng"]))
    return Engine(GameState.from_dict(payload["state"]), rng)


def delete_save() -> None:
    if save_path().exists():
        save_path().unlink()


def _encode_rng(state: tuple) -> list:
    version, internal, gauss = state
    return [version, list(internal), gauss]


def _decode_rng(data: list) -> tuple:
    version, internal, gauss = data
    return (version, tuple(internal), gauss)


# ---------------------------------------------------------------- high scores


def high_scores() -> list[dict]:
    path = scores_path()
    if not path.exists():
        return list(DEFAULT_SCORES)
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return list(DEFAULT_SCORES)


def qualifies(score: int) -> bool:
    scores = high_scores()
    return score > 0 and (len(scores) < MAX_SCORES or score > scores[-1]["score"])


def add_high_score(name: str, score: int, background: str) -> list[dict]:
    scores = high_scores()
    scores.append({"name": name, "score": score, "background": background})
    scores.sort(key=lambda s: s["score"], reverse=True)
    scores = scores[:MAX_SCORES]
    scores_path().write_text(json.dumps(scores, indent=1), encoding="utf-8")
    return scores

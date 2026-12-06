import pytest

from prairie_schooner.engine import Engine

NAMES = ["Ada", "Ben", "Cora", "Dell", "Ezra"]


@pytest.fixture(autouse=True)
def isolated_home(tmp_path, monkeypatch):
    """Keep saves and high scores out of the real home folder."""
    monkeypatch.setenv("PRAIRIE_SCHOONER_HOME", str(tmp_path / "home"))


@pytest.fixture
def engine():
    """A new game with a sensible outfit, standing in Independence."""
    e = Engine.new_game("doctor", NAMES, 4, seed=1)
    e.buy("oxen", 3)
    e.buy("food", 100)
    e.buy("clothing", 10)
    e.buy("ammo", 5)
    e.buy("medicine", 1)
    return e

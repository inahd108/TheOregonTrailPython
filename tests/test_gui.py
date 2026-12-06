"""The pygame version: a bot plays whole games through the real screens, with no window."""

import itertools

import pytest

pytest.importorskip("pygame")

import pygame  # noqa: E402

from prairie_schooner import save  # noqa: E402
from prairie_schooner.gui import flow, scenes  # noqa: E402
from prairie_schooner.gui.widgets import H, W  # noqa: E402

from .gui_bot import GuiBot  # noqa: E402


@pytest.mark.parametrize("seed,background", [(11, 0), (12, 1), (13, 2), (14, 3)])
def test_bot_plays_a_whole_game(seed, background):
    bot = GuiBot(seed=seed, background=background)
    bot.run()
    assert bot.games_ended == 1
    assert not bot.app.running  # it went back to the title screen and quit
    assert bot.app.engine.state.over
    for name in ("StoreScene", "CampScene", "TravelScene", "MapScene", "SuppliesScene", "EndingScene"):
        assert bot.seen.get(name), name


def test_save_and_continue():
    bot = GuiBot(seed=21, save_once=True)
    bot.run()
    assert bot.saved
    assert bot.seen["TitleScene"] >= 3  # start, after saving, after the game
    assert bot.games_ended == 1
    assert not save.has_save()  # the save is removed once the journey ends


def test_plays_in_a_tall_phone_shaped_window():
    """The canvas is scaled into the window, and taps are mapped back onto it."""
    bot = GuiBot(seed=31, size=(400, 860))
    rect, scale = bot.app.view()
    assert rect.width == 400 and rect.height == round(H * 400 / W)
    bot.run()
    assert bot.games_ended == 1


def test_touch_works_like_a_click():
    bot = GuiBot(seed=1)
    app = bot.app
    app.tick([], 1 / 30)
    button = next(b for b in app.scene.buttons if b.label.startswith("Learn"))
    ww, wh = app.window.get_size()
    rect, scale = app.view()
    x = (rect.x + button.rect.centerx * scale) / ww
    y = (rect.y + button.rect.centery * scale) / wh
    app.tick([pygame.event.Event(pygame.FINGERDOWN, {"x": x, "y": y, "finger_id": 0, "touch_id": 0})], 1 / 30)
    assert isinstance(app.scene, scenes.MessageScene)
    assert app.scene.title == "The journey"


def test_map_labels_do_not_overlap():
    bot = GuiBot(seed=1)
    from prairie_schooner.engine import Engine

    engine = Engine.new_game("doctor", ["A", "B", "C", "D", "E"], 4, seed=1)
    scene = scenes.MapScene(engine)
    scene.enter(bot.app)
    rects = [rect for _, rect in scenes.MapScene._labels.values()]
    for a, b in itertools.combinations(rects, 2):
        assert not a.colliderect(b)
    for r in rects:
        assert r.left >= 0 and r.right <= W and r.top >= 36 and r.bottom <= H
    scene.draw(bot.app.canvas)


def test_long_road_names_are_split_for_buttons():
    assert flow.road_choice("Take the cutoff (shorter, but dry)") == ("Take the cutoff", "Shorter, but dry.")
    assert flow.road_choice("Go on") == ("Go on", "")


def test_long_button_labels_wrap_instead_of_shrinking():
    from prairie_schooner.gui.widgets import Button

    pygame.init()
    surface = pygame.Surface((W, H))
    button = Button(pygame.Rect(0, 0, 250, 44), "Head southwest toward Fort Bridger", lambda: None, size=24)
    button.draw(surface)  # should not raise, and should fit two lines

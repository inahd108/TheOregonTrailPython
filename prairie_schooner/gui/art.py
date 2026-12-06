"""Everything the pygame version draws, made from simple shapes (no image files).

The wagon travels west, so it faces left and the land scrolls to the right.
"""

from __future__ import annotations

import math
import random
from functools import lru_cache

import pygame

from .widgets import H, W

GROUND_Y = 330          # where the land meets the sky in travel scenes
TRAIL_Y = 372           # where the wagon wheels touch the trail

SKIES = {
    "fair": ((104, 156, 208), (232, 218, 184)),
    "hot": ((140, 168, 204), (246, 212, 150)),
    "storm": ((84, 90, 102), (168, 164, 154)),
    "cold": ((146, 164, 186), (226, 228, 232)),
}

GROUND = {
    "plains": (178, 170, 94),
    "high_desert": (196, 176, 128),
    "mountains": (126, 140, 96),
    "northwest": (84, 124, 70),
}

FAR = {
    "plains": (160, 158, 136),
    "high_desert": (178, 150, 120),
    "mountains": (118, 128, 152),
    "northwest": (96, 120, 120),
}


def sky_kind(weather_label: str) -> str:
    if weather_label in ("Rain", "Heavy storm"):
        return "storm"
    if weather_label in ("Snow", "Blizzard", "Cold", "Very cold"):
        return "cold"
    if weather_label in ("Hot", "Very hot"):
        return "hot"
    return "fair"


@lru_cache(maxsize=16)
def _gradient(kind: str, height: int) -> pygame.Surface:
    top, bottom = SKIES[kind]
    surf = pygame.Surface((W, height))
    for y in range(height):
        f = y / max(1, height - 1)
        color = [round(top[i] + (bottom[i] - top[i]) * f) for i in range(3)]
        pygame.draw.line(surf, color, (0, y), (W, y))
    return surf


def shade(color, amount: float):
    """Darken (amount < 0) or lighten (amount > 0) a color."""
    if amount < 0:
        return tuple(max(0, round(c * (1 + amount))) for c in color)
    return tuple(min(255, round(c + (255 - c) * amount)) for c in color)


# ------------------------------------------------------------------ sky


def draw_sky(surface: pygame.Surface, weather_label: str, scroll: float, height: int = GROUND_Y) -> None:
    kind = sky_kind(weather_label)
    surface.blit(_gradient(kind, height), (0, 0))
    if kind in ("fair", "hot"):
        sun = (248, 226, 150) if kind == "fair" else (252, 214, 120)
        pygame.draw.circle(surface, shade(sun, 0.4), (820, 78), 46)
        pygame.draw.circle(surface, sun, (820, 78), 36)
    cloud = (250, 248, 240) if kind in ("fair", "hot") else (150, 152, 158) if kind == "storm" else (236, 238, 242)
    count = 3 if kind in ("fair", "hot") else 7
    for i in range(count):
        x = (i * 263 + scroll * 0.05) % (W + 300) - 150
        y = 40 + (i * 53) % 110
        for dx, dy, r in ((0, 0, 26), (26, -10, 30), (54, 0, 24), (28, 8, 24)):
            pygame.draw.circle(surface, cloud, (int(x + dx), int(y + dy)), r)


def draw_weather(surface: pygame.Surface, weather_label: str, frame: int) -> None:
    rng = random.Random(frame // 2)
    if weather_label in ("Rain", "Heavy storm"):
        n = 90 if weather_label == "Rain" else 200
        for _ in range(n):
            x, y = rng.randrange(W + 40), rng.randrange(H)
            pygame.draw.line(surface, (180, 190, 210), (x, y), (x - 6, y + 16), 1)
    elif weather_label in ("Snow", "Blizzard"):
        n = 80 if weather_label == "Snow" else 220
        for i in range(n):
            x = (rng.randrange(W) + frame * (1 + i % 3)) % W
            y = (rng.randrange(H) + frame * (2 + i % 2)) % H
            pygame.draw.circle(surface, (250, 250, 252), (x, y), 2 + i % 2)


# ----------------------------------------------------------------- land


def _ridge(seed: int, scroll: float, base_y: int, amplitude: int, spikes: bool, color, surface) -> None:
    """A repeating line of hills or peaks across the screen."""
    rng = random.Random(seed)
    peaks = [(rng.uniform(0.4, 1.0), rng.uniform(0.6, 1.4)) for _ in range(12)]
    period = 1600
    pts = [(0, H)]
    for px in range(0, W + 20, 8 if not spikes else 4):
        world = (px - scroll) % period
        idx = int(world // (period / len(peaks)))
        height, width = peaks[idx % len(peaks)]
        local = (world % (period / len(peaks))) / (period / len(peaks))
        if spikes:
            y = base_y - amplitude * height * (1 - abs(local - 0.5) * 2)
        else:
            y = base_y - amplitude * height * math.sin(local * math.pi) ** 1.5
        pts.append((px, y))
    pts.append((W, H))
    pygame.draw.polygon(surface, color, pts)
    if spikes:  # snow caps
        for i in range(1, len(pts) - 1):
            x, y = pts[i]
            if y < base_y - amplitude * 0.75:
                pygame.draw.line(surface, (240, 242, 246), (x, y), (x, y + 6), 3)


def draw_land(surface: pygame.Surface, region: str, terrain: str, scroll: float, frame: int = 0) -> None:
    far = FAR.get(region, FAR["plains"])
    ground = GROUND.get(region, GROUND["plains"])
    if terrain == "mountains":
        _ridge(3, scroll * 0.08, GROUND_Y - 20, 170, True, far, surface)
        _ridge(5, scroll * 0.25, GROUND_Y + 5, 90, True, shade(far, -0.18), surface)
    elif terrain == "hills":
        _ridge(7, scroll * 0.08, GROUND_Y - 10, 60, False, far, surface)
        _ridge(9, scroll * 0.3, GROUND_Y + 5, 50, False, shade(ground, -0.15), surface)
    else:
        _ridge(11, scroll * 0.08, GROUND_Y, 24, False, far, surface)
    pygame.draw.rect(surface, ground, (0, GROUND_Y, W, H - GROUND_Y))
    # The trail: a dusty band with wheel ruts.
    trail = shade(ground, -0.2)
    pygame.draw.rect(surface, (176, 146, 104), (0, TRAIL_Y - 18, W, 30))
    for y in (TRAIL_Y - 10, TRAIL_Y + 4):
        pygame.draw.line(surface, (150, 120, 84), (0, y), (W, y), 2)
    draw_props(surface, region, scroll, trail)


def draw_props(surface: pygame.Surface, region: str, scroll: float, dark) -> None:
    rng = random.Random(42)
    period = W + 240
    for i in range(26):
        base = rng.uniform(0, period)
        near = rng.random() < 0.5
        y = rng.randint(GROUND_Y + 8, TRAIL_Y - 26) if not near else rng.randint(TRAIL_Y + 20, 470)
        speed = 0.7 if not near else 1.0
        x = int((base + scroll * speed) % period) - 120
        kind = rng.random()
        if region == "mountains" and kind < 0.5 or region == "northwest" and kind < 0.7:
            _pine(surface, x, y, 18 if not near else 30)
        elif region == "high_desert":
            _sage(surface, x, y, 8 if not near else 12)
        elif kind < 0.35:
            _rock(surface, x, y, 6 if not near else 10)
        else:
            _grass(surface, x, y, dark)


def _pine(surface, x, y, size):
    pygame.draw.rect(surface, (90, 62, 40), (x - 2, y - 4, 4, 8))
    for i in range(3):
        w = size - i * size // 4
        top = y - 6 - i * size // 3
        pygame.draw.polygon(surface, (46 + i * 8, 86 + i * 6, 52), [(x - w // 2, top), (x + w // 2, top), (x, top - size // 2)])


def _sage(surface, x, y, size):
    for dx in (-size // 2, 0, size // 2):
        pygame.draw.circle(surface, (132, 146, 118), (x + dx, y - size // 3), size // 2 + 1)


def _rock(surface, x, y, size):
    pygame.draw.ellipse(surface, (128, 118, 104), (x - size, y - size // 2, size * 2, size))
    pygame.draw.ellipse(surface, (156, 146, 130), (x - size + 2, y - size // 2, size, size // 2))


def _grass(surface, x, y, color):
    for dx in (-4, 0, 4):
        pygame.draw.line(surface, color, (x + dx, y), (x + dx * 2, y - 8), 2)


# ---------------------------------------------------------------- wagon


def draw_wagon(surface: pygame.Surface, x: int, distance: float, frame: int, oxen: int = 2,
               moving: bool = True) -> None:
    """A covered wagon facing left, with its wheels at ``TRAIL_Y``."""
    y = TRAIL_Y
    bob = (frame // 6) % 2 if moving else 0
    # Tongue and oxen.
    pygame.draw.line(surface, (96, 64, 36), (x - 70, y - 26), (x - 150, y - 30), 4)
    if oxen > 0:
        draw_ox(surface, x - 205, y, frame if moving else 0, (122, 80, 46))
        if oxen > 1:
            draw_ox(surface, x - 190, y - 4, frame + 7 if moving else 0, (150, 104, 62))
    # Bed.
    bed = pygame.Rect(x - 80, y - 50 - bob, 165, 28)
    pygame.draw.rect(surface, (118, 78, 44), bed, border_radius=3)
    for i in range(1, 4):
        pygame.draw.line(surface, (92, 60, 34), (bed.x, bed.y + i * 7), (bed.right, bed.y + i * 7), 1)
    # Canvas cover with three hoops.
    top = bed.y - 64
    cover = [(bed.x - 10, bed.y + 2)]
    for i in range(21):
        f = i / 20
        cover.append((bed.x - 6 + f * (bed.width + 12), top + 20 - math.sin(f * math.pi) * 22))
    cover.append((bed.right + 10, bed.y + 2))
    pygame.draw.polygon(surface, (240, 234, 214), cover)
    pygame.draw.polygon(surface, (176, 164, 140), cover, 2)
    for f in (0.25, 0.5, 0.75):
        hx = bed.x + f * bed.width
        pygame.draw.line(surface, (196, 184, 160), (hx, top + 2 - math.sin(f * math.pi) * 2), (hx, bed.y), 2)
    # Wheels: small at the front (left), big at the back.
    _wheel(surface, (bed.x + 24, y - 18), 18, distance)
    _wheel(surface, (bed.right - 24, y - 22), 22, distance)


def _wheel(surface, center, radius, distance):
    angle = -distance / radius
    pygame.draw.circle(surface, (70, 48, 30), center, radius, 4)
    for i in range(8):
        a = angle + i * math.pi / 4
        end = (center[0] + math.cos(a) * radius, center[1] + math.sin(a) * radius)
        pygame.draw.line(surface, (96, 66, 40), center, end, 2)
    pygame.draw.circle(surface, (60, 40, 26), center, 4)


def draw_ox(surface: pygame.Surface, x: int, ground_y: int, frame: int, color) -> None:
    """An ox facing left. ``x`` is the middle of its body."""
    body = pygame.Rect(x - 34, ground_y - 56, 68, 32)
    step = math.sin(frame / 4)
    dark = shade(color, -0.3)
    for i, lx in enumerate((body.x + 10, body.x + 18, body.right - 18, body.right - 10)):
        swing = step * 5 * (1 if i % 2 else -1)
        pygame.draw.line(surface, dark, (lx, body.bottom - 6), (lx + swing, ground_y - 2), 5)
    pygame.draw.ellipse(surface, color, body)
    pygame.draw.ellipse(surface, color, (body.x - 18, body.y + 2, 26, 20))           # head
    pygame.draw.line(surface, (236, 226, 200), (body.x - 12, body.y + 4), (body.x - 20, body.y - 6), 3)  # horn
    pygame.draw.line(surface, (236, 226, 200), (body.x, body.y + 3), (body.x + 4, body.y - 7), 3)
    pygame.draw.line(surface, dark, (body.right - 2, body.y + 8), (body.right + 8, body.y + 22), 2)  # tail


# ------------------------------------------------------------ landmarks


def draw_landmark(surface: pygame.Surface, landmark_id: str, kind: str, region: str, terrain: str,
                  weather: str, frame: int) -> None:
    """A still picture of a landmark, with the wagon parked in front."""
    draw_sky(surface, weather, frame)
    draw_land(surface, region, terrain, 0, frame)
    cx = W // 2 + 120
    base = GROUND_Y + 6
    feature = LANDMARK_FEATURES.get(landmark_id) or KIND_FEATURES.get(kind)
    if feature:
        feature(surface, cx, base, frame)
    draw_weather(surface, weather, frame)


def _town(surface, cx, base, frame):
    colors = [(170, 120, 80), (150, 110, 90), (190, 160, 120), (130, 96, 70), (176, 140, 100)]
    x = cx - 260
    for i, c in enumerate(colors):
        w, h = 80 + (i * 17) % 30, 60 + (i * 29) % 50
        r = pygame.Rect(x, base - h, w, h)
        pygame.draw.rect(surface, c, r)
        pygame.draw.polygon(surface, shade(c, -0.35), [(r.x - 6, r.y), (r.right + 6, r.y), (r.centerx, r.y - 24)])
        for wx in range(r.x + 12, r.right - 12, 24):
            pygame.draw.rect(surface, (250, 226, 150), (wx, r.y + 14, 10, 12))
        pygame.draw.rect(surface, shade(c, -0.45), (r.centerx - 7, r.bottom - 22, 14, 22))
        x += w + 18


def _fort(surface, cx, base, frame):
    wall = pygame.Rect(cx - 220, base - 70, 440, 70)
    for px in range(wall.x, wall.right, 14):
        pygame.draw.rect(surface, (132, 92, 56), (px, wall.y, 12, wall.height))
        pygame.draw.polygon(surface, (132, 92, 56), [(px, wall.y), (px + 12, wall.y), (px + 6, wall.y - 10)])
    for bx in (wall.x - 20, wall.right - 30):
        block = pygame.Rect(bx, wall.y - 40, 50, 110)
        pygame.draw.rect(surface, (112, 76, 46), block)
        pygame.draw.rect(surface, (80, 54, 34), (bx + 18, block.y + 20, 14, 10))
        pygame.draw.polygon(surface, (90, 60, 36), [(bx - 6, block.y), (bx + 56, block.y), (bx + 25, block.y - 22)])
    pygame.draw.rect(surface, (70, 46, 28), (cx - 24, base - 50, 48, 50))  # gate
    pole_top = wall.y - 110
    pygame.draw.line(surface, (80, 70, 60), (cx, wall.y), (cx, pole_top), 3)
    wave = math.sin(frame / 6) * 3
    flag = [(cx, pole_top), (cx + 46, pole_top + 4 + wave), (cx + 46, pole_top + 28 + wave), (cx, pole_top + 24)]
    pygame.draw.polygon(surface, (178, 40, 40), flag)
    for i in range(1, 4):
        pygame.draw.line(surface, (240, 236, 230), (cx, pole_top + i * 6), (cx + 46, pole_top + i * 6 + wave), 2)
    pygame.draw.rect(surface, (40, 60, 120), (cx, pole_top, 18, 12))


def _river(surface, cx, base, frame):
    water = pygame.Rect(0, GROUND_Y + 4, W, 34)
    pygame.draw.rect(surface, (72, 112, 150), water)
    for i in range(14):
        x = (i * 83 + frame * 2) % (W + 60) - 30
        y = water.y + 8 + (i * 7) % 18
        pygame.draw.arc(surface, (180, 206, 226), (x, y, 26, 8), 0, math.pi, 2)
    pygame.draw.rect(surface, (150, 140, 96), (0, water.y - 6, W, 6))


def _spire(surface, cx, base, frame):
    color = (196, 160, 120)
    pygame.draw.polygon(surface, color, [(cx - 140, base), (cx - 40, base - 90), (cx + 40, base - 90), (cx + 140, base)])
    pygame.draw.polygon(surface, shade(color, -0.12), [(cx - 22, base - 88), (cx - 14, base - 250), (cx + 6, base - 268),
                                                        (cx + 18, base - 246), (cx + 26, base - 88)])
    pygame.draw.polygon(surface, shade(color, -0.25), [(cx - 140, base), (cx - 40, base - 90), (cx - 60, base)])


def _bluff(surface, cx, base, frame):
    color = (186, 156, 118)
    pts = [(cx - 330, base), (cx - 300, base - 120), (cx - 240, base - 140), (cx - 200, base - 200),
           (cx - 80, base - 214), (cx - 40, base - 170), (cx + 40, base - 176), (cx + 90, base - 230),
           (cx + 200, base - 224), (cx + 240, base - 150), (cx + 320, base)]
    pygame.draw.polygon(surface, color, pts)
    for i in range(4):
        y = base - 40 - i * 40
        pygame.draw.line(surface, shade(color, -0.15), (cx - 300 + i * 20, y), (cx + 280 - i * 20, y), 2)


def _dome(surface, cx, base, frame):
    rect = pygame.Rect(cx - 230, base - 140, 460, 280)
    pygame.draw.ellipse(surface, (150, 146, 138), rect)
    pygame.draw.ellipse(surface, (170, 166, 158), rect.inflate(-120, -90).move(-30, -30))
    for i, name in enumerate(("1847", "J.B.", "1849")):
        pygame.draw.line(surface, (110, 90, 70), (cx - 80 + i * 70, base - 60), (cx - 50 + i * 70, base - 60), 3)


def _pass(surface, cx, base, frame):
    color = (110, 120, 146)
    pygame.draw.polygon(surface, color, [(0, base), (0, base - 190), (220, base - 250), (cx - 60, base - 40),
                                         (cx + 120, base - 50), (W - 120, base - 240), (W, base - 200), (W, base)])
    for peak in ((220, base - 250), (W - 120, base - 240)):
        pygame.draw.polygon(surface, (238, 240, 246), [peak, (peak[0] - 34, peak[1] + 40), (peak[0] + 30, peak[1] + 36)])


def _springs(surface, cx, base, frame):
    pool = pygame.Rect(cx - 160, base + 20, 320, 60)
    pygame.draw.ellipse(surface, (210, 190, 150), pool.inflate(30, 14))
    pygame.draw.ellipse(surface, (110, 160, 176), pool)
    for i in range(10):
        r = 2 + (frame + i * 7) % 8
        x = pool.x + 30 + i * 28
        y = pool.y + 30 - ((frame * 2 + i * 13) % 26)
        pygame.draw.circle(surface, (226, 240, 246), (x, y), r // 2 + 1, 1)


def _forest(surface, cx, base, frame):
    for i in range(30):
        x = (i * 37) % (W + 40) - 20
        size = 40 + (i * 13) % 40
        _pine(surface, x, base + 10 - (i % 3) * 18, size)


def _hollow(surface, cx, base, frame):
    pygame.draw.polygon(surface, (150, 140, 90), [(0, base), (0, base - 120), (260, base - 110), (420, base)])
    for i in range(9):
        x = cx - 120 + i * 40
        pygame.draw.circle(surface, (80, 116, 62), (x, base - 30 - (i % 2) * 10), 26)
        pygame.draw.rect(surface, (90, 62, 40), (x - 3, base - 10 - (i % 2) * 10, 6, 18))


def _valley(surface, cx, base, frame):
    pygame.draw.rect(surface, (96, 150, 80), (0, GROUND_Y, W, 60))
    for i in range(12):
        x = i * 90 + 20
        pygame.draw.rect(surface, (140, 170, 80) if i % 2 else (176, 190, 90), (x, GROUND_Y + 8, 80, 30))
    _town(surface, cx + 140, base - 4, frame)
    pygame.draw.polygon(surface, (112, 150, 190), [(cx - 360, GROUND_Y + 2), (cx - 330, GROUND_Y + 2),
                                                    (cx - 300, base + 100), (cx - 380, base + 100)])


LANDMARK_FEATURES = {
    "chimney_rock": _spire,
    "scotts_bluff": _bluff,
    "independence_rock": _dome,
    "south_pass": _pass,
    "soda_springs": _springs,
    "blue_mountains": _forest,
    "ash_hollow": _hollow,
    "oregon_city": _valley,
}
KIND_FEATURES = {"town": _town, "fort": _fort, "river": _river, "goal": _valley}


# -------------------------------------------------------------- animals

ANIMAL_LOOK = {
    # body width, body height, color, extra
    "bison": (92, 50, (78, 56, 38), "bison"),
    "elk": (72, 38, (150, 106, 66), "antlers"),
    "deer": (58, 30, (160, 122, 82), "small_antlers"),
    "pronghorn": (54, 26, (196, 146, 86), "pronghorn"),
    "bighorn": (58, 32, (142, 122, 96), "curls"),
    "bear": (76, 44, (52, 38, 30), "bear"),
    "jackrabbit": (32, 18, (152, 132, 104), "rabbit"),
    "sage_grouse": (32, 20, (110, 100, 84), "bird"),
    "duck": (30, 18, (96, 112, 82), "bird"),
}


def animal_size(animal_id: str) -> tuple[int, int]:
    w, h, _, _ = ANIMAL_LOOK.get(animal_id, (50, 28, (140, 110, 80), ""))
    return w, h


def draw_animal(surface: pygame.Surface, animal_id: str, x: float, ground_y: float, facing: int,
                frame: int, dead: bool = False) -> pygame.Rect:
    """Draw an animal standing on ``ground_y``, facing right (1) or left (-1). Returns its hit box."""
    w, h, color, extra = ANIMAL_LOOK.get(animal_id, (50, 28, (140, 110, 80), ""))
    x, ground_y = int(x), int(ground_y)
    dark = shade(color, -0.3)
    light = shade(color, 0.25)
    bird = extra == "bird"
    if dead:
        return _draw_carcass(surface, x, ground_y, w, h, color, dark, facing, bird)
    leg = 5 if bird else max(8, h // 2 + 2)
    if extra == "rabbit":
        leg = 7
    body = pygame.Rect(x - w // 2, ground_y - h - leg, w, h)
    step = math.sin(frame / 2.5)
    front = body.right if facing > 0 else body.left
    back = body.left if facing > 0 else body.right
    # Legs, swinging as it runs.
    if bird:
        for lx in (body.centerx - 4, body.centerx + 4):
            pygame.draw.line(surface, (200, 150, 60), (lx, body.bottom - 2), (lx + step * 3, ground_y), 2)
    else:
        thick = 3 if w < 40 else 5
        for i, f in enumerate((0.2, 0.36, 0.64, 0.8)):
            lx = body.x + int(w * f)
            swing = step * (5 if w < 40 else 8) * (1 if i % 2 else -1)
            knee = (lx + swing * 0.4, body.bottom + leg * 0.5)
            pygame.draw.lines(surface, dark, False, [(lx, body.bottom - 6), knee, (lx + swing, ground_y)], thick)
    # Tail.
    if not bird and extra not in ("bear", "rabbit"):
        tail_end = (back - facing * 10, body.y + h // 2 + int(step * 2))
        pygame.draw.line(surface, dark, (back, body.y + h // 4), tail_end, 3)
    elif extra == "rabbit":
        pygame.draw.circle(surface, (240, 236, 226), (back, body.y + h // 3), 5)
    pygame.draw.ellipse(surface, color, body)
    # Head and neck.
    hw, hh = max(12, w // 3), max(10, h // 2)
    if extra == "bison":
        head_c = (front + facing * 4, body.y + h // 2 + 6)     # bison carry their heads low
    elif bird:
        head_c = (front + facing * 2, body.y + 2)
        hw, hh = 12, 11
    elif extra == "rabbit":
        head_c = (front, body.y + 2)
    elif extra == "bear":
        head_c = (front + facing * 6, body.y + h // 3)       # a bear's head hangs about level with its back
    else:
        head_c = (front + facing * w // 8, body.y - h // 5)
    head = pygame.Rect(0, 0, hw, hh)
    head.center = head_c
    if not bird and extra != "rabbit":
        neck_base = (front - facing * w // 5, body.y + h // 3)
        pygame.draw.line(surface, color, neck_base, head.center, max(8, h // 3))
    pygame.draw.ellipse(surface, color, head)
    snout = (head.right if facing > 0 else head.left, head.centery + 2)
    pygame.draw.circle(surface, (20, 16, 12), (head.centerx + facing * hw // 6, head.y + hh // 3), 2)  # eye
    if extra == "bison":
        pygame.draw.ellipse(surface, dark, (body.centerx - w // 3 + facing * w // 8, body.y - 12, w // 2, h * 0.8))
        pygame.draw.ellipse(surface, dark, (head.x - 2, head.centery, hw + 4, hh // 2 + 8))  # beard
        pygame.draw.arc(surface, (230, 220, 200), (head.centerx - 9, head.y - 8, 18, 14), 0.2, math.pi - 0.2, 3)
    elif extra in ("antlers", "small_antlers"):
        big = 24 if extra == "antlers" else 14
        for dx in (-3, 3):
            base = (head.centerx + dx, head.top + 2)
            tip = (base[0] - facing * big // 3, base[1] - big)
            pygame.draw.line(surface, (226, 208, 176), base, tip, 2)
            for f in (0.4, 0.7):
                mid = (base[0] + (tip[0] - base[0]) * f, base[1] + (tip[1] - base[1]) * f)
                pygame.draw.line(surface, (226, 208, 176), mid, (mid[0] + facing * 7, mid[1] - 5), 2)
    elif extra == "pronghorn":
        pygame.draw.ellipse(surface, (246, 240, 226), (body.x + 6, body.centery, w - 12, h // 2 - 2))
        pygame.draw.line(surface, (40, 30, 24), (head.centerx, head.top + 2), (head.centerx, head.top - 9), 3)
    elif extra == "curls":
        pygame.draw.circle(surface, (214, 200, 170), (head.centerx - facing * 2, head.top + 4), 8, 3)
        pygame.draw.ellipse(surface, (236, 230, 216), (back - 8, body.y + 6, 16, h - 10))  # pale rump
    elif extra == "bear":
        pygame.draw.circle(surface, color, (head.centerx - facing * 4, head.top + 1), 5)        # ear
        pygame.draw.ellipse(surface, light, (snout[0] - (12 if facing > 0 else 0), snout[1] - 4, 12, 9))
        pygame.draw.ellipse(surface, color, (body.centerx - w // 3, body.y - 6, w // 2, h // 2))  # shoulders
    elif extra == "rabbit":
        for dx in (-2, 3):
            pygame.draw.ellipse(surface, color, (head.centerx + dx - 2 - facing * 3, head.top - 16, 5, 18))
    elif bird:
        wing = int(step * 5)
        pygame.draw.ellipse(surface, dark, (body.x + 6, body.y + 4 + wing // 2, w - 12, h - 8))
        beak = [(snout[0], head.centery - 2), (snout[0] + facing * 7, head.centery), (snout[0], head.centery + 2)]
        pygame.draw.polygon(surface, (214, 160, 60) if animal_id == "duck" else (80, 70, 60), beak)
        if animal_id == "duck":
            pygame.draw.ellipse(surface, (40, 92, 60), head)
            pygame.draw.circle(surface, (20, 16, 12), (head.centerx + facing * 2, head.y + 4), 2)
    return body.union(head)


def _draw_carcass(surface, x, ground_y, w, h, color, dark, facing, bird) -> pygame.Rect:
    """An animal lying on its side."""
    body = pygame.Rect(x - w // 2, ground_y - int(h * 0.8), w, int(h * 0.8))
    if not bird:
        for f in (0.25, 0.4, 0.6, 0.75):
            lx = body.x + int(w * f)
            pygame.draw.line(surface, dark, (lx, body.centery), (lx + facing * 6, body.top - h // 3), 4 if w > 40 else 2)
    pygame.draw.ellipse(surface, color, body)
    head = pygame.Rect(0, 0, max(10, w // 3), max(8, h // 2))
    head.midbottom = (body.right + head.width // 3 if facing > 0 else body.left - head.width // 3, ground_y)
    pygame.draw.ellipse(surface, color, head)
    return body.union(head)


# -------------------------------------------------------- other scenes


def draw_gravestone(surface: pygame.Surface, center: tuple[int, int], lines: list[str]) -> None:
    from .widgets import text

    cx, cy = center
    pygame.draw.ellipse(surface, (110, 84, 56), (cx - 150, cy + 100, 300, 50))
    stone = pygame.Rect(cx - 110, cy - 110, 220, 230)
    pygame.draw.rect(surface, (150, 146, 140), stone, border_top_left_radius=100, border_top_right_radius=100)
    pygame.draw.rect(surface, (120, 116, 110), stone, 3, border_top_left_radius=100, border_top_right_radius=100)
    y = cy - 60
    for i, line in enumerate(lines):
        text(surface, line, (cx, y), 30 if i == 0 else 22, (52, 48, 44), align="center", bold=i == 0)
        y += 34 if i == 0 else 26


def draw_river_crossing(surface: pygame.Surface, weather: str, depth: float, frame: int) -> None:
    """The near bank, a wide river and the far bank."""
    draw_sky(surface, weather, frame, 240)
    pygame.draw.rect(surface, (150, 156, 100), (0, 210, W, 40))         # far bank
    for i in range(14):
        _pine(surface, 30 + i * 70, 222, 24)
    water_top = 248
    deep = max(0.0, min(1.0, (depth - 1.0) / 4.0))
    water = (int(110 - 50 * deep), int(150 - 50 * deep), int(176 - 30 * deep))
    pygame.draw.rect(surface, water, (0, water_top, W, 190))
    speed = 1 + deep * 3
    for i in range(40):
        x = (i * 71 + frame * speed) % (W + 60) - 30
        y = water_top + 10 + (i * 37) % 170
        pygame.draw.arc(surface, shade(water, 0.5), (x, y, 30, 10), 0, math.pi, 2)
    pygame.draw.rect(surface, (176, 160, 110), (0, 436, W, H - 436))   # near bank
    draw_weather(surface, weather, frame)


def draw_rapids(surface: pygame.Surface, rapid, frame: int, raft_lane: int | None = None,
                raft_y: float = 470) -> list[pygame.Rect]:
    """The river from above, split into three channels. Returns the channel rectangles."""
    surface.fill((120, 150, 90))
    river = pygame.Rect(150, 0, W - 300, H)
    pygame.draw.rect(surface, (70, 116, 150), river)
    lanes = []
    width = river.width // 3
    for i, channel in enumerate(("left", "center", "right")):
        lane = pygame.Rect(river.x + i * width, 0, width, H)
        lanes.append(lane)
        danger = rapid.danger[channel]
        rng = random.Random(rapid.number * 10 + i)
        if danger == "safe":
            for j in range(6):
                y = (j * 90 + frame * 3) % (H + 40) - 20
                pygame.draw.line(surface, (120, 166, 196), (lane.x + 30, y), (lane.x + 60, y), 2)
        elif danger == "rough":
            for j in range(14):
                y = (rng.randrange(H) + frame * 5) % (H + 40) - 20
                x = lane.x + rng.randrange(20, width - 40)
                pygame.draw.arc(surface, (210, 230, 240), (x, y, 26, 10), 0, math.pi, 2)
            for j in range(2):
                y = rng.randrange(60, 300)
                pygame.draw.line(surface, (110, 80, 50), (lane.x + 30, y), (lane.x + width - 50, y + 20), 8)
        else:
            for j in range(6):
                x = lane.x + rng.randrange(20, width - 40)
                y = rng.randrange(40, 360)
                pygame.draw.polygon(surface, (96, 92, 88), [(x, y + 26), (x + 12, y), (x + 26, y + 8), (x + 34, y + 30)])
            for j in range(30):
                x = lane.x + rng.randrange(10, width - 10)
                y = (rng.randrange(H) + frame * 7) % H
                pygame.draw.circle(surface, (236, 244, 248), (x, y), rng.randrange(2, 6))
        if i:
            pygame.draw.line(surface, (60, 100, 130), (lane.x, 0), (lane.x, H), 1)
    if raft_lane is not None:
        lane = lanes[raft_lane]
        raft = pygame.Rect(0, 0, 70, 54)
        raft.center = (lane.centerx, int(raft_y))
        for k in range(5):
            pygame.draw.rect(surface, (150, 104, 60), (raft.x + k * 14, raft.y, 12, raft.height), border_radius=4)
        pygame.draw.rect(surface, (240, 234, 214), raft.inflate(-24, -20), border_radius=10)
    return lanes

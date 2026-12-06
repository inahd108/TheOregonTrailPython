"""ASCII art for the terminal version. Plain ASCII so it lines up in any terminal."""

from __future__ import annotations

# A small block font, just the letters the title needs.
_GLYPHS = {
    "P": ["  ____  ", " |  _ \\ ", " | |_) |", " |  __/ ", " |_|    "],
    "R": ["  ____  ", " |  _ \\ ", " | |_) |", " |  _ < ", " |_| \\_\\"],
    "A": ["     _    ", "    / \\   ", "   / _ \\  ", "  / ___ \\ ", " /_/   \\_\\"],
    "I": ["  ___ ", " |_ _|", "  | | ", "  | | ", " |___|"],
    "E": ["  _____ ", " | ____|", " |  _|  ", " | |___ ", " |_____|"],
    "S": ["  ____  ", " / ___| ", " \\___ \\ ", "  ___) |", " |____/ "],
    "C": ["   ____ ", "  / ___|", " | |    ", " | |___ ", "  \\____|"],
    "H": ["  _   _ ", " | | | |", " | |_| |", " |  _  |", " |_| |_|"],
    "O": ["   ___  ", "  / _ \\ ", " | | | |", " | |_| |", "  \\___/ "],
    "N": ["  _   _ ", " | \\ | |", " |  \\| |", " | |\\  |", " |_| \\_|"],
}


def banner(word: str, indent: int = 0) -> str:
    rows = ["".join(_GLYPHS[ch][i] for ch in word) for i in range(5)]
    return "\n".join(" " * indent + row.rstrip() for row in rows)


TITLE = banner("PRAIRIE", 6) + "\n" + banner("SCHOONER")

SMALL_TITLE = r"""
     _____________________
    /                     \
   |   PRAIRIE SCHOONER    |
   |=======================|
    '--(+)-----------(+)--'
"""

WAGON_FRAMES = [
    [
        r"      .----------.            ",
        r"     /  ~ ~ ~ ~   \__   __    ",
        r"    |              |  ==(oo)_ ",
        r"    '--(+)----(+)--'     |  | ",
    ],
    [
        r"      .----------.            ",
        r"     /  ~ ~ ~ ~   \__   __    ",
        r"    |              |  ==(oo)_ ",
        r"    '--(x)----(x)--'    /  /  ",
    ],
]

SKYLINE = {
    "plains": "                                                            ",
    "hills": "        __          ___               __              ___   ",
    "mountains": "   /\\      /\\/\\         /\\        /\\/\\  /\\       /\\      ",
}

HORIZON = {
    "plains": "____________________________________________________________",
    "hills": "______/  \\_____/~~~\\________/~~\\_______/  \\______/~~~\\_____",
    "mountains": "_/  \\__/    \\_____/\\/  \\____/  \\/    \\/  \\___/  \\___/  \\__",
}

GROUND = {
    "plains": "  ,   .    '   ,    .  ,     '   .   ,    '  .   ,   .  '  ",
    "hills": " .  ,    .   ' .   ,  .    '   .   ,   .  '    .  ,  '   . ",
    "mountains": "  o  .   ,  o   '  .  o   ,   .   o  '  ,   o   .  ,   o  ' ",
}

KIND_ART = {
    "town": [
        r"        _   _____   _          ",
        r"       | |_|     |_| |   __    ",
        r"   ____|  _  ___  _  |__|  |__ ",
        r"  |  []  | | | | | |  []      |",
    ],
    "fort": [
        r"   |>                    |>    ",
        r"  _|_____________________|_    ",
        r"  |  |  |  |  ||  |  |  |  |   ",
        r"  |  |  |  |  ||  |  |  |  |   ",
    ],
    "river": [
        r"  ~~~   ~~~~    ~~~   ~~~~  ~  ",
        r"    ~~~~    ~~~~   ~~~~   ~~~  ",
        r"  ~~   ~~~~~   ~~~~   ~~~   ~~ ",
        r"     ~~~    ~~~   ~~~~   ~~~~  ",
    ],
    "landmark": [
        r"               _               ",
        r"              | |              ",
        r"             /   \             ",
        r"   _________/     \_________   ",
    ],
    "goal": [
        r"    \  |  /       ,,,          ",
        r"   -- (_) --   ,,,,,,,,  ___   ",
        r"    /  |  \  ,,,,,,,,,, |[] |  ",
        r"  ~~~~~~~~~~~~~~~~~~~~~~~~~~~~ ",
    ],
}

GRAVESTONE = [
    r"        _____________        ",
    r"       /             \       ",
    r"      /   HERE LIES   \      ",
    r"     |                 |     ",
    r"     |                 |     ",
    r"     |                 |     ",
    r"     |                 |     ",
    r"  ___|_________________|___  ",
]


def scroll(line: str, offset: int) -> str:
    """Scroll a repeating line left by ``offset`` characters."""
    offset %= len(line)
    return line[offset:] + line[:offset]


def travel_scene(terrain: str, day: int, width: int = 60) -> list[str]:
    """A little scene of the wagon rolling over the land."""
    wagon = WAGON_FRAMES[day % 2]
    sky = scroll(SKYLINE.get(terrain, SKYLINE["plains"]), day)[:width]
    horizon = scroll(HORIZON.get(terrain, HORIZON["plains"]), day * 2)[:width]
    ground = scroll(GROUND.get(terrain, GROUND["plains"]), day * 3)[:width]
    pad = max(0, (width - len(wagon[0])) // 2)
    lines = [sky, horizon]
    lines += [" " * pad + row for row in wagon]
    lines.append(ground)
    return [line[:width].ljust(width) for line in lines]


def gravestone(name: str, line2: str, line3: str) -> list[str]:
    rows = list(GRAVESTONE)
    width = 17
    rows[3] = f"     |{name[:width].center(width)}|     "
    rows[4] = f"     |{line2[:width].center(width)}|     "
    rows[5] = f"     |{line3[:width].center(width)}|     "
    return rows

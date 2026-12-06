"""Words shared by the terminal and graphical versions."""

from __future__ import annotations

import datetime as dt

DEFAULT_NAMES = [
    "Ada", "Ben", "Clara", "Daniel", "Eliza", "Frank", "Grace", "Henry", "Ida", "Jacob",
    "Kate", "Levi", "Mary", "Nathan", "Olive", "Peter", "Ruth", "Samuel", "Tessa", "Will",
]

MONTHS = {
    3: ("March", "Early. Cold nights, muddy roads and thin grass for the oxen."),
    4: ("April", "A good time to leave. The new grass is coming up."),
    5: ("May", "The most popular month. Crowded trails, but plenty of grass."),
    6: ("June", "Getting late. You may meet snow in the mountains."),
    7: ("July", "Very late. A hard race against winter."),
}

PACE_HELP = {
    "steady": "About 8 hours a day. Easy on people and oxen.",
    "strenuous": "10 to 12 hours a day. Faster, but tiring.",
    "grueling": "From first light to dark. Fastest, but it wears everyone down and breaks things.",
}
RATION_HELP = {
    "full": "3 lb of food a person each day. Keeps everyone strong.",
    "light": "2 lb a person each day. Food lasts longer, but people slowly weaken.",
    "scant": "1 lb a person each day. People weaken quickly and fall ill more easily.",
}


def date_text(d: dt.date) -> str:
    return f"{d:%B} {d.day}, {d.year}"

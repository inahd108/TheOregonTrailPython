# Prairie Schooner

A wagon-trail survival game for the terminal, written in Python. Lead a party of five
2,000 miles along the Oregon Trail in 1849, from Independence, Missouri, to Oregon City.

Buy supplies, choose your pace and rations, ford or float across rivers, hunt for food,
and keep your people alive through disease, accidents and the coming winter.

## Play

**Quickest way:** download [`dist/prairie_schooner_game.py`](dist/prairie_schooner_game.py), the
whole game in one file, and run it:

```bash
pip install rich
python prairie_schooner_game.py
```

**On an Android phone with Termux:**

```bash
pkg install python
pip install rich
curl -LO https://raw.githubusercontent.com/inahd108/TheOregonTrailPython/ccr-60fa8300-azbjhq/dist/prairie_schooner_game.py
python prairie_schooner_game.py
```

The game switches to a narrow layout on small screens.

**From a clone of this repository** (Python 3.11 or newer):

```bash
pip install -e .          # installs the one dependency, rich
python -m prairie_schooner
```

Options:

| Option        | What it does                                   |
|---------------|------------------------------------------------|
| `--fast`      | Skip the travel animation                      |
| `--delay 0.2` | Seconds per day of travel animation            |
| `--seed 42`   | Play a repeatable game                         |
| `--no-color`  | Plain text                                     |

Saved games and high scores are kept in `~/.prairie_schooner/`. Set the
`PRAIRIE_SCHOONER_HOME` environment variable to keep them somewhere else.

## How to play

- **Outfit your wagon** in Independence. Oxen, food, clothing, ammunition, medicine and
  spare parts. Prices rise at every fort to the west.
- **On the trail**, the wagon rolls on until something happens. Press Enter at any time to
  stop and open the menu.
- **Pace and rations** trade speed and food against health. Grueling pace and scant rations
  wear people down and make illness more likely.
- **Rivers**: check the depth. Ford shallow water, caulk the wagon and float it across deep
  slow water, or pay for a ferry where there is one.
- **Hunting**: press Enter the moment you see `FIRE!`. Each healthy person can carry about
  50 lb of meat back to the wagon.
- **Route choices** at South Pass, Three Island Crossing and The Dalles trade distance,
  danger and money.
- **Score**: survivors, their health and what's left in the wagon, multiplied by how hard
  your background was (Schoolteacher x3).

## Project layout

```
prairie_schooner/
  data/          JSON content: route and landmarks, items, events, illnesses, animals
  content.py     loads the JSON into typed objects
  state.py       game state dataclasses (saved as JSON)
  rules/         pure game rules: travel, health, events, river, hunting, rafting, store, scoring
  engine.py      runs days and applies the rules; no input or output
  game.py        the terminal screens
  ui/            terminal helpers and ASCII art
  save.py        saved games and high scores
  sim.py         balance simulator
tests/           pytest suite, including bots that play whole games through the screens
```

The rules never print or read input. They take the game state and a random number
generator, which keeps them testable and would let a graphical front end reuse them.

## Development

After changing the game, rebuild the single-file edition (a test checks it is up to date):

```bash
python tools/build_single_file.py
```

```bash
pip install -e ".[dev]"
python -m pytest                                 # run the tests
python -m prairie_schooner.sim --games 500       # bots play 500 games per setup and report
```

Most balancing happens in the JSON files in `prairie_schooner/data/` and the tables at the
top of `rules/travel.py` and `rules/health.py`.

See [PLAN.md](PLAN.md) for the design and the research behind it.

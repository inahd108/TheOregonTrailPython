# Plan: a wagon-trail survival game in Python

Working title: **Prairie Schooner** (a "prairie schooner" was the nickname for the covered wagons).

This is an **original game** in the same genre as the classic MECC *Oregon Trail*. It is set on the
real, historical Oregon Trail (1840s), and it uses the genre's familiar mechanics: buy supplies,
manage pace and rations, cross rivers, hunt, survive disease and accidents. It does **not** reuse
the classic game's name, text, characters, store, profession list, art or screen layouts.
Everything players see (wording, numbers, screens, events) is written fresh for this project.
The history itself (the route, the forts, the landmarks, the hazards) is public, and that is what
we build on.

---

## 1. Research summary

### 1.1 What the classic games did (genre reference)

**1971 text original (HP 2100 teletype, BASIC; published 1978 in *Creative Computing*)**
- Buy supplies up front: food, bullets, clothing, miscellaneous supplies, cash.
- About 12 turns, each one two weeks on the trail. Each turn shows distance, date and supplies.
- Each turn: hunt, sometimes stop at a fort to buy supplies, and choose how much to eat.
- One or two random events plus a weather roll per turn: storms damage supplies, wagon breakdowns,
  animal attacks. Bad weather adds turns.
- Shooting: type a word as fast as possible. Faster typing meant more food.
- Illness came from too little clothing in the cold, low food, or events such as snakebite.
  Miscellaneous supplies (medicine) or money for a doctor kept you alive.
- Text only. No graphics.

**1985 Apple II version (the best-known one)**
- Choose a profession (it sets difficulty and starting money), name a party of five.
- Buy oxen, food, clothing, ammunition and spare parts at a store before leaving.
- The route is 16 segments, each ending at a landmark: river, fort or natural feature.
- At any stop: check supplies, view the map, change pace, change rations, rest, trade, hunt.
- Pace and rations change how fast you travel and use food, and how likely bad events are.
- Many kinds of disease. Weather and storms cause delays. Spare parts fix breakdowns.
- Rivers: ford, caulk the wagon and float, or (sometimes) pay for a ferry. Success depends on
  depth and weather. Failure loses supplies or damages the wagon.
- Two optional cut-offs skip a fort. The last leg is a choice between a toll road and rafting a
  river (a dodge-the-rocks minigame).
- Hunting is a graphical minigame. Each shot costs ammunition. At most 100 lb of meat can be
  carried back per hunt.
- Prices rise the further west you go.
- Score depends on survivors, remaining supplies and profession. When everyone dies, a gravestone
  is shown.
- Screen: a travel view with an animated wagon, plus a status block showing date, weather,
  health, food and miles to the next landmark. Input is mostly numbered menu choices.

What this tells us: the fun is in **resource trade-offs under uncertainty**. Every choice
(faster pace, smaller rations, risky crossing) trades time against safety, and the random events
punish thin margins.

### 1.2 The historical trail (our setting)

- About 2,170 miles from the Missouri River to the Willamette Valley.
- Parties left in spring (April to May) so they could cross the mountains before snow.
- Trips took about 120 to 170 days. Wagons averaged about 15 miles a day.
- Main killers: cholera (worst 1849 to 1855, from contaminated water at crowded campsites),
  drowning at river crossings, and accidents (wagons overturning, falls, firearms).
- Hazards also included storms on the plains, steep descents (Windlass Hill, Big Hill),
  dry stretches, the Blue Mountains, and the choice at The Dalles between rafting the Columbia
  and the Barlow Road toll road around Mount Hood ($5 a wagon, 10 cents a head of livestock).

---

## 2. Game design

### 2.1 Setup

1. **Pick a background.** Each one changes money *and* gives a perk, so it is more than a
   difficulty slider:

   | Background     | Starting cash | Perk                                         | Score multiplier |
   |----------------|---------------|----------------------------------------------|------------------|
   | Merchant       | $1,400        | 10% off all store prices                      | x1.0             |
   | Doctor         | $1,000        | Illness heals faster; fewer deaths from illness | x1.5           |
   | Blacksmith     | $700          | Can repair some breakdowns without spare parts | x2.0            |
   | Schoolteacher  | $450          | None                                          | x3.0             |

2. **Name the leader and four companions.**
3. **Choose a departure month:** March to July. Early means cold and mud. Late means snow in the
   Blue Mountains.
4. **Outfit the wagon** at the outfitter in Independence (see 2.3).

### 2.2 The daily travel loop

The game runs **one day at a time**. Each day:

1. Move: `miles = base_pace x oxen_factor x terrain_factor x weather_factor`.
2. Eat: food used = party size x ration level.
3. Update weather from the month and the region.
4. Update each person's health.
5. Roll for random events.
6. If a landmark is reached, stop and show the landmark screen.

Between days the player can open the **trail menu**:
continue, check supplies, view map, change pace, change rations, rest (choose 1 to 9 days),
hunt, trade (only at forts or when meeting other parties), quit and save.

| Pace       | Miles/day (base) | Health per day |
|------------|------------------|----------------|
| Steady     | 12               | 0              |
| Strenuous  | 16               | -1             |
| Grueling   | 20               | -3             |
| Resting    | 0                | +3             |

| Rations | lb of food per person per day | Health per day |
|---------|-------------------------------|----------------|
| Full    | 3                             | +1             |
| Light   | 2                             | -1             |
| Scant   | 1                             | -3             |
| None    | 0                             | -6             |

- `oxen_factor = min(1.0, yokes / 3)`. You need at least one yoke (two oxen) to move at all.
- `terrain_factor`: plains 1.0, hills 0.85, mountains 0.7.
- `weather_factor`: fair 1.0, rain 0.8, heavy storm 0.5, snow 0.4.

All numbers live in data files so they can be tuned in playtesting.

### 2.3 Supplies and the economy

| Item           | Unit       | Base price | Notes                                    |
|----------------|------------|------------|------------------------------------------|
| Oxen           | yoke (2)   | $40        | Pull the wagon. Can die or go lame.      |
| Food           | 10 lb      | $2         | Flour, bacon, coffee, dried fruit.       |
| Clothing       | set        | $10        | Protects against cold. 2 per person advised. |
| Ammunition     | box of 20  | $2         | Used in hunting and defense.             |
| Medicine kit   | kit        | $15        | Improves the odds of surviving illness.  |
| Spare wheel / axle / tongue | each | $10 | Fixes breakdowns.                       |

- Wagon capacity: 2,000 lb. Weight matters, so overloading slows the oxen.
- Forts sell the same goods, at `base x (1 + 0.25 x fort_number)`.
- Trading: an offer like "3 boxes of ammunition for 1 spare axle". Accept or refuse.

### 2.4 Health

- Each person has health from 0 to 100 and an optional illness.
- Daily change = rations + pace + weather (cold with too little clothing, heat) + illness.
- Illnesses: cholera, dysentery, typhoid, measles, mountain fever, plus injuries (broken arm,
  snakebite, wagon accident). Each has a daily damage value and a chance per day of recovery.
  Rest, full rations, a medicine kit and the Doctor perk all improve recovery.
- Cholera risk goes up in the crowded Platte River valley and down after Fort Laramie,
  as it did historically.
- At 0 health the person dies. The game shows a short burial screen with the name, date and
  place. The player can write an epitaph.
- The party status line shows a summary: Good, Fair, Poor, Very poor.

### 2.5 Random events

Events live in `data/events.json`. Each has a base chance, modifiers (pace, rations, region,
month, weather), and an effect. First set:

- Illness or injury to a random party member.
- Ox dies or goes lame (more likely at grueling pace).
- Wagon breakdown: wheel, axle or tongue. Fix with a spare, or Blacksmith repair, or lose days.
- Thunderstorm or hail: lose days, sometimes lose food.
- Lost trail or wrong fork: lose 1 to 3 days.
- Bad water: lose days, raises illness risk.
- Fire in the wagon: lose some supplies.
- Thief in the night: lose some food or ammunition.
- Wild fruit or berries: gain food.
- Abandoned wagon found: gain random supplies.
- Another party offers help, a trade, or news of the trail ahead.
- Snow in the mountains (late in the season).

Rule of thumb: at most one bad event a day, and a short cool-down after a bad one, so streaks
feel unlucky but not unfair.

### 2.6 River crossings

Each river has a depth and width that change with the month and recent weather.

Options:
1. **Ford**: free. Safe below 2.5 ft, risky from 2.5 to 3.5 ft, very risky above.
2. **Caulk and float**: free, safer in deep calm water, risky in a swift current.
3. **Take the ferry**: costs money and may mean waiting 1 to 3 days for a turn. Only where a
   ferry existed.
4. **Wait a day**: the river may drop (or rise).

Failure outcomes, from mild to severe: wet supplies (lose some food), lost items, an ox drowned,
a person drowned. The odds come from depth, current, wagon weight and the option chosen.

### 2.7 Hunting

- Takes one day and uses ammunition.
- Animals depend on the region: bison and pronghorn on the plains; deer, elk and bear in the
  mountains; rabbits and birds everywhere. Animals get scarcer at places you hunt often.
- **Version 1 (terminal):** a reaction shot. The game shows the animal, waits a random moment,
  then prints "FIRE!". The faster you press Enter, the better the chance to hit. Pressing too
  early spooks the animal. Each shot uses a cartridge.
- **Version 2 (graphical, built):** animals run across the screen and you tap them to shoot.
  A tap that lands on the animal has a good chance to hit; dangerous animals may charge.
- You can only carry back **50 lb per healthy adult** in the party. The rest is left behind.
  That makes losing people hurt in a second way.

### 2.8 Route, landmarks and choices

Route in order. Miles are **approximate game values** based on the historical route. Tune them
in playtesting and check them against the NPS trail map.

| #  | Landmark                    | Type      | Approx. miles from Independence |
|----|-----------------------------|-----------|---------------------------------|
| 0  | Independence, Missouri      | Town      | 0                               |
| 1  | Kansas River crossing       | River     | 100                             |
| 2  | Big Blue River crossing     | River     | 180                             |
| 3  | Fort Kearny                 | Fort      | 310                             |
| 4  | South Platte crossing       | River     | 440                             |
| 5  | Ash Hollow (Windlass Hill)  | Landmark  | 490                             |
| 6  | Chimney Rock                | Landmark  | 570                             |
| 7  | Scotts Bluff                | Landmark  | 600                             |
| 8  | Fort Laramie                | Fort      | 650                             |
| 9  | Independence Rock           | Landmark  | 830                             |
| 10 | South Pass                  | Landmark  | 930                             |
| 11 | Green River crossing        | River     | 1,000                           |
| 12 | Fort Bridger                | Fort      | 1,070                           |
| 13 | Soda Springs                | Landmark  | 1,220                           |
| 14 | Fort Hall                   | Fort      | 1,280                           |
| 15 | Three Island Crossing       | River     | 1,480                           |
| 16 | Fort Boise                  | Fort      | 1,590                           |
| 17 | Blue Mountains              | Landmark  | 1,720                           |
| 18 | Umatilla River              | River     | 1,790                           |
| 19 | The Dalles                  | Town      | 1,900                           |
| 20 | Oregon City (Willamette Valley) | Goal  | ~2,000                          |

Choices along the way:
- **After South Pass:** the Sublette-Greenwood Cutoff (about 70 miles shorter, skips Fort
  Bridger, a dry stretch with no water) or the main trail.
- **At Three Island Crossing:** cross the Snake (dangerous, better trail) or stay on the south
  side (safer, drier and slower).
- **At The Dalles:** raft the Columbia (fast, dangerous) or take the Barlow Road (slow, steep,
  costs a toll).

Each landmark has a short description written for this game, and optionally a line from a
fellow traveler.

### 2.9 The final leg

- **Barlow Road:** pay the toll, then several hard days of travel with extra breakdown and
  injury risk.
- **Columbia rafting:** a short sequence of rapids. At each one, choose left, center or right,
  based on a hint in the description ("white water foams on the left bank"). A wrong choice
  costs supplies or worse.

### 2.10 Ending and scoring

- **Win:** reach Oregon City with at least one person alive.
- **Lose:** everyone dies, or you are stranded (no oxen and no way to get more).
- Score = points for each survivor by health + points for remaining oxen, wagon, cash and
  supplies, all multiplied by the background multiplier.
- A local high-score table (JSON file) seeded with fictional names.
- A short epilogue: arrival date, days on the trail, who made it.

---

## 3. Look and feel

**Version 1: a terminal game** using the [`rich`](https://github.com/Textualize/rich) library
for colors, panels and tables. A warm, sepia "old map" palette (tan, brown, dark red) instead of
plain white text. Numbered menus, so it works on any keyboard.

Travel screen sketch:

```
┌─────────────────────── On the trail ───────────────────────┐
│                                                            │
│          ~ ~      __________                               │
│      ~ ~        /          \___          ^^  ^^^           │
│  ___________ ___|  o   o   |___|___________________ __     │
│                                                            │
├────────────────────────────────────────────────────────────┤
│ Date: June 3, 1846          Weather: Hot                   │
│ Health: Fair                Food: 640 lb                   │
│ Next stop: Chimney Rock     34 miles                       │
│ Traveled: 536 miles                                        │
└────────────────────────────────────────────────────────────┘
  Press Enter to keep going, or M for the menu.
```

Map screen: a simple ASCII strip of the route with the wagon's position and landmark markers.

**Version 2 (built): `pygame`** front end, run with `--gui`. Everything is drawn in code (no
image files) on a 960x540 canvas scaled to the window: the wagon rolling across land that
changes by region and weather, landmark scenes, river crossings, a rapids screen, a hunting
field, gravestones and a map with real geography. It works with taps, mouse or keyboard. The
game flow is a generator that yields one scene at a time, mirroring the terminal screens, and
the main loop is async so it could later be built for a web browser with pygbag. Only possible
because the game rules are kept separate from the screen code (see section 4).

---

## 4. Technical architecture

- Python 3.11 or newer.
- Dependencies: `rich` for the terminal UI. `pytest` for tests. `pygame-ce` only for the
  graphical version.
- **Rules are pure Python with no printing or input.** They take the game state and a
  `random.Random` object and return what happened. This makes them easy to test (fixed seed =
  repeatable game) and lets the terminal and pygame front ends share them.
- **Content lives in data files** (route, events, prices, illnesses, backgrounds), so balancing
  does not need code changes.

```
prairie_schooner/
  __main__.py          # python -m prairie_schooner
  game.py              # main loop and screen state machine
  state.py             # dataclasses: GameState, Person, Wagon, Inventory, Weather
  rules/
    travel.py          # daily movement, pace, terrain, weather
    health.py          # rations, illness, recovery, death
    events.py          # random event selection and effects
    river.py           # crossing options and outcomes
    hunting.py         # animals, hit chance, carry limit
    store.py           # prices, buying, trading
    route.py           # landmarks and branch choices
    scoring.py         # final score
  data/
    route.json
    events.json
    illnesses.json
    backgrounds.json
    prices.json
    landmarks.json     # descriptions and traveler quotes
  ui/
    console.py         # rich rendering and input helpers
    screens.py         # one function per screen
  save.py              # save/load game and high scores as JSON
tests/
  test_travel.py
  test_health.py
  test_events.py
  test_river.py
  test_store.py
  test_full_game.py    # bot plays whole games with fixed seeds
pyproject.toml
README.md
```

**Screen state machine:** `TITLE → SETUP → STORE → TRAVEL ⇄ (MENU, LANDMARK, FORT, RIVER,
HUNT, EVENT) → FINAL_LEG → ENDING → HIGH_SCORES`.

---

## 5. Build milestones

Each milestone ends with something playable and tested.

1. **Skeleton.** `pyproject.toml`, package layout, `pytest` running, `python -m prairie_schooner`
   prints a title screen.
2. **Walk to Oregon.** Game state, route data, daily travel with pace. Can reach the end with
   no hazards.
3. **Outfitting and food.** Store screen, inventory, wagon weight, rations, starvation.
4. **Health and death.** Health model, illnesses, rest, burial screen, game over.
5. **Random events.** Event engine driven by `events.json`, with the first dozen events.
6. **Rivers.** Crossing screen, depth by month and weather, four options, outcomes.
7. **Forts and trading.** Fort stores with rising prices, trade offers.
8. **Hunting.** Terminal reaction-shot hunt, animals by region, carry limit.
9. **Branches and final leg.** Cut-offs, Snake River choice, Barlow Road versus Columbia rafting.
10. **Scoring and saving.** Score, high-score table, save and load, epilogue.
11. **Polish.** Rich styling, ASCII art, map screen, help screen, balance pass.
12. **Graphical version (done).** pygame front end over the same engine, with a bot test that
    plays whole games through its screens.
13. **Stretch.** Sound, more events, difficulty settings, a browser build with pygbag,
    historical notes mode ("did you know?" facts at landmarks).

---

## 6. Testing and balancing

- Unit tests for each rule module, with fixed random seeds.
- A **simulation bot** that plays thousands of games with simple strategies (always steady pace,
  always grueling, cheapest outfit, and so on) and reports win rate, average days and causes of
  death. Use it to tune numbers. Targets to start with:
  - A careful player wins about 70 to 80% of the time.
  - A reckless player wins under 30% of the time.
  - Trips last about 130 to 170 in-game days.
- Manual playtests for pacing and how the text reads.

---

## 7. Decisions made (change them if you want)

- **Terminal first, graphics later.** Fastest to build and test. Rules are separate, so a
  graphical version can come later.
- **Original name and content.** "Prairie Schooner" is a placeholder; any original name works.
- **One day per tick** (not two-week turns like the 1971 game). It gives finer control and
  more tension.
- **Historical setting, 1849.** Changed from 1846 during the build: Fort Kearny opened in 1848
  and the army bought Fort Laramie in 1849, so both belong in the game. The Whitman Mission
  closed in 1847, so the Umatilla River replaces it as the stop before The Dalles. The
  departure month is the player's choice.
- **Layout as built:** landmark text lives in `data/route.json` (not a separate
  `landmarks.json`), the JSON loader is `content.py`, and the terminal screens are in
  `game.py`. Rafting rules are in `rules/rafting.py`.

---

## Sources

- [The Oregon Trail (1985 video game), Wikipedia](https://en.wikipedia.org/wiki/The_Oregon_Trail_(1985_video_game))
- [The Oregon Trail (1971 video game), Wikipedia](https://en.wikipedia.org/wiki/The_Oregon_Trail_(1971_video_game))
- [Route of the Oregon Trail, Wikipedia](https://en.wikipedia.org/wiki/Route_of_the_Oregon_Trail)
- [Oregon Trail, Wikipedia](https://en.wikipedia.org/wiki/Oregon_Trail)
- [National Park Service Oregon Trail map (PDF)](https://www.nps.gov/oreg/planyourvisit/upload/National-Park-Service-Oregon-Trail-Map-508.pdf)
- [Landmarks Along the Oregon Trail, Legends of America](https://www.legendsofamerica.com/landmarks-oregon-trail/)
- [Designing the hunting game for The Oregon Trail, R. Philip Bouchard](https://medium.com/the-philipendium/designing-the-hunting-game-for-the-oregon-trail-257924bdc6ae)
- [1971: The Oregon Trail, IF50](https://if50.substack.com/p/1971-the-oregon-trail)

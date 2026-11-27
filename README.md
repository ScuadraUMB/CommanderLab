# Commander Lab

Monte Carlo simulations of Commander decks: how fast they win, how often, and which
cards pull their weight, against a pod of three abstract opponents. Includes a practice
trainer that grades your play like a chess analysis board.

Deck 1 is Nekusar, the Mindrazer. Yawgmoth, Thran Physician and Beorn the Fierce are next.

## Layout

```
decks/nekusar/          the Nekusar simulator and its decklists
  sim.py                rules, mana, opponents, interaction, AI (Python)
  runner.py             batch runner (2 processes) and summary statistics
  deck_original.txt     the list as first analysed (also copied to deck.txt)
  deck_4swaps.txt       Tyranny->Day's Undoing, Kess->Ob Nixilis, Psychosis Crawler->Swamp, Twincast->Burning Inquiry
experiments/nekusar/    one script per question asked (see below)
results/nekusar/        raw JSON results of those runs
dashboard/nekusar/      the data files behind the "Nekusar deck simulation" dashboard
trainer/                the Nekusar Trainer page and its sources
```

## Running the Nekusar experiments

From `decks/nekusar/`, with Python 3.10+ (no extra packages):

```
PYTHONPATH=. python3 sim.py goldfish                      # 200-game smoke test
PYTHONPATH=. python3 ../../experiments/nekusar/exp1.py     # modes, commander timing, wheel threshold
PYTHONPATH=. python3 ../../experiments/nekusar/exp2.py     # every card swapped for a blank
```

| Script | Question |
|---|---|
| exp1.py | Win rate and kill turn in goldfish, flat, archenemy and 2x interaction; when to cast Nekusar; wheel threshold; holding up counters |
| exp2.py | Value of each nonland card (removed and replaced with a blank, same shuffles) |
| exp3.py | Flat-mode recheck of odd cards; sideboard cards in Phyrexian Tyranny's slot |
| exp4.py | Eight weakest cards stripped, then each cut card and each candidate tested in the empty slot |
| exp5.py | Full rebuilt lists against the current list |
| exp6.py | Molten Psyche, budget rebuilds |
| exp7.py | Waste Not under different assumptions |
| exp8.py | Additions after the 4 cuts; Khorvath's Fury vs Incendiary Command |
| exp9.py | Mind Stone vs a land; Molten Psyche vs Burning Inquiry |
| mull.py | Opening-hand value by lands, rocks, engines and wheels |
| build_data.py | Rebuilds the dashboard data files from the results |

Typical runs take 1 to 7 minutes on two cores.

## How the model works

- **You:** every card in the 99 has hand-written rules. A greedy AI plays land, rocks, commander, equipment and engines, then the best wheel, and looks one action ahead for lethal (including Twincast, Galvanic Iteration and overloaded Cyclonic Rift).
- **Opponents:** three abstract players at 40 life with a hand size, lands and a "board power" number. They draw, play 2 to 3 cards a turn and discard to seven.
- **Interaction modes:** goldfish (none); flat (each opponent aims removal, counters, wipes and attacks at a random player); archenemy (the chance they aim at you is your archenemy score, the total EDHREC salt of what you've cast, against the table's baseline). From turn 6 there is a rising chance another player wins.
- **Card value:** each card is replaced by a blank card and the deck is replayed on the same shuffles (common random numbers), so differences come from the card, not luck. Differences under about one standard error are noise.
- **Salt:** real EDHREC salt scores for every card (read 25 Nov 2026), in `REAL_SALT` in sim.py.

Known blind spots: your creatures never attack, opponent threats are only a power number, and removal and wipes have little to aim at, so their value is understated.

## The trainer

`trainer/index.html` is the published Nekusar Trainer (open it in any browser). Sources:
`data.js` (cards exported from sim.py), `engine.js` (JavaScript port of sim.py),
`human.js` (your mana, the stack, your legal options), `cardtext.js`, `ui.js`, `shell.html`.
Rebuild with `python3 build.py`. Tests: `node test_ai.js` (AI matches Python), `node test_human.js`
(3,000 random games with tapping and stack responses), `node test_rules.js` (16 rules checks).

## Roadmap: a shared engine for more decks

Nekusar's simulator is written for one deck. Yawgmoth and Beorn need things it doesn't model:
creatures with power and toughness, combat against opposing blockers, tokens, sacrifice,
death and enter-the-battlefield triggers, +1/+1 and -1/-1 counters, reanimation and multi-card combos.

The plan:
1. `engine/`: one rules core (zones, mana, turns, triggers, combat against abstract boards, the pod and interaction model) with cards described as data made from effect pieces.
2. `decks/<name>/plan.py`: each deck's AI priorities and win conditions.
3. An unmodeled-card report, so anything the engine can't represent is listed rather than silently blanked.
4. The same experiments, dashboard and trainer for every deck, with Nekusar kept as the regression test so its numbers don't move.

Targets from the deck owner: Yawgmoth and Beorn should land at Nekusar's power level, with Beorn a bit lower in salt.

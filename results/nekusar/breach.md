# Underworld Breach in Nekusar (2 Dec 2026)

Current list (deck_4swaps.txt), Breach replacing each candidate cut. Archenemy 4,000 games, goldfish 3,000,
same seeds for every deck; ± is one SE of the paired difference. Goldfish turn counts unfinished games as 17.
Script: experiments/nekusar/breach.py.

```
deck                                  arch win       Δ pts  GF turn      Δ turns  GF≤T6    ≤T7 Breach cast/game (A,G)
current                                  70.7%  +0.0±0.0     7.61  +0.00±0.00  17.3%  52.3%     0.0%   0.0%
Breach for Bedevil                       70.8%  +0.1±0.2     7.61  -0.01±0.00  17.2%  52.7%     1.9%   1.6%
Breach for Feed the Swarm                70.7%  +0.1±0.2     7.61  -0.00±0.00  17.3%  52.6%     2.1%   1.2%
Breach for Megrim                        70.2%  -0.5±0.4     7.60  -0.01±0.01  17.4%  53.4%     2.5%   1.3%
Breach for Nightscape Familiar           70.6%  -0.1±0.4     7.64  +0.03±0.01  16.7%  51.5%     2.5%   1.1%
Breach for Propaganda                    71.7%  +1.0±0.3     7.61  -0.00±0.00  17.3%  52.5%     1.9%   1.2%
Breach for Sigil of Sleep                70.4%  -0.2±0.2     7.60  -0.01±0.00  17.4%  52.6%     2.2%   1.5%
Breach for Talisman of Dominance         70.0%  -0.6±0.4     7.66  +0.05±0.01  16.6%  51.2%     2.1%   1.5%
Breach for Thought Vessel                69.9%  -0.8±0.4     7.65  +0.04±0.01  17.1%  51.3%     2.0%   1.1%
```

Model: while Breach is out, wheels and Dark Ritual can be cast from the graveyard for their cost plus exiling
three other cards; escaped spells return to the graveyard; Breach is sacrificed at end step. The AI casts
Breach only when it immediately escapes a wheel worth casting. Not modelled: escaping counterspells, removal,
Cyclonic Rift or Galvanic Iteration.

Result: Breach is about a blank here. It is cast in about 2% of games. The deck usually wins by turn 7-8 with
wheels from hand, and Breach needs a wheel in the graveyard, 4+ cards there and 2 extra mana at once.
The +1.0 for the Propaganda slot is cutting Propaganda (it scored slightly negative in the old card-value run),
not Breach adding value.

## Sigil of Sleep vs Incendiary Command (2 Dec 2026, same seeds)
| Change | Archenemy win (Δ pts) | Goldfish turn (Δ) |
|---|---|---|
| Blank for Sigil of Sleep | −0.5 ± 0.2 | 0.00 |
| Incendiary Command for Sigil of Sleep | −0.0 ± 0.2 | −0.03 |
| Incendiary Command for Khorvath's Fury | −0.1 ± 0.2 | +0.01 |
A tie: Incendiary is a slightly faster goldfish card, Sigil a slightly better card with interaction.

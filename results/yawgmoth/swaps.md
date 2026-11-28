# Yawgmoth swap test (28 Nov 2026)

Cards bought: Mikaeus the Unhallowed (proxy), Diabolic Tutor, Sightless Ghoul, Endrek Sahr, Jadar, Myr Moonvessel,
Treacherous Pit-Dweller. 4,000 games per deck and mode, same seeds for every deck (paired differences, ± is one SE).
Archenemy = win %; goldfish turn counts unfinished games as 17. Script: experiments/yawgmoth/swaps.py.

Stage 1: each card alone in Kokusho's slot. Stage 2: packages, cumulative.

```
deck                                              arch win        Δ pts  GF turn       Δ turns  GF ≤T7    ≤T8
baseline                                             36.8%   +0.0±0.0    10.62  +0.00±0.00    8.9%  19.0%
+Diabolic Tutor                                      36.6%   -0.1±0.5    10.58  -0.03±0.02    9.7%  19.7%
+Endrek Sahr, Master Breeder                         37.7%   +0.9±0.4    10.43  -0.19±0.01    9.9%  21.1%
+Jadar, Ghoulcaller of Nephalia                      38.0%   +1.1±0.5    10.37  -0.24±0.02    9.8%  21.1%
+Mikaeus, the Unhallowed                             41.7%   +4.9±0.5     9.98  -0.64±0.03   17.0%  30.4%
+Myr Moonvessel                                      37.8%   +0.9±0.5    10.50  -0.12±0.01   10.0%  20.5%
+Sightless Ghoul                                     38.6%   +1.8±0.4    10.31  -0.31±0.02   12.7%  23.9%
+Treacherous Pit-Dweller                             38.1%   +1.3±0.4    10.48  -0.14±0.02   10.4%  21.3%
P5b +Pit for Chupacabra                              45.1%   +8.3±0.9     9.20  -1.42±0.04   23.9%  42.9%
P5b +Pit for Gix                                     45.6%   +8.8±0.9     9.20  -1.42±0.04   24.6%  42.5%
P5b Pit instead of Moonvessel                        44.6%   +7.8±0.9     9.28  -1.34±0.04   23.4%  41.9%
P5b swap list                                        44.9%   +8.1±0.9     9.25  -1.36±0.04   23.2%  41.6%
```

Testing list (decks/yawgmoth/deck_swaps.txt, = "P5b"):

| In | Out |
|---|---|
| Mikaeus, the Unhallowed | Kokusho, the Evening Star |
| Sightless Ghoul | Tragic Slip |
| Jadar, Ghoulcaller of Nephalia | Massacre Wurm |
| Endrek Sahr, Master Breeder | Arcane Signet |
| Myr Moonvessel | Bitter Triumph |
| Diabolic Tutor | Liliana's Standard Bearer |

Wins by turn 6: goldfish 3.4% -> 9%, archenemy 1.1% -> 2.5% (Bracket 3: no two-card infinites before turn 6).
Pit-Dweller (corrected 28 Nov: its control-change trigger can be answered by sacrificing it to Yawgmoth or Viscera Seer,
and with Yawgmoth plus spare fodder it can be reset and looped; it only goes to an opponent when it returns with no outlet):
+1.3 ± 0.4 alone. On top of the swap list, as a seventh swap: +0.2 to +0.7 points depending on the cut (Gix best), within noise.
Optional; not in deck_swaps.txt.

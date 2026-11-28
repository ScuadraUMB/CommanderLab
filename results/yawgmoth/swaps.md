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
+Treacherous Pit-Dweller                             37.5%   +0.7±0.5    10.52  -0.09±0.01    9.5%  20.0%
P1 Mikaeus                                           41.7%   +4.9±0.5     9.98  -0.64±0.03   17.0%  30.4%
P1+tutor                                             41.9%   +5.1±0.6     9.79  -0.82±0.03   19.0%  34.5%
P2 +Sightless                                        43.6%   +6.8±0.6     9.72  -0.90±0.03   19.7%  34.2%
P3 +Jadar +Endrek                                    44.9%   +8.1±0.8     9.41  -1.21±0.03   21.7%  39.0%
P4 +Moonvessel                                       46.1%   +9.3±0.8     9.31  -1.31±0.03   22.5%  40.3%
P5 +Tutor                                            45.6%   +8.8±0.9     9.22  -1.39±0.04   23.6%  41.9%
P5b tutor for Standard Bearer                        44.9%   +8.1±0.9     9.25  -1.36±0.04   23.2%  41.6%
P6 +Pit-Dweller                                      46.4%   +9.6±0.9     9.22  -1.40±0.04   23.2%  41.9%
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
Pit-Dweller left out: +0.7 ± 0.5 alone, nothing on top of the package, and its undying hands opponents a 5/4.

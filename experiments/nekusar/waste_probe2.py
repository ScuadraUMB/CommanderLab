import math, statistics, multiprocessing as mp
from collections import defaultdict
import sim
from sim import *
from runner import simulate, MAIN
DISCARD_KINDS = ('greatest', 'minus1', 'discard7', 'incendiary', 'wnd', 'khorvath')

# --- 1. same-round win rate after a discard wheel, with vs without Waste Not
_orig = Game.do_wheel
def hooked(self, kind):
    if not self.eval and kind in DISCARD_KINDS and self.my_active:
        self.__dict__.setdefault('_events', []).append(('with' if self.has('Waste Not') else 'without', self.round, sum(1 for l in self.opp_life if l > 0)))
    return _orig(self, kind)

def events(mode, n=4000):
    Game.do_wheel = hooked
    P = dict(BASE); P['mode'] = mode
    agg = defaultdict(lambda: [0, 0])
    for seed in range(n):
        g = Game(MAIN, P, seed); r = g.play()
        seen = set()
        for key, rnd, alive in g.__dict__.get('_events', []):
            if (key, rnd) in seen: continue
            seen.add((key, rnd))
            agg[key][0] += 1
            agg[key][1] += int(r['win'] and r['turn'] == rnd)
    Game.do_wheel = _orig
    for k in ('with', 'without'):
        a, b = agg[k]
        print(f"{mode:9s} turns with a discard wheel, {k:7s} Waste Not: {a:5d}  -> won that round {b/a*100:4.1f}%")

events('goldfish'); events('archenemy')

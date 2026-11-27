from collections import defaultdict
import sim
from sim import *
cmd, main, side = load_deck('deck.txt')
DISCARD_KINDS = ('greatest', 'minus1', 'discard7', 'incendiary', 'wnd', 'khorvath')
ST = defaultdict(float)
_orig = Game.do_wheel
def hooked(self, kind):
    if self.eval or kind not in DISCARD_KINDS or not self.my_active:
        return _orig(self, kind)
    key = 'with' if self.has('Waste Not') else 'without'
    oh = [self.opp_hand[i] for i in self.living()]
    pool0 = len(self.pool); lib0 = len(self.lib)
    r = _orig(self, kind)
    ST[key + '_wheels'] += 1
    ST[key + '_opp_hand'] += sum(oh) / max(1, len(oh))
    ST[key + '_mana'] += len(self.pool) - pool0
    ST[key + '_drawn'] += lib0 - len(self.lib)
    return r
Game.do_wheel = hooked

def probe(mode, n=4000):
    ST.clear()
    P = dict(BASE); P['mode'] = mode
    for seed in range(n):
        Game(main, P, seed).play()
    for k in ('with', 'without'):
        w = ST[k + '_wheels']
        print(f"{mode:10s} {k:7s} Waste Not: {int(w):5d} discard-wheels | avg opp hand {ST[k+'_opp_hand']/w:4.1f} | "
              f"extra mana {ST[k+'_mana']/w:+4.1f} | your cards drawn {ST[k+'_drawn']/w:4.1f}")
probe('goldfish'); probe('archenemy')

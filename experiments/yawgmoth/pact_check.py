"""Why do Grave Pact and Dictate of Erebos score negative? Same 4,000 seeds, one factor at a time."""
import os, sys, json, math, multiprocessing as mp
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from decks.yawgmoth.run import *
from engine.core import CARDS
from decks.yawgmoth import plan as PL

PACTS = ('Grave Pact', 'Dictate of Erebos')
DEFAULTS = {n: {k: CARDS[n][k] for k in ('salt', 'threat', 'key', 'val')} for n in PACTS}

def job(args):
    deck, P, seeds, tweak = args
    for n in PACTS:   # reset first: worker processes are reused between runs
        CARDS[n].update(DEFAULTS[n])
    if tweak.get('salt') is not None:
        for n in PACTS: CARDS[n]['salt'] = tweak['salt']
    if tweak.get('threat') is not None:
        for n in PACTS: CARDS[n]['threat'] = tweak['threat']
    if tweak.get('nokey'):
        for n in PACTS: CARDS[n]['key'] = False
    if tweak.get('val') is not None:
        for n in PACTS: CARDS[n]['val'] = tweak['val']
    P = dict(P); P.update(tweak.get('P', {}))
    out = []
    for s in seeds:
        g = Game(deck, CMD, P, s, plan); r = g.play()
        out.append((int(r['win']), r['turn'] or 17, r['reason'], r['casts'].get('Grave Pact', 0) + r['casts'].get('Dictate of Erebos', 0),
                    r['removed'].get('Grave Pact', 0) + r['removed'].get('Dictate of Erebos', 0) + 0,
                    sum(r['removed'].values())))
    return out

def run(deck, mode, tweak, pool, n=4000):
    P = dict(BASE); P['mode'] = mode
    seeds = list(range(n)); chunks = [seeds[i::2] for i in range(2)]
    res = pool.map(job, [(deck, P, c, tweak) for c in chunks])
    flat = [None] * n
    for k, part in enumerate(res):
        for j, r in enumerate(part):
            flat[chunks[k][j]] = r
    return flat

def cmp(a, b):
    x = [p[0] - q[0] for p, q in zip(a, b)]
    m = sum(x) / len(x); s = math.sqrt(sum((y - m) ** 2 for y in x) / (len(x) - 1) / len(x))
    return f'{100 * m:+.2f} ± {100 * s:.2f} pts'

if __name__ == '__main__':
    pool = mp.Pool(2)
    without = ['BLANK' if c in PACTS else c for c in MAIN]
    for label, tw in [('as modelled now', {}),
                      ('cast after the engine (lower priority)', dict(val=2.5)),
                      ('other players win faster when their boards are bigger', dict(P=dict(hazard_board=5.0))),
                      ('both', dict(val=2.5, P=dict(hazard_board=5.0)))]:
        v = run(MAIN, 'archenemy', tw, pool); vcut = run(without, 'archenemy', tw, pool)
        print(f'{label}: base win {sum(r[0] for r in v)/4000:.3f}; cutting both: {cmp(vcut, v)}', flush=True)

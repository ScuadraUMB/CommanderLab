import math, statistics, multiprocessing as mp
from collections import Counter
from runner import *
import sim
from sim import Game
CUTS4 = ['Phyrexian Tyranny', 'Kess, Dissident Mage', 'Psychosis Crawler', 'Twincast']
ADDS = ["Day's Undoing", 'Ob Nixilis, the Hate-Twisted', 'Swamp', 'Burning Inquiry']
def build(adds):
    d = list(MAIN)
    for c, a in zip(CUTS4, adds):
        d[d.index(c)] = a
    return d
def pd(x, y, t):
    dd = [int(a['win'] and a['turn'] <= t) - int(c['win'] and c['turn'] <= t) for a, c in zip(x, y)]
    return sum(dd) / len(dd) * 100, statistics.pstdev(dd) / math.sqrt(len(dd)) * 100
if __name__ == '__main__':
    pool = mp.Pool(2)
    base = build(ADDS)
    ms37 = build(["Day's Undoing", 'Ob Nixilis, the Hate-Twisted', 'Mind Stone', 'Burning Inquiry'])
    ms_for_land = list(base); ms_for_land[ms_for_land.index('Mountain')] = 'Mind Stone'
    psy = build(["Day's Undoing", 'Ob Nixilis, the Hate-Twisted', 'Swamp', 'Molten Psyche'])
    tests = [('Mind Stone instead of the added Swamp (36 lands + Mind Stone)', ms37, {}),
             ('Mind Stone replacing a Mountain (36 lands + Mind Stone, keeps added Swamp)', ms_for_land, {}),
             ('Molten Psyche instead of Burning Inquiry', psy, {}),
             ('Molten Psyche instead of Burning Inquiry, opponents hold ~1 more card', psy, {'opp_hold': 1})]
    for nm, d, extra in tests:
        line = []
        for m in ['goldfish', 'archenemy']:
            P = dict(BASE); P['mode'] = m; P.update(extra)
            a = simulate(d, P, 6000, pool=pool); b = simulate(base, P, 6000, pool=pool)
            t7 = pd(a, b, 7); w = pd(a, b, 99)
            line.append(f"{m}: T7 {t7[0]:+.2f}±{t7[1]:.2f}  win {w[0]:+.2f}±{w[1]:.2f}")
        print(nm, '\n    ', ' | '.join(line), flush=True)

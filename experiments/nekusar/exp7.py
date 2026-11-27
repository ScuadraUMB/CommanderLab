import math, statistics, multiprocessing as mp
from runner import *
def pd(x, y, t):
    dd = [int(a['win'] and a['turn'] <= t) - int(c['win'] and c['turn'] <= t) for a, c in zip(x, y)]
    return sum(dd) / len(dd) * 100, statistics.pstdev(dd) / math.sqrt(len(dd)) * 100
if __name__ == '__main__':
    pool = mp.Pool(2)
    blank = list(MAIN); blank[blank.index('Waste Not')] = 'BLANK'
    cfgs = [('As simulated before', {}),
            ('Waste Not cast on curve (top priority)', {'waste_prio': 9}),
            ('On curve + opponents hold ~1 more card each', {'waste_prio': 9, 'opp_hold': 1})]
    for nm, extra in cfgs:
        line = [nm]
        for m in ['goldfish', 'archenemy']:
            P = dict(BASE); P['mode'] = m; P.update(extra)
            a = simulate(MAIN, P, 6000, pool=pool); b = simulate(blank, P, 6000, pool=pool)
            t7 = pd(a, b, 7); w = pd(a, b, 99)
            line.append(f"{m}: T7 {t7[0]:+.2f}±{t7[1]:.2f}  win {w[0]:+.2f}±{w[1]:.2f}")
        print(' | '.join(line), flush=True)

import json, math, statistics, multiprocessing as mp
from runner import *
from exp4 import CUTS, res_metrics, run_deck
if __name__ == '__main__':
    pool = mp.Pool(2)
    stripped = list(MAIN)
    for c in CUTS:
        stripped[stripped.index(c)] = 'BLANK'
    slot = stripped.index('BLANK')
    base = run_deck(stripped, pool)
    d = list(stripped); d[slot] = 'Molten Psyche'
    r = run_deck(d, pool)
    def pdiff(x, y, t):
        dd = [int(a[0] and a[1] <= t) - int(c[0] and c[1] <= t) for a, c in zip(x, y)]
        return round(sum(dd) / len(dd) * 100, 2), round(statistics.pstdev(dd) / math.sqrt(len(dd)) * 100, 2)
    print('Molten Psyche vs blank: gfT6', pdiff(r['g']['raw'], base['g']['raw'], 6), 'gfT7', pdiff(r['g']['raw'], base['g']['raw'], 7),
          'aeT7', pdiff(r['a']['raw'], base['a']['raw'], 7), 'aeWin', pdiff(r['a']['raw'], base['a']['raw'], 99), flush=True)
    # full budget builds
    BUD_A = ["Day's Undoing", 'Ob Nixilis, the Hate-Twisted', 'Molten Psyche', 'Vision Skeins', 'Burning Inquiry',
             'Kami of the Crescent Moon', 'Swamp', 'Deflecting Swat']
    BUD_B = BUD_A[:-1] + ['Incendiary Command']
    builds = {'Current list': list(MAIN)}
    for nm, adds in [('Budget A (with Deflecting Swat)', BUD_A), ('Budget B (Incendiary Command instead of Swat)', BUD_B)]:
        dd = list(MAIN)
        for c, a in zip(CUTS, adds):
            dd[dd.index(c)] = a
        builds[nm] = dd
    out = {}
    for nm, dk in builds.items():
        row = {}
        for m in ['goldfish', 'archenemy']:
            P = dict(BASE); P['mode'] = m
            res = simulate(dk, P, 6000, pool=pool)
            mm = res_metrics(res); del mm['raw']
            row[m] = {k: round(v, 3) for k, v in mm.items()}
        out[nm] = row
        print(nm, row, flush=True)
    json.dump(out, open('exp6.json', 'w'))

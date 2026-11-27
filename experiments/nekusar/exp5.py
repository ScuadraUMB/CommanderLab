import json, multiprocessing as mp
from runner import *
from exp4 import CUTS, res_metrics
ADD_A = ['Wheel of Fortune', 'Timetwister', "Day's Undoing", 'Ob Nixilis, the Hate-Twisted', 'Vision Skeins',
         'Burning Inquiry', 'Deflecting Swat', 'Kami of the Crescent Moon']
ADD_B = ADD_A[:-1] + ['Swamp']
ADD_C = ['Wheel of Fortune', 'Timetwister', "Day's Undoing", 'Ob Nixilis, the Hate-Twisted', 'Deflecting Swat', 'Swamp']  # 6 swaps, keeps Propaganda + Lightning Greaves
if __name__ == '__main__':
    pool = mp.Pool(2)
    builds = {'Current list': list(MAIN)}
    for nm, adds, cuts in [('Rebuild A (8 swaps)', ADD_A, CUTS), ('Rebuild B (8 swaps, Swamp instead of Kami)', ADD_B, CUTS),
                           ('Lighter touch (6 swaps, keeps Propaganda and Greaves)', ADD_C, [c for c in CUTS if c not in ('Propaganda', 'Lightning Greaves')])]:
        d = list(MAIN)
        for c, a in zip(cuts, adds):
            d[d.index(c)] = a
        builds[nm] = d
    out = {}
    for nm, d in builds.items():
        r = {}
        for m in ['goldfish', 'flat', 'archenemy']:
            P = dict(BASE); P['mode'] = m
            res = simulate(d, P, 6000, pool=pool)
            mm = res_metrics(res); del mm['raw']
            wins = [x['turn'] for x in res if x['win']]
            mm['avg_turn'] = sum(wins) / len(wins)
            mm['w8'] = sum(1 for x in res if x['win'] and x['turn'] <= 8) / len(res)
            mm['died'] = sum(1 for x in res if x['reason'] == 'died') / len(res)
            r[m] = mm
        out[nm] = r
        print(nm, {m: (round(v['w6'], 3), round(v['w7'], 3), round(v['w8'], 3), round(v['win'], 3), round(v['avg_turn'], 2)) for m, v in r.items()}, flush=True)
    json.dump(out, open('exp5.json', 'w'))

import json, time, math, statistics, multiprocessing as mp
from runner import *

CUTS = ['Phyrexian Tyranny', 'Sigil of Sleep', 'Kess, Dissident Mage', 'Waste Not', 'Propaganda',
        'Psychosis Crawler', 'Megrim', 'Lightning Greaves']
CANDS = ['Wheel of Fortune', 'Timetwister', "Day's Undoing", 'Burning Inquiry', 'Vision Skeins',
         'Kami of the Crescent Moon', 'Bloodletter of Aclazotz', 'Deflecting Swat', 'Mind Stone',
         'Ob Nixilis, the Hate-Twisted', 'Incendiary Command', 'Orcish Bowmasters', 'Swamp']

def res_metrics(res):
    n = len(res)
    return dict(win=sum(r['win'] for r in res) / n,
                w6=sum(1 for r in res if r['win'] and r['turn'] <= 6) / n,
                w7=sum(1 for r in res if r['win'] and r['turn'] <= 7) / n,
                raw=[(r['win'], r['turn']) for r in res])

def run_deck(deck, pool, ng=3000, na=4000):
    Pg = dict(BASE); Pg['mode'] = 'goldfish'
    Pa = dict(BASE); Pa['mode'] = 'archenemy'
    return dict(g=res_metrics(simulate(deck, Pg, ng, pool=pool)), a=res_metrics(simulate(deck, Pa, na, pool=pool)))

if __name__ == '__main__':
    pool = mp.Pool(2)
    t0 = time.time()
    stripped = list(MAIN)
    for c in CUTS:
        stripped[stripped.index(c)] = 'BLANK'
    slot = stripped.index('BLANK')
    out = {'CURRENT': run_deck(MAIN, pool), 'STRIPPED': run_deck(stripped, pool)}
    for c in CUTS + CANDS:
        d = list(stripped); d[slot] = c
        out[c] = run_deck(d, pool)
        print(c, round(time.time() - t0), flush=True)
    json.dump(out, open('exp4.json', 'w'))

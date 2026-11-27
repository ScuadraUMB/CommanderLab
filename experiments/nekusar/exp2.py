import json, time, multiprocessing as mp
from runner import *

def metrics(res):
    n = len(res)
    t = [r['turn'] if r['win'] else 17 for r in res]
    return dict(win=sum(r['win'] for r in res) / n,
                w6=sum(1 for r in res if r['win'] and r['turn'] <= 6) / n,
                w7=sum(1 for r in res if r['win'] and r['turn'] <= 7) / n,
                w8=sum(1 for r in res if r['win'] and r['turn'] <= 8) / n,
                w10=sum(1 for r in res if r['win'] and r['turn'] <= 10) / n,
                turn=sum(t) / n, raw=[(r['win'], r['turn']) for r in res])

if __name__ == '__main__':
    pool = mp.Pool(2)
    t0 = time.time()
    NG, NA = 3000, 4000
    variants = {'BASE': list(MAIN)}
    uniq = sorted({c for c in MAIN if c in CARDS})
    for c in uniq:
        d = list(MAIN); d[d.index(c)] = 'BLANK'; variants['-' + c] = d
    d = list(MAIN); d[d.index('Swamp')] = 'BLANK'; variants['-1 land (Swamp)'] = d
    out = {}
    for name, deck in variants.items():
        Pg = dict(BASE); Pg['mode'] = 'goldfish'
        Pa = dict(BASE); Pa['mode'] = 'archenemy'
        out[name] = dict(g=metrics(simulate(deck, Pg, NG, pool=pool)),
                         a=metrics(simulate(deck, Pa, NA, pool=pool)))
    json.dump(out, open('exp2.json', 'w'))
    print('done', time.time() - t0)

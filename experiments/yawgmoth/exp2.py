"""Value of each nonland card: replace it with a blank and replay the same shuffles."""
import os, sys, json, time, multiprocessing as mp
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from decks.yawgmoth.run import *
from engine.core import LANDS
DECK = 'yawgmoth'


def metrics(res):
    n = len(res)
    t = [r['turn'] if r['win'] else 17 for r in res]
    return dict(win=sum(r['win'] for r in res) / n,
                w7=sum(1 for r in res if r['win'] and r['turn'] <= 7) / n,
                w8=sum(1 for r in res if r['win'] and r['turn'] <= 8) / n,
                w10=sum(1 for r in res if r['win'] and r['turn'] <= 10) / n,
                turn=sum(t) / n, died=sum(1 for r in res if r['reason'] == 'died') / n,
                raw=[(int(r['win']), r['turn']) for r in res])


if __name__ == '__main__':
    pool = mp.Pool(2); t0 = time.time()
    NG, NA = int(os.environ.get('NG', 3000)), int(os.environ.get('NA', 4000))
    variants = {'BASE': list(MAIN)}
    for c in sorted({c for c in MAIN if c not in LANDS}):
        d = list(MAIN); d[d.index(c)] = 'BLANK'; variants['-' + c] = d
    d = list(MAIN); d[d.index('Swamp')] = 'BLANK'; variants['-1 land (Swamp)'] = d
    part = os.path.join(ROOT, 'results', DECK, 'exp2_partial.json')
    out = json.load(open(part)) if os.path.exists(part) else {}
    for k, (name, deck) in enumerate(variants.items()):
        if name in out:
            continue
        Pg = dict(BASE); Pg['mode'] = 'goldfish'
        Pa = dict(BASE); Pa['mode'] = 'archenemy'
        out[name] = dict(g=metrics(simulate(deck, Pg, NG, pool=pool)), a=metrics(simulate(deck, Pa, NA, pool=pool)))
        print(k, name, round(out[name]['g']['turn'], 3), round(out[name]['a']['win'], 4), round(time.time() - t0), flush=True)
        json.dump(out, open(part, 'w'))           # checkpoint after every variant
    json.dump(out, open(os.path.join(ROOT, 'results', DECK, 'exp2.json'), 'w'))
    os.remove(part)
    print('done', round(time.time() - t0))

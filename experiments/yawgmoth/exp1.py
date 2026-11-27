"""Yawgmoth baseline: win rate and kill turn in goldfish, flat, archenemy and 2x interaction."""
import os, sys, json, time, multiprocessing as mp
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from decks.yawgmoth.run import *

if __name__ == '__main__':
    pool = mp.Pool(2); t0 = time.time(); out = {}
    for name, upd in [('goldfish', dict(mode='goldfish')), ('flat', dict(mode='flat')),
                      ('archenemy', dict(mode='archenemy')),
                      ('heavy', dict(mode='archenemy', p_removal=0.6, p_wipe=0.08, p_counter=0.12))]:
        P = dict(BASE); P.update(upd)
        out[name] = summarize(simulate(MAIN, P, 4000, pool=pool))
        print(name, round(out[name]['win'], 3), round(out[name]['mean_turn'] or 0, 2), out[name]['reasons'], flush=True)
    json.dump(out, open(os.path.join(ROOT, 'results', 'yawgmoth', 'exp1.json'), 'w'), indent=1, default=str)
    print('done', round(time.time() - t0))

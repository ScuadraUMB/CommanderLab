"""Test the cards bought on 28 Nov as swaps. Same seeds for every deck (common random numbers).
Stage 1: each candidate replaces Kokusho (a ~zero-value slot), to rank the candidates.
Stage 2 (variants passed on the command line): packages of swaps.
Checkpoints to results/yawgmoth/swaps_partial.json; rerun to continue."""
import os, sys, json, math, time, multiprocessing as mp
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from decks.yawgmoth.run import Game, BASE, CMD, MAIN, plan

N = 4000
OUT = os.path.join(ROOT, 'results/yawgmoth/swaps_partial.json')
CANDS = ['Mikaeus, the Unhallowed', 'Diabolic Tutor', 'Sightless Ghoul', 'Endrek Sahr, Master Breeder',
         'Jadar, Ghoulcaller of Nephalia', 'Myr Moonvessel', 'Treacherous Pit-Dweller']
CUTS = ['Kokusho, the Evening Star', 'Tragic Slip', 'Massacre Wurm', 'Arcane Signet', 'Bitter Triumph',
        'Ravenous Chupacabra', "Liliana's Standard Bearer"]

def swap(deck, pairs):
    d = list(deck)
    for new, old in pairs:
        d[d.index(old)] = new
    return d

def job(args):
    deck, mode, seeds = args
    P = dict(BASE); P['mode'] = mode
    out = []
    for s in seeds:
        r = Game(deck, CMD, P, s, plan).play()
        out.append((int(r['win']), r['turn'] if r['win'] else 17))
    return out

def run(deck, mode, pool):
    seeds = list(range(N)); chunks = [seeds[i::2] for i in range(2)]
    res = pool.map(job, [(deck, mode, c) for c in chunks])
    flat = [None] * N
    for k, part in enumerate(res):
        for j, r in enumerate(part):
            flat[chunks[k][j]] = r
    return flat

def variants():
    v = {'baseline': []}
    for c in CANDS:
        v['+' + c] = [(c, CUTS[0])]
    return v

if __name__ == '__main__':
    extra = json.loads(sys.argv[1]) if len(sys.argv) > 1 else {}
    done = json.load(open(OUT)) if os.path.exists(OUT) else {}
    todo = dict(variants()); todo.update(extra)
    pool = mp.Pool(2); t0 = time.time(); budget = float(os.environ.get('BUDGET', 520))
    for name, pairs in todo.items():
        for mode in ('archenemy', 'goldfish'):
            key = f'{name}|{mode}'
            if key in done:
                continue
            if time.time() - t0 > budget:
                print('budget used; rerun to continue'); sys.exit(0)
            done[key] = run(swap(MAIN, pairs), mode, pool)
            json.dump(done, open(OUT, 'w'))
            print(key, f'{time.time() - t0:.0f}s', flush=True)
    print('ALL DONE')

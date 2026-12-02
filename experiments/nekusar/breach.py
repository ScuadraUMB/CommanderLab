"""Underworld Breach in the current Nekusar list (deck_4swaps.txt): Breach replaces each candidate cut.
Same seeds for every deck (common random numbers). Checkpoints to results/nekusar/breach_partial.json."""
import os, sys, json, time, multiprocessing as mp
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'decks/nekusar'))
from runner import *

OUT = os.path.join(ROOT, 'results/nekusar/breach_partial.json')
N = {'archenemy': 4000, 'goldfish': 3000}
CMD4, MAIN4, _ = load_deck(os.path.join(ROOT, 'decks/nekusar/deck_4swaps.txt'))
CUTS = ['Sigil of Sleep', 'Propaganda', 'Megrim', 'Thought Vessel', 'Nightscape Familiar', 'Talisman of Dominance',
        'Feed the Swarm', 'Bedevil']

def job(args):
    deck, mode, seeds = args
    P = dict(BASE); P['mode'] = mode
    out = []
    for s in seeds:
        r = Game(deck, P, s).play()
        out.append((int(r['win']), r['turn'] if r['win'] else 17, r['casts'].get('Underworld Breach', 0)))
    return out

if __name__ == '__main__':
    variants = {'current': list(MAIN4)}
    for c in CUTS:
        d = list(MAIN4); d[d.index(c)] = 'Underworld Breach'; variants['Breach for ' + c] = d
    done = json.load(open(OUT)) if os.path.exists(OUT) else {}
    pool = mp.Pool(2); t0 = time.time(); budget = float(os.environ.get('BUDGET', 520))
    for name, deck in variants.items():
        for mode in ('archenemy', 'goldfish'):
            key = f'{name}|{mode}'
            if key in done: continue
            if time.time() - t0 > budget:
                print('budget used; rerun to continue'); sys.exit(0)
            seeds = list(range(N[mode])); chunks = [seeds[i::2] for i in range(2)]
            res = pool.map(job, [(deck, mode, c) for c in chunks])
            flat = [None] * N[mode]
            for k, part in enumerate(res):
                for j, r in enumerate(part): flat[chunks[k][j]] = r
            done[key] = flat; json.dump(done, open(OUT, 'w'))
            print(key, f'{time.time() - t0:.0f}s', flush=True)
    print('ALL DONE')

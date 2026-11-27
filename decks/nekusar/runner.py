import sys, json, statistics, multiprocessing as mp
from collections import Counter, defaultdict
from sim import *

CMD, MAIN, SIDE = load_deck(__import__('os').path.join(__import__('os').path.dirname(__file__), 'deck_original.txt'))

def _job(args):
    deck, P, seeds = args
    out = []
    for s in seeds:
        r = Game(deck, P, s).play()
        out.append(r)
    return out

def simulate(deck, P, n, start=0, pool=None):
    seeds = list(range(start, start + n))
    chunks = [seeds[i::2] for i in range(2)]
    res = pool.map(_job, [(deck, P, c) for c in chunks])
    return [r for part in res for r in part]

def summarize(res, slim=False):
    n = len(res)
    wins = [r for r in res if r['win']]
    turns = [r['turn'] for r in wins]
    s = dict(n=n, win=len(wins) / n,
             mean_turn=(sum(turns) / len(turns)) if turns else None,
             median_turn=statistics.median(turns) if turns else None,
             by={t: sum(1 for x in turns if x <= t) / n for t in range(4, 17)},
             reasons=dict(Counter(r['reason'] for r in res)))
    if slim:
        return s
    nf = [r['nek_first'] for r in res if r['nek_first']]
    s['nek_first_mean'] = sum(nf) / len(nf) if nf else None
    s['nek_first_dist'] = dict(sorted(Counter(nf).items()))
    s['nek_never'] = sum(1 for r in res if not r['nek_first']) / n
    s['nek_casts'] = sum(r['nek_casts'] for r in res) / n
    dmg = defaultdict(float)
    for r in res:
        for k, v in r['dmg'].items():
            dmg[k] += v
    tot = sum(dmg.values())
    s['dmg_share'] = {k: v / tot for k, v in sorted(dmg.items(), key=lambda x: -x[1])}
    s['dmg_per_game'] = {k: v / n for k, v in sorted(dmg.items(), key=lambda x: -x[1])}
    rem = Counter()
    for r in res:
        rem.update(r['removed'])
    s['removed_per_game'] = {k: v / n for k, v in rem.most_common()}
    sv = Counter()
    for r in res:
        sv.update(r['saves'])
    s['saves_per_game'] = {k: v / n for k, v in sv.most_common()}
    s['A_end'] = sum(r['A'] for r in res) / n
    # win turn by Nekusar first-cast turn
    byn = defaultdict(list)
    for r in res:
        byn[r['nek_first'] or 0].append(r)
    s['by_nek_turn'] = {k: dict(n=len(v), win=sum(x['win'] for x in v) / len(v),
                                mean_turn=(sum(x['turn'] for x in v if x['win']) / max(1, sum(x['win'] for x in v))))
                        for k, v in sorted(byn.items())}
    # per-card: cast rate when seen, and win rate when seen early vs not
    cards = sorted({c for c in MAIN if c in CARDS})
    pc = {}
    for c in cards:
        seen = [r for r in res if c in r['seen']]
        early = [r for r in res if c in r['seen'] and r['seen'][c] <= 5]
        notearly = [r for r in res if not (c in r['seen'] and r['seen'][c] <= 5)]
        cast = [r for r in seen if r['casts'].get(c, 0) > 0]
        def wr(L, t=10):
            return sum(1 for x in L if x['win'] and x['turn'] <= t) / len(L) if L else None
        pc[c] = dict(seen=len(seen) / n, cast_when_seen=len(cast) / len(seen) if seen else None,
                     win10_early=wr(early), win10_not=wr(notearly), n_early=len(early))
    s['per_card'] = pc
    return s

if __name__ == '__main__':
    pass

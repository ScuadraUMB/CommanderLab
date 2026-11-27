"""Batch runner for the Yawgmoth deck (2 processes)."""
import os, sys, statistics, multiprocessing as mp
from collections import Counter, defaultdict
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
from engine.core import Game, BASE, CARDS, load_deck, unmodeled
import decks.yawgmoth.cards  # noqa: registers cards
from decks.yawgmoth import plan

CMD, MAIN, SECTIONS = load_deck(os.path.join(HERE, 'deck.txt'))


def _job(args):
    deck, P, seeds = args
    return [Game(deck, CMD, P, s, plan).play() for s in seeds]


def simulate(deck, P, n, start=0, pool=None):
    seeds = list(range(start, start + n))
    chunks = [seeds[i::2] for i in range(2)]
    res = pool.map(_job, [(deck, P, c) for c in chunks])
    return [r for part in res for r in part]


def summarize(res):
    n = len(res)
    wins = [r for r in res if r['win']]
    turns = [r['turn'] for r in wins]
    s = dict(n=n, win=len(wins) / n,
             mean_turn=sum(turns) / len(turns) if turns else None,
             median_turn=statistics.median(turns) if turns else None,
             by={t: sum(1 for x in turns if x <= t) / n for t in range(4, 17)},
             reasons=dict(Counter(r['reason'] for r in res)))
    cf = [r['cmd_first'] for r in res if r['cmd_first']]
    s['cmd_first_mean'] = sum(cf) / len(cf) if cf else None
    s['cmd_casts'] = sum(r['cmd_casts'] for r in res) / n
    dmg = defaultdict(float)
    for r in res:
        for k, v in r['dmg'].items():
            dmg[k] += v
    tot = sum(dmg.values()) or 1
    s['dmg_share'] = {k: v / tot for k, v in sorted(dmg.items(), key=lambda x: -x[1])}
    rem = Counter()
    for r in res:
        rem.update(r['removed'])
    s['removed_per_game'] = {k: v / n for k, v in rem.most_common()}
    sv = Counter()
    for r in res:
        sv.update(r['saves'])
    s['saves_per_game'] = {k: v / n for k, v in sv.most_common()}
    cs = Counter()
    for r in res:
        cs.update(r['casts'])
    s['casts_per_game'] = {k: v / n for k, v in cs.most_common()}
    s['A_end'] = sum(r['A'] for r in res) / n
    return s


if __name__ == '__main__':
    import time
    print('unmodeled:', unmodeled(MAIN + [CMD]))
    mode = sys.argv[1] if len(sys.argv) > 1 else 'goldfish'
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 200
    P = dict(BASE); P['mode'] = mode
    t = time.time()
    res = [Game(MAIN, CMD, P, s, plan).play() for s in range(n)]
    s = summarize(res)
    print(mode, 'win', round(s['win'], 3), 'mean turn', s['mean_turn'], 'by7', s['by'][7], s['reasons'],
          'time', round(time.time() - t, 1))
    print('dmg', {k: round(v, 3) for k, v in list(s['dmg_share'].items())[:10]})

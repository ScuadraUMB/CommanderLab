"""Build the dashboard data files for a deck on the shared engine.
Usage: python3 experiments/dash_data.py yawgmoth|beorn
Writes dashboard/<deck>/{modes,curve,cards,damage,cmdturn,salt}.json from a fresh 4,000-game run
per mode (same seeds as exp1) and the card-value results in results/<deck>/exp2.json."""
import os, sys, json, math, importlib, multiprocessing as mp
from collections import Counter, defaultdict
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
DECK = sys.argv[1]
R = importlib.import_module(f'decks.{DECK}.run')
cardsmod = importlib.import_module(f'decks.{DECK}.cards')
from engine.core import BASE, CARDS, LANDS

MODES = [('goldfish', 'Goldfish (no interaction)', dict(mode='goldfish')),
         ('flat', 'Flat interaction', dict(mode='flat')),
         ('archenemy', 'Archenemy-scaled', dict(mode='archenemy')),
         ('heavy', 'Archenemy, 2x interaction', dict(mode='archenemy', p_removal=0.6, p_wipe=0.08, p_counter=0.12))]
N = 4000
VERDICT_ROLES = {'removal', 'wipe', 'protect', 'dead'}


def paired(v, b, f):
    x = [f(p) - f(q) for p, q in zip(v, b)]
    m = sum(x) / len(x)
    s = math.sqrt(sum((y - m) ** 2 for y in x) / (len(x) - 1) / len(x))
    return m, s


if __name__ == '__main__':
    out = os.path.join(ROOT, 'dashboard', DECK); os.makedirs(out, exist_ok=True)
    pool = mp.Pool(2)
    modes, curve, runs = [], [], {}
    for key, label, upd in MODES:
        P = dict(BASE); P.update(upd)
        res = R.simulate(R.MAIN, P, N, pool=pool)
        runs[key] = res
        wins = [r for r in res if r['win']]
        by = lambda t: sum(1 for r in wins if r['turn'] <= t) / N
        cf = [r['cmd_first'] for r in res if r['cmd_first']]
        modes.append(dict(mode=key, label=label, win=len(wins) / N, win_t6=by(6), win_t7=by(7), win_t8=by(8),
                          win_t10=by(10), mean_win_turn=sum(r['turn'] for r in wins) / max(1, len(wins)),
                          opp_won=sum(r['reason'] == 'opponent_won' for r in res) / N,
                          died=sum(r['reason'] == 'died' for r in res) / N,
                          decked=sum(r['reason'] == 'decked' for r in res) / N,
                          cmd_casts=sum(r['cmd_casts'] for r in res) / N,
                          cmd_first_turn=sum(cf) / len(cf) if cf else None))
        for t in range(1, 17):
            curve.append(dict(mode=label, turn=t, win_by_turn=by(t)))
        print(key, round(len(wins) / N, 4), flush=True)
    # damage by source, goldfish and archenemy
    dmg = {k: defaultdict(float) for k in ('goldfish', 'archenemy')}
    for k in dmg:
        for r in runs[k]:
            for s, v in r['dmg'].items():
                dmg[k][s] += v / N
    srcs = sorted(set(dmg['goldfish']) | set(dmg['archenemy']), key=lambda s: -(dmg['goldfish'][s] + dmg['archenemy'][s]))
    damage = [dict(source=s, goldfish=round(dmg['goldfish'][s], 3), archenemy=round(dmg['archenemy'][s], 3))
              for s in srcs if dmg['goldfish'][s] + dmg['archenemy'][s] >= 0.05]
    # win rate by the turn the commander first resolved (archenemy)
    byt = defaultdict(list)
    for r in runs['archenemy']:
        byt[r['cmd_first'] or 0].append(r['win'])
    cmdturn = [dict(cmd_turn=t, win=sum(v) / len(v), games=len(v)) for t, v in sorted(byt.items()) if t and len(v) >= 30]
    removed = Counter()
    for r in runs['archenemy']:
        removed.update(r['removed'])
    # card value
    e2 = json.load(open(os.path.join(ROOT, 'results', DECK, 'exp2.json')))
    B = e2['BASE']
    cards = []
    for k, v in e2.items():
        if k == 'BASE':
            continue
        name = k[1:]
        a, ase = paired(v['a']['raw'], B['a']['raw'], lambda r: r[0])
        g, gse = paired(v['g']['raw'], B['g']['raw'], lambda r: r[1] if r[0] else 17)
        g7, g7se = paired(v['g']['raw'], B['g']['raw'], lambda r: int(r[0] and r[1] <= 7))
        a7, a7se = paired(v['a']['raw'], B['a']['raw'], lambda r: int(r[0] and r[1] <= 7))
        d = CARDS.get(name, {})
        win_pts, se = -100 * a, 100 * ase
        role = d.get('role', 'land')
        if win_pts >= 2 * se and win_pts > 0:
            verdict = 'Pulling weight'
        elif se > 0 and win_pts <= -2 * se:
            verdict = 'Draws hate, adds little' if (d.get('salt') or 0) >= 1.5 else 'Cut'
        elif role in VERDICT_ROLES:
            verdict = 'Interaction (model undervalues)'
        else:
            verdict = 'Filler (no clear effect)'
        cards.append(dict(card=name, verdict=verdict, d_win_pts=round(win_pts, 3), se_pts=round(se, 3),
                          gf_t7_pts=round(-100 * g7, 3), gf_t7_se=round(100 * g7se, 3),
                          ae_t7_pts=round(-100 * a7, 3), d_goldfish_turns=round(g, 4),
                          goldfish_dmg_per_game=round(dmg['goldfish'].get(name, 0), 3),
                          removed_per_game_ae=round(removed.get(name, 0) / N, 4),
                          salt=d.get('salt') if name in CARDS else None))
    cards.sort(key=lambda r: -r['d_win_pts'])
    real = getattr(cardsmod, 'REAL', {})
    est_high = getattr(cardsmod, 'EST_HIGH', set())
    salt = []
    for name in sorted(set(R.MAIN + [R.CMD])):
        if name in LANDS and not (name in CARDS and CARDS[name]['role'] != 'land'):
            if name not in CARDS:
                continue
        d = CARDS.get(name)
        if not d or d['role'] == 'token':
            continue
        basis = 'EDHREC (read 25 Nov 2026)' if name in real else 'Placeholder (no real score yet)'
        salt.append(dict(card=name, zone='Commander' if name == R.CMD else 'Main', salt=d['salt'], basis=basis))
    salt.sort(key=lambda r: (r['basis'].startswith('Placeholder'), -r['salt'], r['card']))
    for nm, obj in (('modes', modes), ('curve', curve), ('cards', cards), ('damage', damage),
                    ('cmdturn', cmdturn), ('salt', salt)):
        json.dump(obj, open(os.path.join(out, nm + '.json'), 'w'), indent=1)
    print('wrote', out, len(cards), 'cards')

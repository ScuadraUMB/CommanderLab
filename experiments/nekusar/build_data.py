import json, math, statistics, os
from sim import CARDS, load_deck
e1 = json.load(open('exp1.json')); e2 = json.load(open('exp2.json')); e3 = json.load(open('exp3.json'))
os.makedirs('out', exist_ok=True)
code = lambda f: {'label': f, 'value': open(f).read(), 'type': 'code', 'lang': 'python'}
def dump(name, rows, files, note):
    meta = [{'label': 'Method', 'value': note}] + [code(f) for f in files]
    json.dump({'rows': rows, 'meta': meta}, open(f'out/{name}.json', 'w'))
r1 = lambda x: None if x is None else round(x, 4)
LBL = {'goldfish': 'Goldfish (no interaction)', 'flat': 'Flat interaction', 'archenemy': 'Archenemy-scaled', 'heavy': 'Archenemy, 2x interaction'}
modes, curve = [], []
for m in ['goldfish', 'flat', 'archenemy', 'heavy']:
    s = e1['base_' + m]; n = s['n']; rs = s['reasons']
    modes.append(dict(mode=m, label=LBL[m], games=n, win=r1(s['win']), win_t6=r1(s['by']['6']), win_t7=r1(s['by']['7']), win_t8=r1(s['by']['8']), win_t10=r1(s['by']['10']),
                      mean_win_turn=round(s['mean_turn'], 2), median_win_turn=s['median_turn'],
                      opp_won=r1(rs.get('opponent_won', 0) / n), died=r1(rs.get('died', 0) / n),
                      nek_first_turn=round(s['nek_first_mean'], 2), nek_casts=round(s['nek_casts'], 2)))
    for t in range(4, 17):
        curve.append(dict(mode=LBL[m], turn=t, win_by_turn=r1(s['by'][str(t)])))
dump('modes', modes, ['sim.py', 'exp1.py'], '4,000 simulated games per mode, same seeds. Win = all three opponents at 0 life by round 16.')
dump('curve', curve, ['exp1.py'], 'Share of all games won on or before each round.')

PL = {'asap': 'As soon as castable', 'turn5': 'Hold until turn 5', 'wheel_in_hand': 'Only with a wheel in hand',
      'protected': 'Only with Boots/Greaves or counter backup', 'same_turn': 'Only if a wheel fits the same turn'}
pol = []
for p, l in PL.items():
    g = e1[f'pol_goldfish_{p}']; a = e1[f'pol_archenemy_{p}']
    pol.append(dict(policy=l, gf_mean_win_turn=round(g['mean_turn'], 2), gf_win_t6=r1(g['by']['6']), gf_win_t7=r1(g['by']['7']), gf_win_t8=r1(g['by']['8']), ae_win_t7=r1(a['by']['7']),
                    ae_win=r1(a['win']), ae_win_t10=r1(a['by']['10']), ae_nek_first=round(a['nek_first_mean'], 2),
                    ae_nek_removed=round(a['removed_per_game'].get('Nekusar, the Mindrazer', 0), 2)))
dump('policy', pol, ['exp1.py'], '3,000 games per policy per mode; policies stop applying from round 7.')

nt = []
for k, v in e1['base_archenemy']['by_nek_turn'].items():
    k = int(k)
    if 2 <= k <= 10 and v['n'] >= 30:
        nt.append(dict(nek_turn=k, games=v['n'], win=r1(v['win'])))
dump('nekturn', nt, ['exp1.py'], 'Archenemy mode, as-soon-as-possible policy: games grouped by the round Nekusar first resolved. Correlational: late Nekusar also means a weak draw.')

b = e2['BASE']
def pse(x, y, kind):
    if kind == 'win':
        d = [int(a[0]) - int(c[0]) for a, c in zip(x, y)]
    else:
        d = [(a[1] if a[0] else 17) - (c[1] if c[0] else 17) for a, c in zip(x, y)]
    return statistics.pstdev(d) / math.sqrt(len(d))
dmg_g = e1['base_goldfish']['dmg_per_game']; rem = e1['base_archenemy']['removed_per_game']
flatd = {k[1:]: v for k, v in e3.items() if k.startswith('-')}
cards = []
for k, v in e2.items():
    if not k.startswith('-') or k.startswith('-1 land'):
        continue
    c = k[1:]
    dw = b['a']['win'] - v['a']['win']; se = pse(b['a']['raw'], v['a']['raw'], 'win')
    dt = v['g']['turn'] - b['g']['turn']; seg = pse(v['g']['raw'], b['g']['raw'], 'turn')
    role = CARDS[c]['role']
    def fast(x, y, t):
        dd = [int(a[0] and a[1] <= t) - int(q[0] and q[1] <= t) for a, q in zip(x, y)]
        return sum(dd) / len(dd) * 100, statistics.pstdev(dd) / math.sqrt(len(dd)) * 100
    g6, _ = fast(b['g']['raw'], v['g']['raw'], 6)
    g7, g7s = fast(b['g']['raw'], v['g']['raw'], 7)
    a7, _ = fast(b['a']['raw'], v['a']['raw'], 7)
    if c == 'Phyrexian Tyranny':
        verdict = 'Cut'
    elif role in ('removal', 'wipe', 'rift', 'removal_weak'):
        verdict = 'Interaction (model undervalues)'
    elif dw >= 0.009 and dw > 2 * se:
        verdict = 'Pulling weight'
    elif dw <= -0.004 and dw < -1.5 * se:
        verdict = 'Cut candidate'
    else:
        verdict = 'Filler (no clear effect)'
    fl = None
    if c in flatd:
        fl = r1(e3['BASE']['flat']['win'] - flatd[c]['flat']['win'])
        if verdict == 'Cut candidate':
            verdict = 'Draws hate, adds little' if fl <= 0.003 else 'Filler (no clear effect)'
    cards.append(dict(card=c, role=role, salt=CARDS[c]['salt'], d_win_pts=round(dw * 100, 2), se_pts=round(se * 100, 2),
                      d_win_t10_pts=round((b['a']['w10'] - v['a']['w10']) * 100, 2),
                      d_goldfish_turns=round(dt, 3), se_turns=round(seg, 3), verdict=verdict, gf_t6_pts=round(g6, 2), gf_t7_pts=round(g7, 2), gf_t7_se=round(g7s, 2), ae_t7_pts=round(a7, 2),
                      goldfish_dmg_per_game=round(dmg_g.get(c, 0), 1), removed_per_game_ae=round(rem.get(c, 0), 3),
                      flat_d_win_pts=None if fl is None else round(fl * 100, 2)))
cards.sort(key=lambda r: -r['d_win_pts'])
dump('cards', cards, ['exp2.py', 'exp3.py'],
     'Each nonland card replaced by a blank, 3,000 goldfish + 4,000 archenemy games on the same shuffles as the full deck. '
     'd_win_pts = archenemy win % lost without the card (positive = card helps). d_goldfish_turns = goldfish turns slower without it. '
     'flat_d_win_pts = the same test in flat mode, run for the cards that looked odd.')

sw = []
base_a = e3['BASE']['archenemy']; base_g = e3['BASE']['goldfish']
sw.append(dict(option='Current list (Tyranny in)', gf_win_t6=r1(base_g['w6']), gf_win_t7=r1(base_g['w7']), ae_win_t7=r1(base_a['w7']), ae_win=r1(base_a['win']), ae_win_t10=r1(base_a['w10']), gf_avg_turn=round(base_g['turn'], 2), gf_self_kills_per_1000=round(base_g['reasons'].get('died', 0) / 3, 1)))
v = e3['-Phyrexian Tyranny']
sw.append(dict(option='Tyranny → blank card', gf_win_t6=r1(v['goldfish']['w6']), gf_win_t7=r1(v['goldfish']['w7']), ae_win_t7=r1(v['archenemy']['w7']), ae_win=r1(v['archenemy']['win']), ae_win_t10=r1(v['archenemy']['w10']), gf_avg_turn=round(v['goldfish']['turn'], 2), gf_self_kills_per_1000=round(v['goldfish']['reasons'].get('died', 0) / 3, 1)))
for k, v in e3.items():
    if k.startswith('Tyranny->') or k.startswith('Speed:'):
        nm = ('Tyranny → ' + k.split('->')[1]) if k.startswith('Tyranny->') else 'Speed package: Tyranny → Ob Nixilis, Kess → Incendiary Command, Psychosis Crawler → Swamp'
        sw.append(dict(option=nm, gf_win_t6=r1(v['goldfish']['w6']), gf_win_t7=r1(v['goldfish']['w7']), ae_win_t7=r1(v['archenemy']['w7']), ae_win=r1(v['archenemy']['win']), ae_win_t10=r1(v['archenemy']['w10']), gf_avg_turn=round(v['goldfish']['turn'], 2), gf_self_kills_per_1000=round(v['goldfish']['reasons'].get('died', 0) / 3, 1)))
dump('swaps', sw, ['exp3.py'], "4,000 archenemy + 3,000 goldfish games each, same seeds. gf_avg_turn counts unfinished games as turn 17. Self-kills are goldfish games where you died to your own cards' life loss.")

dmg = []
da = e1['base_archenemy']['dmg_per_game']
for k, v in dmg_g.items():
    if v >= 0.05:
        dmg.append(dict(source=k, goldfish=round(v, 1), archenemy=round(da.get(k, 0), 1)))
dump('damage', dmg, ['sim.py', 'exp1.py'], 'Average life taken from opponents per game, credited to the card whose trigger caused it (overkill not counted). Wheels deal no damage themselves: they feed the pingers.')
print(len(cards), [ (c['card'], c['verdict']) for c in cards if c['verdict'] in ('Cut','Cut candidate')])
print(sw)

import re
src = open('sim.py').read()
est = {m.group(1): float(m.group(2)) for m in re.finditer(r"""card\((?:'|")(.+?)(?:'|"), '[^']*', '[A-Z]', ([0-9.]+)""", src)}
from sim import REAL_SALT
est.setdefault('Nekusar, the Mindrazer', 1.60)
CMD, MAIN, SIDE = load_deck('deck.txt')
salt = []
for c, v in sorted(REAL_SALT.items(), key=lambda x: -x[1]):
    salt.append(dict(card=c, salt=round(v, 2), zone='Sideboard' if c in SIDE else ('Commander' if c == CMD else 'Main'), earlier_estimate=est.get(c)))
dump('salt', salt, ['sim.py'], "EDHREC salt score for each card (the card object's salt field on json.edhrec.com/pages/cards/<card>.json), read 2026-11-25. Cyclonic Rift and Sheoldred from EDHREC's top-100 salt list. earlier_estimate is the value the first run used.")
print('salt rows', len(salt), salt[:3], [r for r in salt if r['earlier_estimate'] is None])

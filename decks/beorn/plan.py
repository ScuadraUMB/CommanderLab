"""Beorn AI: ramp, build a board of Bears, pump, and attack.

Each main phase: play a land, then cast the best-scoring castable card until nothing scores
above zero. Combat: Beorn's trigger, Ursine Monstrosity and Unnatural Growth at the beginning
of combat; then attackers are split across opponents, lowest life first, sending each
opponent only as much as the estimate says is needed to kill them. Attacks that a blocker
would kill for free are skipped unless the creature is a token. Protection spells are held
for removal and wipes; Veil of Summer stops counterspells.
"""
from engine.core import CARDS, LANDS
from decks.beorn.cards import BEORN, bears, greatest_power, _fight, _ursine_types

ADV = 'Beorn, Reluctant Host // Till and Tend'
FIRST = 'Studious First-Year // Rampant Growth'
VAST = 'Vastlands Scavenger // Bind to Life'


def fodder_value(g, p):
    return 99 if p.name == BEORN else p.d['val']


def protected(g):
    return {q.equip for q in g.perms if q.name == 'Lightning Greaves' and q.equip}


def blocks(g, attackers):
    from engine.core import default_blocks
    return default_blocks(g, attackers)


def green_creature(n):
    d = CARDS.get(n)
    return d is not None and 'C' in d['types'] and 'G' in d['colors']


def stack_power(g, d):
    if d['name'] == 'Lumra, Bellow of the Woods':
        return len(g.lands)
    return d['pt'][0] if d['pt'] else 0


def best_counter_target(g):
    cs = g.creatures()
    if not cs:
        return None
    return max(cs, key=lambda p: (p.name == BEORN, 'trample' in g.kws(p) or 'flying' in g.kws(p),
                                  g.power(p), p.uid))


def ayula_choice(g, ayula, entering):
    if g.mode != 'goldfish':
        pick = best_fight(g, bears_only=True)
        if pick:
            mine, i, c = pick
            _fight(g, mine, i, c)
            return
    bs = [p for p in g.creatures() if g.is_type(p, 'Bear')]
    if bs:
        t = max(bs, key=lambda p: (p.name == BEORN, 'trample' in g.kws(p), g.power(p), p.uid))
        t.plus += 2; g.annihilate(t)


def best_fight(g, bears_only=False, need_survive=True):
    """My creature that kills the most threatening opposing creature (and survives)."""
    opp = sorted(g.opp_creatures(), key=lambda ic: -(g.opower(ic[1]) + 2 * ic[1].fly))
    mine = [p for p in g.creatures() if not bears_only or g.is_type(p, 'Bear')]
    for i, c in opp:
        if g.opower(c) < 3 and not c.fly:
            break
        ok = [p for p in mine if (g.power(p) >= g.otough(c) - c.dmg or 'deathtouch' in g.kws(p))
              and (not need_survive or (g.tough(p) > g.opower(c) and not c.dt) or 'indestructible' in g.kws(p))]
        if ok:
            return (min(ok, key=lambda p: (g.power(p), p.uid)), i, c)
    return None


def gsz_pick(g, x):
    cands = [c for c in sorted(set(g.lib)) if green_creature(c) and CARDS[c]['mv'] <= x]
    cands = [c for c in cands if not (CARDS[c].get('legendary') and g.has(c))]
    if not cands:
        return None
    ncr = len(g.creatures())
    def v(c):
        d = CARDS[c]
        s = d['val']
        if c == 'Craterhoof Behemoth':
            s = 2 + ncr
        if d['role'] == 'dork' and len(g.lands) >= 5:
            s = 1
        return s
    return max(cands, key=lambda c: (v(c), c))


def free_cast(g, name):
    if name in LANDS:
        g.put_land(name, tapped=False)
        return
    if name not in CARDS or name == 'BLANK':
        return
    g.casts[name] += 1
    g.casts['(free cast)'] += 1
    g.A += CARDS[name]['salt'] or 0.5
    g.emit('cast', name)
    if 'S' in CARDS[name]['types'] or 'I' in CARDS[name]['types']:
        if name in ('Savage Punch', 'Ram Through'):
            g.resolve(name, pick=best_fight(g))
            return
        if name in ('Trash the Town', 'Epic Fight', "Tyvar's Stand"):
            g.resolve(name, target=best_counter_target(g))
            return
    g.resolve(name)


def rishkar_free(g):
    cs = [c for c in g.hand if c in CARDS and not g.is_land(c) and CARDS[c]['mv'] <= 5 and score(g, c) > 0]
    if cs:
        c = max(cs, key=lambda c: (score(g, c), c))
        g.hand.remove(c)
        free_cast(g, c)


# ----------------------------------------------------------------- damage estimate
def evasive_from(g, p, c):
    return not g.evasive_vs(p, c)


def est_damage(g, att, i, extra=0, trample_all=False):
    """Rough damage `att` deals to opponent i through its untapped blockers."""
    o = g.opps[i]
    blockers = sorted([c for c in o.cr if not c.tapped], key=lambda c: -g.otough(c))
    rows = sorted([(g.power(p) + extra, trample_all or 'trample' in g.kws(p), p) for p in att],
                  key=lambda r: -r[0])
    dmg = 0
    used = set()
    for pw, tr, p in rows:
        if g.flags.get('ruxa') and 'vanilla' in p.d['kw']:
            dmg += pw; continue
        elig = [c for c in blockers if id(c) not in used and g.evasive_vs(p, c)]
        if not elig:
            dmg += pw; continue
        c = elig[0]; used.add(id(c))
        if tr:
            dmg += max(0, pw - g.otough(c))
    return dmg


def attackers(g):
    out = []
    for p in g.creatures():
        if p.tapped or p.d['role'] == 'dork':
            continue
        haste = 'haste' in g.kws(p) or p.uid in protected(g)
        if p.sick and not haste:
            continue
        if g.power(p) <= 0:
            continue
        out.append(p)
    return out


def pump_gain(g, extra, trample=False):
    att = attackers(g) + [p for p in g.creatures() if p.sick and p.d['role'] != 'dork' and False]
    if not att:
        return 0, False
    L = g.living()
    base = sum(est_damage(g, att, i) for i in L[:1]) if L else 0
    i = min(L, key=lambda j: g.opps[j].life)
    after = est_damage(g, att, i, extra, trample)
    lethal = after >= g.opps[i].life
    return after - est_damage(g, att, i), lethal


# ----------------------------------------------------------------- casting
def mana_now(g):
    return g.mana_sources()


def score(g, n):
    d = CARDS[n]
    r = d['role']
    lands = len(g.lands)
    if n == ADV:
        return 6 if sum(1 for c in g.hand if g.is_land(c)) >= 2 and lands <= 6 else d['val'] - 0.1 * d['mv']
    if r in ('dork', 'rock'):
        return (9 - d['mv']) if lands <= 5 else 1.5
    if r == 'ramp' and 'S' in d['types']:
        return (8.5 - d['mv']) if lands <= 6 else (1 if 'Forest' in g.lib else -1)
    if n == FIRST:
        return 7 if lands <= 6 else 1.5
    if r == 'tutor':
        if n == 'Natural Order':
            sac = natural_order_sac(g)
            return 7.5 if sac is not None else -1
        return 6.5
    if n == 'Craterhoof Behemoth':
        return 2 + len(g.creatures())
    if n == 'Overwhelming Stampede':
        gain, lethal = pump_gain(g, greatest_power(g), trample=True)
        return 8.5 if (lethal or gain >= 12) else -1
    if n == 'Return of the Wildspeaker':
        gain, lethal = pump_gain(g, 3)
        if lethal and gain > 0:
            return 8
        gp = max((g.power(p) for p in g.creatures() if 'Human' not in p.d['sub']), default=0)
        return 4 if gp >= 4 and len(g.hand) <= 3 else -1
    if n == "Rishkar's Expertise":
        return 5 if greatest_power(g) >= 5 else -1
    if n == 'Epic Fight':
        t = best_counter_target(g)
        return 3.5 if t is not None and not t.sick and g.power(t) >= 6 else -1
    if n == 'Trash the Town':
        return 3 if g.mana_sources() >= 6 and best_counter_target(g) is not None else -1
    if r == 'protect' or r == 'dead':
        return -1
    if n in ('Savage Punch', 'Ram Through'):
        return 5 if g.mode != 'goldfish' and best_fight(g, need_survive=(n == 'Savage Punch')) else -1
    if n == 'Beast Within':
        big = [c for i, c in g.opp_creatures() if g.opower(c) >= 7]
        return 4.5 if big else -1
    if n == 'Rampaging Yao Guai':
        return 3 + 0.6 * max(0, g.mana_sources() - 3) - 0.1 * d['mv']
    base = d['val'] - 0.12 * d['mv']
    if r in ('draw', 'engine'):
        base += 1.2 if g.round <= 6 else 0
    if 'Bear' in d['sub'] or 'changeling' in d['kw']:
        base += 0.4 * (g.has(BEORN) + g.has('Ayula, Queen Among Bears') + g.has('Metallic Mimic')
                       + g.has('Adaptive Automaton'))
    return base


def natural_order_sac(g):
    cs = [p for p in g.creatures() if 'G' in p.d['colors'] and p.name != BEORN]
    if not cs:
        return None
    return min(cs, key=lambda p: (p.d['val'], p.uid))


def castable(g, n, x=0, alt=None, reserve=0):
    gc, pips = g.cost(n, alt)
    return g.can_pay(gc + x, pips, reserve)


def candidates(g):
    out = []
    for n in sorted(set(g.hand)):
        if n not in CARDS or n == 'BLANK' or g.is_land(n):
            continue
        d = CARDS[n]
        if d.get('legendary') and g.has(n):
            continue
        out.append((score(g, n), n, 'hand'))
    if g.cmd_zone:
        out.append((9.5, g.cmd, 'cmd'))
    if g.has('Realmwalker') and g.lib:
        top = g.lib[-1]
        if top in CARDS and 'C' in CARDS[top]['types'] and \
                ('Bear' in CARDS[top]['sub'] or 'changeling' in CARDS[top]['kw']):
            out.append((score(g, top) + 0.5, top, 'lib'))
    if ADV in g.exile:
        out.append((CARDS[ADV]['val'], ADV, 'exile'))
    out.sort(key=lambda t: (-t[0], t[1]))
    return out


def reserve_for_protection(g):
    if g.mode == 'goldfish':
        return 0
    if 'Heroic Intervention' in g.hand and sum(g.threat(p) for p in g.creatures()) >= 14:
        return 2
    return 0


def cast_best(g, reserve=0):
    for s, n, zone in candidates(g):
        if s <= 0:
            break
        d = CARDS[n]
        if n == ADV and zone == 'hand' and s == 6:
            if castable(g, n, alt=(1, ['G']), reserve=reserve):
                g.pay(1, ['G'], reserve)
                g.hand.remove(n); g.exile.append(n)
                g.casts['Till and Tend'] += 1
                g.flags['extra_land'] = g.round
                g.play_land()
                return True
            continue
        if n == "Green Sun's Zenith":
            x = g.mana_sources() - 1 - reserve
            if x >= 1 and gsz_pick(g, x) and castable(g, n, x, reserve=reserve):
                return g.cast(n, zone=zone, x=x, reserve=reserve)
            continue
        if n == 'Rampaging Yao Guai':
            x = g.mana_sources() - 3 - reserve
            if x >= 1 and castable(g, n, x, reserve=reserve):
                g.flags['x_yao'] = x
                g.flags['x_last'] = x
                ok = g.cast(n, zone=zone, x=x, reserve=reserve)
                g.flags['x_last'] = 0
                return ok
            continue
        if n == 'Natural Order':
            sac = natural_order_sac(g)
            if sac is not None and castable(g, n, reserve=reserve):
                return g.cast(n, sac=sac, reserve=reserve)
            continue
        if n == 'Return of the Wildspeaker':
            gain, lethal = pump_gain(g, 3)
            if castable(g, n, reserve=reserve):
                return g.cast(n, mode='pump' if lethal and gain > 0 else 'draw', reserve=reserve)
            continue
        if n in ('Savage Punch', 'Ram Through'):
            pick = best_fight(g, need_survive=(n == 'Savage Punch'))
            if pick and castable(g, n, reserve=reserve):
                return g.cast(n, pick=pick, reserve=reserve)
            continue
        if n == 'Beast Within':
            big = [(i, c) for i, c in g.opp_creatures() if g.opower(c) >= 7]
            if big and castable(g, n, reserve=reserve):
                return g.cast(n, pick=max(big, key=lambda ic: g.opower(ic[1])), reserve=reserve)
            continue
        if n == 'Trash the Town':
            t = best_counter_target(g)
            if castable(g, n, 4, reserve=reserve):
                return g.cast(n, x=4, target=t, reserve=reserve)
            continue
        if n == 'Epic Fight':
            if castable(g, n, reserve=reserve):
                return g.cast(n, target=best_counter_target(g), reserve=reserve)
            continue
        if castable(g, n, reserve=reserve):
            if 'C' in d['types']:
                g.flags['first_creature_pending'] = True
            ok = g.cast(n, zone=zone, reserve=reserve)
            if 'C' in d['types']:
                g.flags['first_creature'] = (g.round, g.my_active)
            return ok
    return False


# ----------------------------------------------------------------- other actions
def prepared(g, reserve=0):
    did = False
    for p in g.creatures():
        if not p.data.get('prepared'):
            continue
        if p.name == FIRST and len(g.lands) <= 7 and 'Forest' in g.lib and g.can_pay(1, ['G'], reserve):
            g.pay(1, ['G'], reserve); p.data['prepared'] = False
            g.casts['Rampant Growth (First-Year copy)'] += 1
            g.fetch_basic(tapped=True); did = True
        elif p.name == VAST and g.can_pay(4, ['G'], reserve) and len(g.lib) > 12:
            g.pay(4, ['G'], reserve); p.data['prepared'] = False
            g.casts['Bind to Life (copy)'] += 1
            milled = g.mill(7)
            cs = [c for c in milled if c in CARDS and 'C' in CARDS[c]['types']]
            if cs:
                c = max(cs, key=lambda c: (CARDS[c]['val'], c))
                g.gy.remove(c); g.emit('left_gy', c); g.enter(c)
            did = True
    return did


def three_tree(g):
    if g.flags.get('ttc') == g.round or not any(L['n'] == 'Three Tree City' for L in g.lands):
        return
    b = bears(g)
    if b >= 4 and len(g.pool) >= 3 and 'C' in g.pool:
        g.pool.remove('C')
        for _ in range(2):
            g.pool.remove('C' if 'C' in g.pool else g.pool[0])
        g.pool += ['G'] * b
        g.flags['ttc'] = g.round


def mosswort(g):
    h = g.flags.get('mosswort')
    if not h or g.flags.get('moss_used'):
        return
    tot = sum(max(0, g.power(p)) for p in g.creatures())
    if tot >= 10 and 'G' in g.pool and len(g.pool) >= 2:
        g.pool.remove('G'); g.pool.pop()
        g.flags['moss_used'] = True
        g.casts['Mosswort Bridge (free)'] += 1
        free_cast(g, h)


def spare(g):
    if 'Mother Bear' in g.gy and g.can_pay(3, ['G', 'G']):
        g.pay(3, ['G', 'G']); g.gy.remove('Mother Bear'); g.emit('left_gy', 'Mother Bear')
        g.casts['Mother Bear (graveyard)'] += 1
        g.token('Bear Token', 2)
    for q in g.mine("Beorn's Hospitality"):
        if g.can_pay(5, ['G', 'G']) and len(g.lands) >= 6:
            g.pay(5, ['G', 'G'])
            q.name = "Beorn's Hospitality (Bear)"
            g.casts["Beorn's Hospitality (animate)"] += 1
    if any(L['n'] == "Rogue's Passage" for L in g.lands):
        pass


def play_lands(g):
    g.play_land()
    if g.flags.get('extra_land') == g.round:
        g.play_land()


def main(g, phase):
    res = 0
    if phase == 1:
        play_lands(g)
        three_tree(g)
    else:
        res = reserve_for_protection(g)
    for _ in range(40):
        if cast_best(g, res):
            continue
        if prepared(g, res):
            continue
        break
    mosswort(g)
    if phase == 2:
        spare(g)
    for q in g.mine('Lightning Greaves'):
        cs = g.creatures()
        q.equip = max(cs, key=lambda p: (p.name == BEORN, g.threat(p), p.uid)).uid if cs else None


def beginning_of_combat(g):
    for q in g.mine(BEORN):
        cs = g.creatures()
        if cs:
            t = max(cs, key=lambda p: ('trample' not in g.kws(p), g.power(p), p.uid))
            t.pkw.add('trample'); t.xsub.add('Bear')
        if bears(g) >= 3:
            g.draw(2)
    for q in g.mine('Ursine Monstrosity'):
        g.mill(1)
        n = _ursine_types(g)
        q.tp += n; q.tt += n; q.tkw.add('indestructible')
    for q in g.perms:
        h = CARDS[q.name].get('my_combat')
        if h:
            h(g, q)


def combat(g):
    beginning_of_combat(g)
    L = g.living()
    if not L:
        return
    att = attackers(g)
    if not att:
        return
    forced = [p for p in att if p.name == 'Ursine Monstrosity']
    att = [p for p in att if p.name != 'Ursine Monstrosity']
    # skip attacks a blocker kills for free (outside goldfish), unless it's a token
    if g.mode != 'goldfish':
        keep = []
        for p in att:
            bad = False
            for i in L:
                for c in g.opps[i].cr:
                    if not c.tapped and g.evasive_vs(p, c) and (g.opower(c) >= g.tough(p) or c.dt) \
                            and g.otough(c) > g.power(p) and 'indestructible' not in g.kws(p):
                        bad = True
            if not bad or p.token:
                keep.append(p)
        att = keep
        if g.life <= 10:
            att = [p for p in att if 'vigilance' in g.kws(p) or g.tough(p) <= 2]
    # attack triggers
    if any(p.name == 'Goreclaw, Terror of Qal Sisma' for p in att):
        for p in g.creatures():
            if g.power(p) >= 4:
                p.tp += 1; p.tt += 1; p.tkw.add('trample')
    if g.has('The Earth King'):
        k = sum(1 for p in att + forced if g.power(p) >= 4)
        for _ in range(k):
            if not g.fetch_basic(tapped=True):
                break
    # split attackers across opponents, lowest life first
    order = sorted(L, key=lambda j: (g.opps[j].life, j))
    groups = {}
    rest = sorted(att, key=lambda p: (g.power(p), p.uid))
    for idx, i in enumerate(order):
        if not rest:
            break
        if idx == len(order) - 1:
            groups[i] = rest; rest = []
            break
        mine = list(rest)
        need = g.opps[i].life
        if est_damage(g, mine, i) < need:
            groups[i] = mine; rest = []
            break
        moved = []
        for p in list(mine):
            trial = [q for q in mine if q is not p]
            if trial and est_damage(g, trial, i) >= need + 2:
                mine = trial; moved.append(p)
        groups[i] = mine; rest = moved
    if forced:
        j = g.rng.choice(L)
        groups.setdefault(j, [])
        groups[j] = groups[j] + forced
    for i, ps in groups.items():
        if ps and g.opps[i].life > 0:
            g.my_attack(ps, i)


# ----------------------------------------------------------------- responses
def _pay_instant(g, n, gc, pips):
    if n in g.hand and g.can_pay(gc, pips):
        g.pay(gc, pips); g.hand.remove(n); g.gy.append(n)
        g.casts[n] += 1; g.A += CARDS[n]['salt'] or 0.5
        return True
    return False


def respond_removal(g, tgt):
    if 'ward' in g.kws(tgt) and g.rng.random() < 0.3:
        g.saves['ward'] += 1
        return True
    if g.threat(tgt) < 4 or g.eval:
        return False
    for n, gc, pips in (("Tamiyo's Safekeeping", 0, ['G']), ("Tyvar's Stand", 0, ['G']),
                        ('Heroic Intervention', 1, ['G']), ('Blinding Fog', 2, ['G'])):
        if n == 'Blinding Fog' and not g.is_creature(tgt):
            continue
        if _pay_instant(g, n, gc, pips):
            g.saves[n] += 1
            return True
    return False


def respond_wipe(g):
    if _pay_instant(g, 'Heroic Intervention', 1, ['G']):
        for p in g.perms:
            p.tkw.add('indestructible')
        g.saves['Heroic Intervention'] += 1
        return
    best = max(g.creatures(), key=lambda p: (g.threat(p), p.uid), default=None)
    if best is None:
        return
    for n in ("Tamiyo's Safekeeping", "Tyvar's Stand"):
        if _pay_instant(g, n, 0, ['G']):
            best.tkw.add('indestructible')
            g.saves[n] += 1
            return


def stop_counter(g, name):
    if _pay_instant(g, 'Veil of Summer', 0, ['G']):
        g.saves['Veil of Summer'] += 1
        return True
    return False


def opp_end_step(g, i):
    for p in g.perms:
        p.tkw.discard('indestructible')
    if g.opp_seat(i) != (g.seat - 1) % 4:
        return
    for n in ('Ashcoat Bear', 'Little Bear'):     # flash creatures with leftover mana
        if n in g.hand and castable(g, n):
            g.cast(n)

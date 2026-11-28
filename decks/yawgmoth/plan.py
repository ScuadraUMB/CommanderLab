"""Yawgmoth AI: what to cast, when to sacrifice, how to respond.

Greedy, like the Nekusar AI: each main phase it plays a land, makes mana, then
casts the best castable card until nothing scores above zero, then runs the
Yawgmoth loop for as long as each sacrifice is worth it. Infinite combos are not
hard-coded: two undying creatures, or Nest of Scarabs, make each sacrifice free,
so the loop keeps going until the opponents are dead, the library is nearly empty
or life gets low.
"""
from engine.core import CARDS, LANDS
from decks.yawgmoth.cards import Y, MIK, PIT, best_gy_creature, _best_opp

TOKEN_FV = {'Eldrazi Spawn': 0.1, 'Eldrazi Scion': 0.12, 'Pest Token': 0.12, 'Insect Token': 0.12,
            'Rat Token': 0.18, 'Human Soldier Token': 0.18, 'Snake Token': 0.22, 'Faerie Token': 0.3,
            'Zombie Token': 0.35, 'Shapeshifter Token': 0.6, 'Thrull Token': 0.15, 'Decayed Zombie Token': 0.12}
FV_FIXED = {'Myr Moonvessel': 0.3}
RECUR_FV = {'Reassembling Skeleton': 0.3, 'Bloodghast': 0.35, 'Nether Traitor': 0.25, 'Carrier Thrall': 0.45}
DRAIN_EACH = ('Zulaport Cutthroat', 'Bastion of Remembrance', 'Vindictive Vampire', 'The Meathook Massacre',
              'Syr Konrad, the Grim')
DRAIN_ONE = ('Blood Artist', 'Falkenrath Noble')


def fodder_value(g, p):
    if p.name == Y:
        return 99
    if p.token:
        v = TOKEN_FV.get(p.name, 0.3)
        if p.name == 'Snake Token' and g.has('Ophiomancer'):
            v = 0.1
        return v
    d = p.d
    if p.name in FV_FIXED:
        return FV_FIXED[p.name]
    if p.name == PIT and not outlet(g):
        return 2.5          # dying with no outlet means its undying return goes to an opponent
    if g.has_undying(p):
        return 0.05 if p.name == "Geralf's Messenger" else 0.1
    if p.name in RECUR_FV:
        return RECUR_FV[p.name]
    return d['val']


def protected(g):
    out = set()
    for q in g.perms:
        if q.name == 'Lightning Greaves' and q.equip:
            out.add(q.equip)
    return out


def blocks(g, attackers):
    from engine.core import default_blocks
    return default_blocks(g, attackers)


# ----------------------------------------------------------------- estimates
def drain_per_death(g, p, mine=True):
    k = len(g.living())
    v = 0
    for q in g.perms:
        n = q.name
        if mine and n in DRAIN_EACH and not (n == 'Vindictive Vampire' and q is p):
            if n == 'Syr Konrad, the Grim' and q is p:
                continue
            v += k
        if n in DRAIN_ONE:
            v += 1
        if not mine and n == 'Massacre Wurm':
            v += 2
        if not mine and n == 'Syr Konrad, the Grim':
            v += k
    if mine and p is not None:
        if p.name == 'Kokusho, the Evening Star':
            v += 5 * k
        returns = g.has_undying(p) and not p.token
        if returns:
            if p.name == "Geralf's Messenger":
                v += 2
            if g.has('Ayara, First of Locthwain') and 'B' in p.d['colors']:
                v += k
    return v


def life_per_death(g, p):
    k = len(g.living())
    v = 0
    for q in g.perms:
        n = q.name
        if n in ('Zulaport Cutthroat', 'Bastion of Remembrance'):
            v += k
        elif n in ('Blood Artist', 'Falkenrath Noble', 'Vindictive Vampire', 'Deathgreeter'):
            v += 1
        elif n == 'Midnight Reaper' and p is not None and not p.token:
            v -= 1
    if p is not None and p.name == 'Pest Token':
        v += 1
    return v


def total_opp_life(g):
    return sum(max(0, g.opps[i].life) for i in g.living())


# ----------------------------------------------------------------- Yawgmoth loop
def outlet(g):
    if g.has(Y):
        return 'yawg'
    if g.has('Viscera Seer'):
        return 'seer'
    return None


def choose_fodder(g, allow_value=False):
    cands = [p for p in g.creatures() if p.name != Y]
    if not cands:
        return None
    return min(cands, key=lambda p: (fodder_value(g, p), p.uid))


def choose_target(g, fod):
    mine = [p for p in g.creatures() if p is not fod and p.name != Y]
    # 1. reset an undying creature so it can be sacrificed again
    for p in mine:
        if p.plus > 0 and 'undying' in g.kws(p) and not p.token:
            return ('me', p)
    # 2. kill an opposing creature
    killable = [(i, c) for i, c in g.opp_creatures() if g.otough(c) - c.dmg <= 1]
    if killable:
        i, c = max(killable, key=lambda ic: g.opower(ic[1]) + 2 * ic[1].fly)
        return ('opp', (i, c))
    # 3. an undying 1-toughness creature of mine with no +1/+1 counter: dies and returns
    if drain_per_death(g, None) > 0:
        for p in mine:
            if p.plus == 0 and 'undying' in g.kws(p) and g.tough(p) == 1 and not p.token:
                return ('me', p)
    # 4. shrink the biggest opposing creature
    opp = g.opp_creatures()
    if opp:
        i, c = max(opp, key=lambda ic: g.opower(ic[1]) + 2 * ic[1].fly)
        return ('opp', (i, c))
    # 5. with Nest of Scarabs, any of my sturdier creatures (makes an Insect)
    if g.has('Nest of Scarabs'):
        sturdy = [p for p in mine if g.tough(p) >= 3 and p.name not in DRAIN_EACH + DRAIN_ONE]
        if sturdy:
            return ('me', max(sturdy, key=lambda p: g.tough(p)))
    return None


def is_free(g, fod, tgt):
    if fod.token and g.has('Nest of Scarabs') and tgt is not None:
        return True
    und = g.has_undying(fod) and not fod.token
    if und and tgt is not None and tgt[0] == 'me' and tgt[1].plus > 0:
        return True
    if und and g.has('Nest of Scarabs') and tgt is not None:
        return False
    return False


def lethal_available(g):
    """Rough check: can sacrificing everything (or a free loop) kill the table?"""
    if not outlet(g):
        return False
    fods = [p for p in g.creatures() if p.name != Y]
    if not fods:
        return False
    per = [drain_per_death(g, p) for p in fods]
    fod = choose_fodder(g)
    tgt = choose_target(g, fod)
    if outlet(g) == 'yawg' and is_free(g, fod, tgt) and drain_per_death(g, fod) > 0:
        net_life = -1 + life_per_death(g, fod)
        iters = min(len(g.lib) - 5, (g.life - 2) // max(1, -net_life) if net_life < 0 else 999)
        if iters * drain_per_death(g, fod) >= total_opp_life(g):
            return True
    return sum(per) >= total_opp_life(g) + 3


def pit_response(g, p):
    """Treacherous Pit-Dweller came back from the graveyard: its control-change trigger is on the stack.
    Sacrifice it in response. With Yawgmoth and spare fodder, first reset it (-1/-1 counter cancels the
    +1/+1) so it returns again; each return is a new trigger and the old one fizzles."""
    how = outlet(g)
    if not how or g.life <= 1:
        return False
    depth = g.flags.get('pit_depth', 0)
    g.flags['pit_depth'] = depth + 1
    try:
        if how == 'yawg' and g.life > 3 and depth < 30 and len(g.lib) > 6:
            others = [q for q in g.creatures() if q is not p and q.name != Y]
            if others:
                f = min(others, key=lambda q: (fodder_value(g, q), q.uid))
                if fodder_value(g, f) <= 0.6:
                    sac_once(g, f, ('me', p), 'yawg')
        if p in g.perms:
            if how == 'yawg' and len(g.lib) > 2:
                sac_once(g, p, choose_target(g, p), 'yawg')
            else:
                g.sac(p)
    finally:
        g.flags['pit_depth'] = depth
    return True


def sac_once(g, fod, tgt, how):
    if how == 'yawg':
        g.lose_life(1)
    g.sac(fod)
    if how == 'yawg':
        if tgt is not None:
            if tgt[0] == 'me':
                if tgt[1] in g.perms:
                    g.add_minus(tgt[1], 1)
            else:
                i, c = tgt[1]
                if c in g.opps[i].cr:
                    g.add_minus_opp(i, c, 1)
        g.draw(1)


def yawg_loop(g, mode='main', cap=400):
    """Sacrifice while each sacrifice is worth it. mode: main / eot / lethal / respond."""
    did = False
    lethal = mode == 'lethal' or lethal_available(g)
    for _ in range(cap):
        how = outlet(g)
        if how is None or not g.living():
            break
        fod = choose_fodder(g)
        if fod is None:
            break
        tgt = choose_target(g, fod) if how == 'yawg' else None
        if how == 'yawg':
            floor = 2 if lethal else 8
            if g.life - 1 + life_per_death(g, fod) < floor or g.life <= floor:
                if g.has('Viscera Seer') and (lethal or mode == 'respond'):
                    how = 'seer'; tgt = None
                else:
                    break
            per_iter = 1 + len(g.mine('Liliana, Dreadhorde General')) + \
                (1 if g.has('Midnight Reaper') and not fod.token else 0)
            if len(g.lib) <= 3 + per_iter + (0 if lethal else 9):
                if g.has('Viscera Seer') and lethal:
                    how = 'seer'; tgt = None
                else:
                    break
        free = how == 'yawg' and is_free(g, fod, tgt)
        drain = drain_per_death(g, fod)
        fv = fodder_value(g, fod)
        if how == 'yawg':
            card_v = 0 if len(g.lib) < 12 else (1.0 if len(g.hand) <= 5 else 0.35)
            kill_v = 0
            if tgt and tgt[0] == 'opp':
                i, c = tgt[1]
                if g.otough(c) - c.dmg <= 1:
                    kill_v = 0.6 + 0.3 * g.opower(c) + (0.5 if c.fly else 0)
                    drain += drain_per_death(g, None, mine=False)
            gain = 0.3 * drain + card_v + kill_v
            cost = (0.05 if free else fv) + 0.12
        else:
            gain = 0.3 * drain
            cost = fv + 0.05
        if g.has('Grave Pact') or g.has('Dictate of Erebos'):
            gain += 0.4 * sum(1 for i in g.living() if g.opps[i].cr)
        if lethal:
            gain += 10 * drain
        if mode == 'respond':
            gain += 5
        if mode == 'eot':
            cost += 0.2
        if gain <= cost:
            break
        sac_once(g, fod, tgt, how)
        did = True
    return did


# ----------------------------------------------------------------- casting
def opp_threat_target(g):
    t = _best_opp(g)
    if not t:
        return 0
    c = t[1]
    return g.opower(c) + (2 if c.fly else 0)


def my_board_value(g):
    return sum(p.d['val'] for p in g.creatures() if not p.token and fodder_value(g, p) > 0.5)


def opp_power(g):
    return sum(max(0, g.opower(c)) for i, c in g.opp_creatures())


def has_fodder(g):
    return any(p.name != Y for p in g.creatures())


def score(g, n):
    d = CARDS[n]
    r = d['role']
    base = d['val'] - 0.15 * d['mv']
    if r == 'rock':
        return 10 - d['mv']
    if r == 'removal' and 'C' not in d['types']:
        thr = opp_threat_target(g)
        return 5.5 if thr >= 4 else -1
    if r == 'removal':          # creature with removal ETB
        thr = opp_threat_target(g)
        if n == 'Shriekmaw':
            return 5 if thr >= 3 else -1
        return base + (2.5 if thr >= 3 else 0)
    if r == 'wipe':
        if opp_power(g) >= 14 and my_board_value(g) <= 8:
            return 6
        if g.life <= 15 and opp_power(g) >= 8:
            return 6
        return -1
    if n == 'Diabolic Tutor':
        return 4.5 if len(g.lib) > 15 else -1
    if n == "Night's Whisper":
        return 4 if len(g.hand) <= 5 and g.life > 10 else -1
    if n == 'Village Rites':
        f = choose_fodder(g)
        return 4 if f is not None and fodder_value(g, f) <= 0.5 and len(g.hand) <= 5 else -1
    if n in ('Animate Dead', 'Necromancy'):
        b = best_gy_creature(g)
        return 5.5 if b and CARDS[b]['val'] >= 3 else -1
    if n in ('Undying Evil', 'Tragic Slip', 'Dark Ritual'):
        return -1
    if n == "Liliana's Standard Bearer":
        return 4 if g.died_mine_turn >= 2 else (0.5 if len(g.hand) <= 1 else -1)
    if r in ('payoff',):
        base += 1 if (has_fodder(g) or g.has(Y)) else 0
    base += combo_bonus(g, n)
    if n == 'Skullclamp':
        base += 1.5
    if n in ('Grave Pact', 'Dictate of Erebos'):
        # a payoff for a running sacrifice engine: worth little on an empty board
        fod = sum(1 for p in g.creatures() if p.name != Y and fodder_value(g, p) <= 1.5)
        if not (outlet(g) and fod >= 2):
            return 1.5
    if n == 'Gray Merchant of Asphodel':
        base += 0.25 * sum(CARDS[q.name]['pips'].count('B') for q in g.perms if not q.token)
    if n == 'Massacre Wurm':
        base += 0.5 * sum(1 for i, c in g.opp_creatures() if g.otough(c) <= 2)
    if r == 'equip':
        return 3 if g.has(Y) else 0.5
    return base


CLAMP_FIRST = False   # tested: equipping before casting lost 0.55 win points (experiments: /tmp/clamp_ab)

UNDYING = ('Butcher Ghoul', 'Evernight Shade', "Geralf's Messenger", 'Sightless Ghoul')


def _loops(g, p_name, mik):
    """Would this nontoken creature come back when sacrificed (a loop piece)?"""
    d = CARDS[p_name]
    if p_name in (Y, MIK) or 'C' not in d['types']:
        return False
    return 'undying' in d['kw'] or (mik and 'Human' not in d['sub'] and 'changeling' not in d['kw'])


def combo_bonus(g, n):
    """Combo pieces with Yawgmoth: Yawgmoth + two creatures that return (undying, or any non-Human with
    Mikaeus out), or + Pawn + one, + a drain card loops until the table is dead."""
    mik = g.has(MIK) or n == MIK
    relevant = n in UNDYING + ('Pawn of Ulamog', MIK) + DRAIN_EACH + DRAIN_ONE or (mik and _loops(g, n, True))
    if not relevant:
        return 0
    if not (g.has(Y) or g.cmd_zone):
        return 0
    und = sum(1 for p in g.creatures() if not p.token and _loops(g, p.name, mik))
    pawn = g.has('Pawn of Ulamog')
    drain = any(g.has(d) for d in DRAIN_EACH + DRAIN_ONE)
    if n == 'Pawn of Ulamog':
        pawn = True
    elif n in DRAIN_EACH + DRAIN_ONE:
        drain = True
    if n != MIK and _loops(g, n, mik):
        und += 1
    loop = (und >= 2 or (pawn and und >= 1))
    if loop and drain:
        return 6 if g.has(Y) else 3          # this card completes (or all but completes) the combo
    if n == MIK:
        return 2.5 if g.has(Y) else 1.2
    if n in UNDYING or n == 'Pawn of Ulamog':
        return 1.5 if g.has(Y) else 0.8
    return 0


def tutor_pick(g):
    """Diabolic Tutor: the library card the casting AI would most like to have now."""
    best, bv = None, -99
    for n in sorted(set(g.lib)):
        if n not in CARDS or n == 'BLANK' or g.is_land(n):
            continue
        d = CARDS[n]
        if d['role'] in ('removal', 'wipe') or n in ('Diabolic Tutor', 'Dark Ritual', 'Undying Evil'):
            continue
        v = score(g, n) + combo_bonus(g, n) * 0.5 - 0.2 * max(0, d['mv'] - 4)
        if v > bv:
            best, bv = n, v
    return best


def castable(g, n, x=0, alt=None):
    gc, pips = g.cost(n, alt)
    return g.can_pay(gc + x, pips)


def try_ritual(g, n):
    """Cast Dark Ritual if it makes card n castable."""
    if 'Dark Ritual' not in g.hand or 'B' not in g.pool:
        return False
    gc, pips = g.cost(n)
    if g.can_pay(gc, pips):
        return False
    trial = list(g.pool); trial.remove('B'); trial += ['B', 'B', 'B']
    keep = g.pool; g.pool = trial
    ok = g.can_pay(gc, pips)
    g.pool = keep
    if ok:
        g.cast('Dark Ritual')
        g.pool += ['B', 'B', 'B']
        return True
    return False


def cast_best(g):
    cands = []
    for n in sorted(set(g.hand)):
        if n not in CARDS or n == 'BLANK':
            continue
        if g.is_land(n) and n != "Agadeem's Awakening // Agadeem, the Undercrypt":
            continue
        d = CARDS[n]
        if d['types'] & set('CAEP') and d.get('legendary') and g.has(n):
            continue
        if 'P' in d['types'] and g.has(n):
            continue
        cands.append((score(g, n), n))
    if g.cmd_zone:
        cands.append((9.5, g.cmd))
    cands.sort(reverse=True)
    for s, n in cands:
        if s <= 0:
            break
        if n == g.cmd:
            if castable(g, n) and g.cast(n, zone='cmd'):
                return True
            continue
        if n == "Agadeem's Awakening // Agadeem, the Undercrypt":
            continue
        if n == 'The Meathook Massacre':
            x = meathook_x(g)
            if castable(g, n, x):
                g.flags['x_meathook'] = x
                return g.cast(n, x=x)
            continue
        if n == 'Toxic Deluge':
            ts = sorted(g.otough(c) for i, c in g.opp_creatures())
            x = min(ts[-1] if ts else 0, max(0, g.life - 15))
            if x > 0 and castable(g, n):
                return g.cast(n, life=x)
            continue
        if n == 'Village Rites':
            f = choose_fodder(g)
            if castable(g, n):
                return g.cast(n, sac=f)
            continue
        if n == 'Shriekmaw' and not castable(g, n) and castable(g, n, alt=(1, ['B'])):
            g.flags['evoke'] = True
            return g.cast(n, alt=(1, ['B']))
        if n == 'Deadly Rollick' and g.has(Y):
            return g.cast(n, alt=(0, []))
        if castable(g, n):
            return g.cast(n)
        if try_ritual(g, n):
            return True
    # Agadeem's Awakening as a spell
    ag = "Agadeem's Awakening // Agadeem, the Undercrypt"
    if ag in g.hand:
        x = g.mana_sources() - 3
        cs = {CARDS[c]['mv'] for c in g.gy if c in CARDS and 'C' in CARDS[c]['types'] and CARDS[c]['mv'] <= x}
        if x >= 2 and len(cs) >= 2 and castable(g, ag, x):
            return g.cast(ag, x=x)
    return False


def meathook_x(g):
    avail = g.mana_sources() - 2
    best, bv = 0, 0
    for x in range(0, max(0, avail) + 1):
        kill = sum(1 + 0.3 * g.opower(c) for i, c in g.opp_creatures() if g.otough(c) <= x)
        lose = sum(fodder_value(g, p) for p in g.creatures() if g.tough(p) <= x)
        v = kill - lose - 0.05 * x
        if v > bv:
            best, bv = x, v
    return best


# ----------------------------------------------------------------- other actions
def coffers(g):
    if g.flags.get('coffers') == g.round:
        return
    if not any(L['n'] == 'Cabal Coffers' for L in g.lands):
        return
    S = sum(1 for L in g.lands if LANDS[L['n']]['swamp'])
    if S < 4 or len(g.pool) < 3 or 'C' not in g.pool:
        return
    g.pool.remove('C')           # Coffers' own tap
    for _ in range(2):
        g.pool.remove('C' if 'C' in g.pool else g.pool[0])
    g.pool += ['B'] * S
    g.flags['coffers'] = g.round


def black_market(g):
    if not g.has('Black Market Connections'):
        return
    if g.life >= 30:
        modes = (1, 2, 3)
    elif g.life >= 20:
        modes = (1, 2)
    elif g.life >= 12:
        modes = (2,)
    else:
        return
    if 1 in modes:
        g.lose_life(1); g.token('Treasure')
    if 2 in modes:
        g.lose_life(2); g.draw(1)
    if 3 in modes:
        g.lose_life(3); g.token('Shapeshifter Token')


def liliana(g):
    for q in g.mine('Liliana, Dreadhorde General'):
        if g.flags.get('lili') == g.round:
            return
        g.flags['lili'] = g.round
        if q.loy >= 5 and opp_power(g) >= 10:
            q.loy -= 4
            fods = sorted([p for p in g.creatures() if p.name != Y], key=lambda p: fodder_value(g, p))[:2]
            g.kill(fods, 'sac')
            for i in g.living():
                g.opp_sacrifice(i, 2)
        else:
            q.loy += 1
            g.token('Zombie Token')


def greaves(g):
    for q in g.mine('Lightning Greaves'):
        cs = g.creatures()
        if not cs:
            q.equip = None; return
        best = max(cs, key=lambda p: (p.name == Y, g.threat(p)))
        q.equip = best.uid


def skullclamp(g):
    if not g.has('Skullclamp'):
        return False
    clamp = g.mine('Skullclamp')[0]
    did = False
    for _ in range(20):
        if not g.can_pay(1, []):
            break
        cs = [p for p in g.creatures() if g.tough(p) == 1 and fodder_value(g, p) <= 0.6
              and p.uid != clamp.equip]
        if not cs or len(g.lib) < 15:
            break
        p = min(cs, key=lambda p: fodder_value(g, p))
        g.pay(1, [])
        clamp.equip = p.uid
        g.casts['Skullclamp (equip)'] += 1
        g.sba()
        did = True
    return did


def witch(g):
    if not g.has('Chittering Witch'):
        return False
    tg = [(i, c) for i, c in g.opp_creatures() if g.otough(c) - c.dmg <= 2 and g.opower(c) >= 2]
    f = choose_fodder(g)
    if tg and f is not None and fodder_value(g, f) <= 0.5 and g.can_pay(1, ['B']):
        g.pay(1, ['B'])
        i, c = max(tg, key=lambda ic: g.opower(ic[1]))
        g.sac(f)
        c.tt -= 2; c.tp -= 2
        g.sba()
        return True
    return False


def spare_mana(g):
    if 'Reassembling Skeleton' in g.gy and g.can_pay(1, ['B']):
        g.pay(1, ['B']); g.from_gy('Reassembling Skeleton', tapped=True)
        g.casts['Skeleton (return)'] += 1
    if g.has('Phyrexian Reclamation') and g.life > 14 and len(g.hand) <= 3:
        b = best_gy_creature(g)
        if b and CARDS[b]['val'] >= 3 and g.can_pay(1, ['B']):
            g.pay(1, ['B']); g.lose_life(2)
            g.gy.remove(b); g.hand.append(b); g.emit('left_gy', b)
            g.casts['Reclamation (return)'] += 1
    for L in g.lands:
        if L['n'] == 'Castle Locthwain' and g.flags.get('castle') != g.round and len(g.hand) <= 1 \
                and g.life > 12 and len(g.pool) >= 4:
            g.flags['castle'] = g.round
            g.pay(3, ['B'])
            g.draw(1); g.lose_life(len(g.hand))
        if L['n'] == 'War Room' and g.flags.get('war') != g.round and len(g.pool) >= 4 and g.life > 10:
            g.flags['war'] = g.round
            g.pay(4, [])
            g.lose_life(1); g.draw(1)


def main(g, phase):
    if phase == 1:
        g.play_land()
        coffers(g)
        black_market(g)
        liliana(g)
    for _ in range(40):
        greaves(g)
        if lethal_available(g):
            yawg_loop(g, 'lethal')
        if CLAMP_FIRST and len(g.hand) <= 6 and skullclamp(g):   # 2 cards for 1 mana
            continue
        if cast_best(g):
            continue
        if skullclamp(g):
            continue
        if witch(g):
            continue
        if yawg_loop(g, 'main'):
            continue
        break
    if phase == 2:
        spare_mana(g)
        greaves(g)


def combat(g):
    L = g.living()
    if not L:
        return
    i = min(L, key=lambda j: g.opps[j].life)
    blockers = [c for c in g.opps[i].cr if not c.tapped]
    att = []
    for p in g.creatures():
        haste = 'haste' in g.kws(p) or p.uid in protected(g) or \
            (p.name == 'Bloodghast' and any(g.opps[j].life <= 10 for j in L))
        if p.tapped or (p.sick and not haste) or p.name == Y:
            continue
        pw = g.power(p)
        if pw <= 0:
            continue
        elig = [c for c in blockers if g.evasive_vs(p, c)]
        if 'menace' in g.kws(p) and len(elig) < 2:
            elig = []
        killers = [c for c in elig if g.opower(c) >= g.tough(p) or c.dt]
        fv = fodder_value(g, p)
        if not elig:
            att.append(p)
        elif g.life <= 12:
            continue
        elif not killers:
            att.append(p)
        elif fv <= 0.4:
            att.append(p)
    g.my_attack(att, i)
    for p in att:      # decayed: sacrifice it at end of combat
        if 'decayed' in p.d['kw'] and p in g.perms:
            g.sac(p)


# ----------------------------------------------------------------- responses
def respond_removal(g, tgt):
    if 'C' in tgt.d['types'] and tgt.name != Y and outlet(g):
        how = outlet(g)
        if how == 'yawg' and g.life > 3:
            sac_once(g, tgt, choose_target(g, tgt), 'yawg')
        else:
            g.sac(tgt)
        g.saves['sacrificed in response'] += 1
        return True
    if tgt.plus == 0 and 'Undying Evil' in g.hand and 'B' in g.pool and 'C' in tgt.d['types'] \
            and tgt.d['val'] >= 4:
        g.pool.remove('B'); g.hand.remove('Undying Evil'); g.gy.append('Undying Evil')
        g.casts['Undying Evil'] += 1
        tgt.tkw.add('undying')
        g.saves['Undying Evil'] += 1
    return False


def respond_wipe(g):
    if not outlet(g):
        return
    for _ in range(60):
        cs = [p for p in g.creatures() if p.name != Y and 'indestructible' not in g.kws(p)]
        if not cs or not outlet(g):
            break
        p = min(cs, key=lambda p: (p.d['role'] == 'payoff', fodder_value(g, p)))
        how = outlet(g)
        if how == 'yawg' and g.life > 4:
            sac_once(g, p, choose_target(g, p), 'yawg')
        else:
            g.sac(p)


def opp_end_step(g, i):
    if g.opp_seat(i) != (g.seat - 1) % 4:
        if g.has('Ophiomancer') and g.has('Snake Token') and g.has(Y) and len(g.hand) <= 5:
            yawg_loop(g, 'eot', cap=1)
        return
    # the turn right before mine: use open mana
    if "Liliana's Standard Bearer" in g.hand and g.died_mine_turn >= 2 and castable(g, "Liliana's Standard Bearer"):
        g.cast("Liliana's Standard Bearer")
    if 'Reassembling Skeleton' in g.gy and g.can_pay(1, ['B']):
        g.pay(1, ['B']); g.from_gy('Reassembling Skeleton', tapped=True)
        g.casts['Skeleton (return)'] += 1
    if g.has(Y):
        yawg_loop(g, 'eot')

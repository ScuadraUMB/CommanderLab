"""Beorn the Fierce: card definitions (oracle text from Scryfall, data/cards.json).

Modelling notes:
- Opponents' artifacts and enchantments are not modelled, so pure artifact/enchantment
  removal (Krosan Grip, Force of Vigor, Boseiju's channel, the ETBs of Chomping Changeling,
  Masked Vandal and Rampaging Yao Guai) has no target. The bodies still count.
- Castle Garenbrig is treated as a plain Forest-like land.
- Sylvan Library: at 32+ life keep one extra card for 4 life; card selection is not modelled.
"""
from engine.core import card, land, CARDS

BEORN = 'Beorn the Fierce'
G = {'G'}


def bears(g):
    return g.count_type('Bear')


def greatest_power(g):
    cs = g.creatures()
    return max((g.power(p) for p in cs), default=0)


# ----------------------------------------------------------------- commander
def _beorn_buff(g, q, p):
    if p is not q and g.is_creature(p) and g.is_type(p, 'Bear'):
        return (2, 2)
    return (0, 0)
card(BEORN, '3GG', 'C', pt=(6, 6), kw={'trample'}, sub={'Bear', 'Shapeshifter', 'Warrior'}, threat=10,
     role='commander', val=10, key=True, buff=_beorn_buff)

# ----------------------------------------------------------------- bears and lords
card('Ashcoat Bear', '1G', 'C', pt=(2, 2), kw={'flash'}, sub={'Bear'}, threat=1, role='bear', val=2)
card('Wilson, Refined Grizzly', '1G', 'C', pt=(2, 2), kw={'reach', 'vigilance', 'trample', 'ward'},
     sub={'Bear', 'Warrior'}, threat=3, role='bear', val=3, uncounterable=True)


def _ayula(g, q, p):          # another Bear enters: +2 counters on a Bear, or a Bear fights
    if p is q or not g.is_type(p, 'Bear'):
        return
    from decks.beorn.plan import ayula_choice
    ayula_choice(g, q, p)
card('Ayula, Queen Among Bears', '1G', 'C', pt=(2, 2), sub={'Bear'}, threat=5, role='bear', val=4,
     legendary=True, on_enter=_ayula)


def _little(g, p):            # untap another creature; if it's a Bear, +1/+1 counter on it
    cs = [q for q in g.creatures() if q is not p]
    if not cs:
        return
    bs = [q for q in cs if g.is_type(q, 'Bear')]
    if bs:
        t = max(bs, key=lambda q: (g.power(q), q.uid))
        t.plus += 1; g.annihilate(t)
    dorks = [q for q in cs if q.tapped and q.d['role'] == 'dork']
    if dorks:
        d = dorks[0]; d.tapped = False
        f = d.d.get('mana_fn'); m = f(g, d) if f else d.d.get('mana', '')
        g.pool += list(m)
card('Little Bear', '2G', 'C', pt=(3, 2), kw={'flash'}, sub={'Bear'}, threat=2, role='bear', val=3, etb=_little)


def _mimic_plus(g, q, p):     # other Bears you control enter with an extra +1/+1 counter
    return 1 if p is not q and g.is_type(p, 'Bear') else 0
card('Metallic Mimic', '2', 'C', pt=(2, 1), sub={'Shapeshifter', 'Bear'}, colors=set(), threat=3, role='lord',
     val=3, enter_plus=_mimic_plus)


def _automaton(g, q, p):      # chosen type Bear: other Bears +1/+1
    if p is not q and g.is_creature(p) and g.is_type(p, 'Bear'):
        return (1, 1)
    return (0, 0)
card('Adaptive Automaton', '3', 'C', pt=(2, 2), sub={'Construct', 'Bear'}, colors=set(), threat=4, role='lord',
     val=3.5, buff=_automaton)

card('Chomping Changeling', '2G', 'C', pt=(1, 2), kw={'changeling'}, sub={'Shapeshifter'}, threat=1,
     role='bear', val=1.5)
card('Masked Vandal', '1G', 'C', pt=(1, 3), kw={'changeling'}, sub={'Shapeshifter'}, threat=1, role='bear', val=1.5)
card('Realmwalker', '2G', 'C', pt=(2, 3), kw={'changeling'}, sub={'Shapeshifter'}, threat=4, role='draw', val=3.5)


def _mother_bear(g, x=0, **kw):
    g.token('Bear Token', 2)
card('Mother Bear', '1G', 'C', pt=(2, 2), sub={'Bear'}, threat=1, role='bear', val=2.5)
card('Bear Token', '0', 'C', pt=(2, 2), kw={'vanilla'}, sub={'Bear'}, colors=G, role='token', val=0.6)
card('Bear 4/4 Token', '0', 'C', pt=(4, 4), kw={'vanilla'}, sub={'Bear'}, colors=G, role='token', val=1.2)
card('Beast Token', '0', 'C', pt=(3, 3), kw={'vanilla'}, sub={'Beast'}, colors=G, role='token', val=0.8)


def _werebear(g, p):
    return (4, 4) if len(g.gy) >= 7 else (1, 1)
card('Werebear', '1G', 'C', pt=(1, 1), sub={'Human', 'Bear', 'Druid'}, threat=2, role='dork', val=3, mana='G',
     pt_fn=_werebear)


def _vastlands(g, p):
    p.data['prepared'] = True
card('Vastlands Scavenger // Bind to Life', '1GG', 'C', pt=(4, 4), kw={'deathtouch'}, sub={'Bear', 'Druid'},
     threat=3, role='bear', val=4, etb=_vastlands)


def _first_year(g, p):
    p.data['prepared'] = True
card('Studious First-Year // Rampant Growth', 'G', 'C', pt=(1, 1), sub={'Bear', 'Wizard'}, threat=1, role='ramp',
     val=2.5, etb=_first_year)

card('Beorn, Reluctant Host // Till and Tend', '4G', 'C', pt=(5, 5), kw={'trample'},
     sub={'Human', 'Bear', 'Shapeshifter'}, threat=4, role='beater', val=4.5, legendary=True)
card('Owlbear', '3GG', 'C', pt=(4, 4), kw={'trample'}, sub={'Bird', 'Bear'}, threat=3, role='beater', val=4,
     etb=lambda g, p: g.draw(1))


def _evercoat(g, p):          # hideaway 3, twice
    keep = []
    for _ in range(2):
        top = [g.lib.pop() for _ in range(min(3, len(g.lib)))]
        if not top:
            break
        best = max(top, key=lambda c: (c in CARDS and not g.is_land(c), CARDS[c]['val'] if c in CARDS else 0))
        top.remove(best); keep.append(best)
        for c in top:
            g.lib.insert(0, c)
    p.data['hidden'] = keep
def _evercoat_dmg(g, q, attacker, i):
    if attacker is q and q.data.get('hidden'):
        from decks.beorn.plan import free_cast
        c = q.data['hidden'].pop(0)
        free_cast(g, c)
card('Evercoat Ursine', '4G', 'C', pt=(6, 5), kw={'trample'}, sub={'Elemental', 'Bear'}, threat=5, role='beater',
     val=5, etb=_evercoat, on_combat_damage=_evercoat_dmg)

card('Gigantic Big Bear', '5GG', 'C', pt=(10, 7), kw={'hexproof', 'haste'}, sub={'Bear'}, threat=6,
     role='beater', val=6, uncounterable=True)


def _lumra_pt(g, p):
    n = len(g.lands)
    return (n, n)
def _lumra(g, p):             # mill 4, return all land cards from graveyard tapped
    g.mill(4)
    ls = [c for c in g.gy if g.is_land(c)]
    for c in ls:
        g.gy.remove(c)
        g.put_land(c, tapped=True)
card('Lumra, Bellow of the Woods', '4GG', 'C', pt=(0, 0), kw={'reach', 'vigilance'}, sub={'Elemental', 'Bear'},
     threat=6, role='beater', val=6, legendary=True, pt_fn=_lumra_pt, etb=_lumra)


def _yao_etb(g, p):
    p.plus += g.flags.pop('x_yao', 0)
card('Rampaging Yao Guai', 'XGGG', 'C', pt=(2, 2), kw={'vigilance', 'trample'}, sub={'Bear', 'Mutant'}, threat=4,
     role='beater', val=4, etb=_yao_etb)


def _ursine_types(g):
    t = set()
    for c in g.gy:
        if g.is_land(c):
            t.add('L')
        elif c in CARDS:
            t |= CARDS[c]['types'] - {'X'}
    return len(t)
card('Ursine Monstrosity', '2G', 'C', pt=(3, 3), kw={'trample'}, sub={'Bear', 'Mutant'}, threat=3, role='beater',
     val=3.5)


def _earth_king(g, p):
    g.token('Bear 4/4 Token')
card('The Earth King', '3G', 'C', pt=(2, 2), sub={'Human', 'Noble', 'Ally'}, threat=5, role='ramp', val=5,
     legendary=True, etb=_earth_king)

card('Ruxa, Patient Professor', '2GG', 'C', pt=(4, 4), sub={'Bear', 'Druid'}, threat=4, role='lord', val=4,
     legendary=True, etb=lambda g, p: g.flags.__setitem__('ruxa', True),
     dies=lambda g, q, ev: g.flags.__setitem__('ruxa', any(x.name == 'Ruxa, Patient Professor' for x in g.perms))
     if ev['perm'] is q else None,
     buff=lambda g, q, p: (1, 1) if g.is_creature(p) and 'vanilla' in p.d['kw'] else (0, 0))


def _goreclaw_reduce(g, q, d):
    return 2 if 'C' in d['types'] and d['pt'] and d['pt'][0] >= 4 else 0
card('Goreclaw, Terror of Qal Sisma', '3G', 'C', pt=(4, 3), sub={'Bear'}, threat=5, role='lord', val=5,
     legendary=True, reduce=_goreclaw_reduce)


def _radagast_reduce(g, q, d):
    return 2 if 'C' in d['types'] and g.flags.get('first_creature') != (g.round, g.my_active) else 0
card('Radagast of Rhosgobel', '2GG', 'C', pt=(2, 5), sub={'Avatar', 'Wizard'}, threat=4, role='ramp', val=4,
     legendary=True, reduce=_radagast_reduce)

card('Craterhoof Behemoth', '5GGG', 'C', pt=(5, 5), kw={'haste'}, sub={'Beast'}, threat=6, role='finisher',
     val=7, etb=lambda g, p: _pump_all(g, len(g.creatures()), trample=True))


def _pump_all(g, x, trample=False):
    for q in g.creatures():
        q.tp += x; q.tt += x
        if trample:
            q.tkw.add('trample')

# ----------------------------------------------------------------- draw and value engines
def _whisperer(g, q, name):
    if 'C' in CARDS[name]['types']:
        g.draw(1)
card('Beast Whisperer', '2GG', 'C', pt=(2, 3), sub={'Elf', 'Druid'}, threat=5, role='draw', val=4.5,
     on_cast=_whisperer)


def _bond(g, q, p):
    if g.is_creature(p) and g.power(p) >= 3:
        g.draw(1)
card('Elemental Bond', '2G', 'E', threat=4, role='draw', val=4, on_enter=_bond)


def _uprising_enter(g, q, p):
    if p is not q and g.is_creature(p) and g.power(p) >= 4:
        g.draw(1)
def _uprising_etb(g, p):
    p.data['up'] = True
    if any(g.power(c) >= 4 for c in g.creatures()):
        g.draw(1)
card('Garruk\'s Uprising', '2G', 'E', threat=4, role='draw', val=4.5, on_enter=_uprising_enter, etb=_uprising_etb)


def _sylvan(g, q):
    if g.life >= 32:
        g.draw(1); g.lose_life(4)
card('Sylvan Library', '1G', 'E', threat=4, role='draw', val=3, on_draw_step=_sylvan)


def _dancing_cast(g, q, name):
    d = CARDS[name]
    if 'C' in d['types']:
        cs = g.creatures()
        if cs:
            from decks.beorn.plan import best_counter_target
            t = best_counter_target(g)
            if t:
                t.plus += d['mv'] + (g.flags.get('x_last', 0)); g.annihilate(t)
def _dancing_land(g, q):
    g.token('Bear Token')
card('Dancing from Dark to Dawn', '3GG', 'E', threat=6, role='engine', val=5, on_cast=_dancing_cast,
     on_landfall=_dancing_land)


def _hospitality_land(g, q):
    from decks.beorn.plan import best_counter_target
    t = best_counter_target(g)
    if t:
        t.plus += 1; g.annihilate(t)
def _hosp_pt(g, p):
    n = len(g.lands)
    return (n, n)
card("Beorn's Hospitality", '1G', 'E', threat=3, role='engine', val=3, on_landfall=_hospitality_land)
card("Beorn's Hospitality (Bear)", '1G', 'C', pt=(0, 0), sub={'Bear'}, threat=5, role='beater', val=5,
     on_landfall=_hospitality_land, pt_fn=_hosp_pt)


def _unnatural(g, q):
    for c in g.creatures():
        p = g.power(c); t = g.tough(c)
        c.tp += max(0, p); c.tt += max(0, t)
card('Unnatural Growth', '1GGGG', 'E', threat=7, role='finisher', val=6, on_opp_combat=_unnatural)
CARDS['Unnatural Growth']['my_combat'] = _unnatural

# ----------------------------------------------------------------- mana
card('Birds of Paradise', 'G', 'C', pt=(0, 1), kw={'flying'}, sub={'Bird'}, threat=2, role='dork', val=3, mana='G')
card('Llanowar Elves', 'G', 'C', pt=(1, 1), sub={'Elf', 'Druid'}, threat=2, role='dork', val=3, mana='G')
card('Elvish Mystic', 'G', 'C', pt=(1, 1), sub={'Elf', 'Druid'}, threat=2, role='dork', val=3, mana='G')
card('Fyndhorn Elves', 'G', 'C', pt=(1, 1), sub={'Elf', 'Druid'}, threat=2, role='dork', val=3, mana='G')
card('Delighted Halfling', 'G', 'C', pt=(1, 2), sub={'Halfling', 'Citizen'}, threat=2, role='dork', val=3, mana='G')


def _fanatic(g, p):
    return 'GGGG' if any(g.power(c) >= 4 for c in g.creatures()) else 'G'
card('Fanatic of Rhonas', '1G', 'C', pt=(1, 4), sub={'Snake', 'Druid'}, threat=3, role='dork', val=3.5,
     mana_fn=_fanatic)
card('Sol Ring', '1', 'A', colors=set(), threat=2, role='rock', val=3, mana='CC')
card('Arcane Signet', '2', 'A', colors=set(), threat=1, role='rock', val=2, mana='G')
card('Lightning Greaves', '2', 'A', colors=set(), threat=1, role='equip', val=2)


def _lore(g, x=0, **kw):
    g.fetch_basic(tapped=False)
card("Nature's Lore", '1G', 'S', role='ramp', val=3, spell=_lore)
card('Three Visits', '1G', 'S', role='ramp', val=3, spell=_lore)
card('Rampant Growth', '1G', 'S', role='ramp', val=2.5, spell=lambda g, x=0, **kw: g.fetch_basic(tapped=True))


def _gsz(g, x=0, **kw):
    from decks.beorn.plan import gsz_pick
    c = gsz_pick(g, x)
    if c:
        g.lib.remove(c); g.rng.shuffle(g.lib)
        g.enter(c)
    g.lib.insert(g.rng.randrange(len(g.lib) + 1), "Green Sun's Zenith")   # shuffled back in
card("Green Sun's Zenith", 'XG', 'S', role='tutor', val=5, spell=_gsz, no_gy=True)


def _natural_order(g, x=0, sac=None, **kw):
    from decks.beorn.plan import gsz_pick
    if sac is not None and sac in g.perms:
        g.sac(sac)
    c = gsz_pick(g, 99)
    if c:
        g.lib.remove(c); g.rng.shuffle(g.lib)
        g.enter(c)
card('Natural Order', '2GG', 'S', role='tutor', val=6, spell=_natural_order, game_changer=True)

# ----------------------------------------------------------------- pump, draw spells, finishers
def _stampede(g, x=0, **kw):
    _pump_all(g, greatest_power(g), trample=True)
card('Overwhelming Stampede', '3GG', 'S', role='finisher', val=5, spell=_stampede)


def _wildspeaker(g, x=0, mode='draw', **kw):
    if mode == 'pump':
        for q in g.creatures():
            if 'Human' not in q.d['sub']:
                q.tp += 3; q.tt += 3
    else:
        g.draw(max((g.power(p) for p in g.creatures() if 'Human' not in p.d['sub']), default=0))
card('Return of the Wildspeaker', '4G', 'I', role='draw', val=4, spell=_wildspeaker)


def _rishkar(g, x=0, **kw):
    g.draw(greatest_power(g))
    from decks.beorn.plan import rishkar_free
    rishkar_free(g)
card("Rishkar's Expertise", '4GG', 'S', role='draw', val=5, spell=_rishkar)


def _trash(g, x=0, target=None, **kw):       # all three modes: +2 counters, trample, draw-2 on damage
    if target is not None and target in g.perms:
        target.plus += 2; g.annihilate(target)
        target.tkw |= {'trample', 'trash_draw'}
def _trash_dmg(g, q, attacker, i):
    pass
card('Trash the Town', 'G', 'I', role='pump', val=2.5, spell=_trash)


def _epic(g, x=0, target=None, **kw):
    if target is not None and target in g.perms:
        target.tp += g.power(target); target.tt += g.tough(target)
card('Epic Fight', '2G', 'S', role='pump', val=2, spell=_epic)


def _tyvar(g, x=0, target=None, **kw):
    if target is not None and target in g.perms:
        target.tp += x; target.tt += x
        target.tkw |= {'hexproof', 'indestructible'}
card("Tyvar's Stand", 'XG', 'I', role='protect', val=2.5, spell=_tyvar)

# fights and removal
def _fight(g, mine, i, c, bonus=0):
    if mine not in g.perms or c not in g.opps[i].cr:
        return
    mine.tp += bonus; mine.tt += bonus
    c.dmg += max(0, g.power(mine))
    if 'deathtouch' in g.kws(mine) and g.power(mine) > 0:
        c.dt_hit = True
    mine.dmg += max(0, g.opower(c))
    if c.dt and g.opower(c) > 0:
        mine.dt_hit = True
    g.sba()


def _punch(g, x=0, pick=None, **kw):
    if pick:
        mine, i, c = pick
        fer = any(g.power(q) >= 4 for q in g.creatures())
        _fight(g, mine, i, c, 2 if fer else 0)
card('Savage Punch', '1G', 'S', role='removal', val=2, spell=_punch)


def _ram(g, x=0, pick=None, **kw):
    if pick:
        mine, i, c = pick
        pw = max(0, g.power(mine))
        need = max(0, g.otough(c) - c.dmg)
        c.dmg += pw
        if 'deathtouch' in g.kws(mine):
            c.dt_hit = True; need = 1
        if 'trample' in g.kws(mine) and pw > need:
            g.drain(i, pw - need, 'Ram Through')
        g.sba()
card('Ram Through', '1G', 'I', role='removal', val=2.5, spell=_ram)


def _beast_within(g, x=0, pick=None, **kw):
    if pick:
        i, c = pick
        g.opp_kill(i, [c])
        from engine.core import OC
        g.opps[i].cr.append(OC(3, 3, tok=True))
card('Beast Within', '2G', 'I', role='removal', val=2, spell=_beast_within)

# no modelled target (opponents' artifacts/enchantments are abstract)
card('Krosan Grip', '2G', 'I', role='dead', val=0.5)
card('Force of Vigor', '2GG', 'I', role='dead', val=0.5)

# protection
card('Heroic Intervention', '1G', 'I', role='protect', val=3)
card("Tamiyo's Safekeeping", 'G', 'I', role='protect', val=2)
card('Blinding Fog', '2G', 'I', role='protect', val=2)
card('Veil of Summer', 'G', 'I', role='protect', val=2)

# ----------------------------------------------------------------- lands
land('Forest', 'G', swamp=False)
LAND_EXTRA = dict(forest=True)
land('Boseiju, Who Endures', 'G')
land('Castle Garenbrig', 'G', etb='castle_forest')
land('Mosswort Bridge', 'G', etb='tapped', hideaway=4)
land('Path of Ancestry', 'G', etb='tapped')
land("Rogue's Passage", 'C')
land('Three Tree City', 'C')

# ----------------------------------------------------------------- salt
REAL = {'Sol Ring': 1.5939, 'Arcane Signet': 0.4, 'Lightning Greaves': 0.5296}
SALT_TODO = []
for n, d in list(CARDS.items()):
    if d.get('_deck') is None and n in REAL:
        d['salt'] = REAL[n]
for n in list(CARDS):
    d = CARDS[n]
    if d['role'] == 'token' or n == 'BLANK':
        continue
    if d['salt'] is None:
        d['salt'] = 1.5 if n == BEORN else 0.5
        SALT_TODO.append(n)

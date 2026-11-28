"""Yawgmoth, Thran Physician: card definitions.

Each card is data (cost, types, P/T, keywords, salt, threat to opponents, value to
us) plus hooks the engine calls. Oracle text is paraphrased in comments.
Salt: values marked REAL are EDHREC salt scores already used for the Nekusar
model; the rest are placeholders until real scores are filled in (see SALT_TODO).
"""
from engine.core import card, land, CARDS

Y = 'Yawgmoth, Thran Physician'
B = {'B'}


def each_opp_drain(src, n=1, gain=True):
    def h(g, q, ev):
        tot = g.drain_each(n, src)
        if gain:
            g.gain(tot)
    return h


# ----------------------------------------------------------------- commander
# Protection from Humans. Pay 1 life, sac another creature: -1/-1 counter on up to one
# target creature and draw a card. {B}{B}, discard a card: proliferate.
card(Y, '2BB', 'C', pt=(2, 4), sub={'Human', 'Cleric'}, threat=10, role='commander', val=10, key=True)

# ----------------------------------------------------------------- drain payoffs
def _ba(g, q, ev):           # Blood Artist / Falkenrath Noble: any creature dies
    g.drain_target(1, q.name); g.gain(1)
card('Blood Artist', '1B', 'C', pt=(0, 1), sub={'Vampire'}, threat=5, role='payoff', val=5, dies=_ba)
card('Falkenrath Noble', '3B', 'C', pt=(2, 2), kw={'flying'}, sub={'Vampire'}, threat=5, role='payoff', val=5, dies=_ba)


def _zula(g, q, ev):         # it or another creature you control dies: each opp loses 1, gain
    if ev['mine']:
        t = g.drain_each(1, q.name); g.gain(t)
card('Zulaport Cutthroat', '1B', 'C', pt=(1, 1), sub={'Human'}, threat=5, role='payoff', val=5, dies=_zula)


def _vamp(g, q, ev):         # another creature you control dies
    if ev['mine'] and ev['perm'] is not q:
        g.drain_each(1, q.name); g.gain(1)
card('Vindictive Vampire', '3B', 'C', pt=(2, 3), sub={'Vampire'}, threat=5, role='payoff', val=5, dies=_vamp)


def _bastion(g, q, ev):
    if ev['mine']:
        t = g.drain_each(1, q.name); g.gain(t)
card('Bastion of Remembrance', '2B', 'E', threat=4, role='payoff', val=4,
     etb=lambda g, p: g.token('Human Soldier Token'), dies=_bastion)
card('Human Soldier Token', '0', 'C', pt=(1, 1), sub={'Human'}, colors={'W'}, role='token', val=0.2)


def _konrad(g, q, ev):       # another creature dies (any): 1 damage to each opponent
    if ev['perm'] is not q:
        g.drain_each(1, q.name)
def _konrad_disc(g, q, cards):
    for c in cards:
        if c in CARDS and 'C' in CARDS[c]['types']:
            g.drain_each(1, q.name)
def _konrad_left(g, q, name):
    if name in CARDS and 'C' in CARDS[name]['types']:
        g.drain_each(1, q.name)
card('Syr Konrad, the Grim', '3BB', 'C', pt=(5, 4), sub={'Human', 'Knight'}, threat=5, role='payoff', val=5,
     dies=_konrad, on_discard=_konrad_disc, on_left_gy=_konrad_left)


def _kokusho(g, q, ev):      # when Kokusho dies: each opp loses 5, you gain that much
    if ev['perm'] is q:
        t = g.drain_each(5, q.name); g.gain(t)
card('Kokusho, the Evening Star', '4BB', 'C', pt=(5, 5), kw={'flying'}, sub={'Dragon', 'Spirit'},
     threat=6, role='payoff', val=6, dies=_kokusho)


def _gary(g, p):             # ETB: each opp loses X = devotion to black
    dev = sum(CARDS[q.name]['pips'].count('B') for q in g.perms if not q.token)
    t = g.drain_each(dev, p.name); g.gain(t)
card('Gray Merchant of Asphodel', '3BB', 'C', pt=(2, 4), sub={'Zombie'}, threat=4, role='payoff', val=4, etb=_gary)


def _meathook_etb(g, p):
    x = g.flags.pop('x_meathook', 0)
    if x:
        for q in g.creatures():
            q.tp -= x; q.tt -= x
        for i, c in g.opp_creatures():
            c.tp -= x; c.tt -= x
        g.sba()
def _meathook(g, q, ev):     # yours dies: each opp loses 1; theirs dies: you gain 1
    if ev['mine']:
        g.drain_each(1, q.name)
    else:
        g.gain(1)
card('The Meathook Massacre', 'XBB', 'E', threat=7, role='payoff', val=6, etb=_meathook_etb, dies=_meathook,
     legendary=True)


def _wurm_etb(g, p):         # creatures opponents control get -2/-2 until end of turn
    for i, c in g.opp_creatures():
        c.tp -= 2; c.tt -= 2
    g.sba()
def _wurm(g, q, ev):         # whenever a creature an opponent controls dies, that player loses 2
    if not ev['mine']:
        g.drain(ev['opp'], 2, q.name)
card('Massacre Wurm', '3BBB', 'C', pt=(6, 5), sub={'Phyrexian', 'Wurm'}, threat=7, role='payoff', val=6,
     etb=_wurm_etb, dies=_wurm)


def _ayara_enter(g, q, newp):   # Ayara or another black creature enters: each opp loses 1, gain 1
    if 'C' in newp.d['types'] and 'B' in newp.d['colors']:
        t = g.drain_each(1, q.name); g.gain(t)
card('Ayara, First of Locthwain', 'BBB', 'C', pt=(2, 3), sub={'Elf', 'Noble'}, threat=5, role='payoff', val=5,
     on_enter=_ayara_enter)


# ----------------------------------------------------------------- sac outlets / engines
card('Viscera Seer', 'B', 'C', pt=(1, 1), sub={'Vampire', 'Wizard'}, threat=3, role='outlet', val=3)


def _grave_pact(g, q, ev):   # creature you control dies: each other player sacrifices a creature
    if ev['mine']:
        for i in g.living():
            g.opp_sacrifice(i, 1)
card('Grave Pact', '1BBB', 'E', threat=8, role='engine', val=6, dies=_grave_pact, key=True)
card('Dictate of Erebos', '3BB', 'E', kw={'flash'}, threat=8, role='engine', val=6, dies=_grave_pact, key=True)


def _reaper(g, q, ev):       # nontoken creature you control dies: 1 damage to you, draw
    if ev['mine'] and not ev['token']:
        g.lose_life(1); g.draw(1)
card('Midnight Reaper', '2B', 'C', pt=(3, 2), sub={'Zombie', 'Knight'}, threat=4, role='draw', val=4, dies=_reaper)


def _plunder(g, q, ev):      # another creature you control dies: create a Treasure
    if ev['mine'] and ev['perm'] is not q:
        g.token('Treasure')
card('Pitiless Plunderer', '3B', 'C', pt=(1, 4), sub={'Human', 'Pirate'}, threat=4, role='ramp', val=4, dies=_plunder)


def _pawn(g, q, ev):         # it or another nontoken creature you control dies: create a 0/1 Spawn
    if ev['mine'] and not ev['token']:
        g.token('Eldrazi Spawn')
card('Pawn of Ulamog', '1BB', 'C', pt=(2, 1), sub={'Vampire', 'Shaman'}, threat=3, role='fodder', val=2, dies=_pawn)


def _thrall(g, q, ev):
    if ev['perm'] is q:
        g.token('Eldrazi Scion')
card('Carrier Thrall', '1B', 'C', pt=(2, 1), sub={'Vampire'}, threat=1, role='fodder', val=1.2, dies=_thrall)


def _clamp_buff(g, q, p):
    return (1, -1) if q.equip == p.uid else (0, 0)
def _clamp(g, q, ev):
    if 'Skullclamp' in ev.get('equipped', ()) and q.name == 'Skullclamp':
        g.draw(2)
card('Skullclamp', '1', 'A', colors=set(), threat=6, role='draw', val=6, buff=_clamp_buff, dies=_clamp)


def _lili_dies(g, q, ev):    # a creature you control dies: draw a card
    if ev['mine']:
        g.draw(1)
card('Liliana, Dreadhorde General', '4BB', 'P', loyalty=6, threat=8, role='draw', val=7, dies=_lili_dies, key=True)


def _gix(g, q, attacker, i):  # a creature deals combat damage to an opponent: pay 1 life, draw
    if g.life > 10:
        g.lose_life(1); g.draw(1)
card('Gix, Yawgmoth Praetor', '1BBB', 'C', pt=(3, 3), sub={'Human', 'Cleric'}, threat=6, role='draw', val=5,
     on_combat_damage=_gix)

card('Black Market Connections', '2B', 'E', threat=4, role='draw', val=5)


def _arena(g, q):
    g.draw(1); g.lose_life(1)
card('Phyrexian Arena', '1BB', 'E', threat=4, role='draw', val=5, on_upkeep=_arena)


def _bearer(g, p):           # flash; ETB draw X, X = creatures that died under your control this turn
    g.draw(g.died_mine_turn)
card("Liliana's Standard Bearer", '2B', 'C', pt=(3, 1), kw={'flash'}, sub={'Human', 'Knight'}, threat=2,
     role='draw', val=2, etb=_bearer)


def _greeter(g, q, ev):      # another creature dies: you may gain 1 life
    if ev['perm'] is not q:
        g.gain(1)
card('Deathgreeter', 'B', 'C', pt=(1, 1), sub={'Human', 'Shaman'}, threat=2, role='payoff', val=2, dies=_greeter)


def _ghast_cast(g, q, name):  # extort: may pay {B} when you cast a spell: each opp loses 1, gain total
    if g.my_active and 'B' in g.pool and len(g.pool) > 2:
        g.pool.remove('B')
        t = g.drain_each(1, 'Crypt Ghast (extort)'); g.gain(t)
card('Crypt Ghast', '3B', 'C', pt=(2, 2), sub={'Spirit'}, threat=5, role='ramp', val=4, on_cast=_ghast_cast)


def _kalitas_buff(g, q, p):
    return (0, 0)
card('Kalitas, Traitor of Ghet', '2BB', 'C', pt=(3, 4), kw={'lifelink'}, sub={'Vampire', 'Warrior'},
     threat=6, role='engine', val=5)


def _nest(g, q, n):          # whenever you put -1/-1 counters on a creature, create that many 1/1 Insects
    g.token('Insect Token', n)
card('Nest of Scarabs', '2B', 'E', threat=5, role='engine', val=4, on_counters=_nest)
card('Insect Token', '0', 'C', pt=(1, 1), sub={'Insect'}, colors=B, role='token', val=0.15)


def _mound(g, q, ev):        # nontoken creature you control dies: create a 1/1 Pest
    if ev['mine'] and not ev['token']:
        g.token('Pest Token')
def _pest(g, q, ev):
    if ev['perm'] is q:
        g.gain(1)
card('Blight Mound', '2B', 'C', pt=(2, 1), sub={'Pest'}, threat=3, role='fodder', val=3, dies=_mound)
card('Pest Token', '0', 'C', pt=(1, 1), sub={'Pest'}, colors={'B', 'G'}, role='token', val=0.15, dies=_pest)


def _witch_etb(g, p):        # ETB: a 1/1 Rat for each opponent
    g.token('Rat Token', len(g.living()))
card('Chittering Witch', '3B', 'C', pt=(2, 2), sub={'Human', 'Warlock'}, threat=2, role='fodder', val=2.5,
     etb=_witch_etb)
card('Rat Token', '0', 'C', pt=(1, 1), sub={'Rat'}, colors=B, role='token', val=0.2)


def _ophio(g, q):            # each upkeep: if you control no Snakes, create a 1/1 deathtouch Snake
    if not g.has('Snake Token'):
        g.token('Snake Token')
card('Ophiomancer', '2B', 'C', pt=(2, 2), sub={'Human', 'Shaman'}, threat=3, role='fodder', val=3,
     on_any_upkeep=_ophio)
card('Snake Token', '0', 'C', pt=(1, 1), kw={'deathtouch'}, sub={'Snake'}, colors=B, role='token', val=0.25)


def _bb(g, q):               # upkeep: lose 1 life, create a 1/1 flying Faerie Rogue
    g.lose_life(1); g.token('Faerie Token')
card('Bitterblossom', '1B', 'E', threat=4, role='fodder', val=4, on_upkeep=_bb)
card('Faerie Token', '0', 'C', pt=(1, 1), kw={'flying'}, sub={'Faerie', 'Rogue'}, colors=B, role='token', val=0.3)

card('Shapeshifter Token', '0', 'C', pt=(3, 2), sub={'Shapeshifter', 'Vampire', 'Zombie', 'Human', 'Rat'},
     colors=set(), role='token', val=0.6)

# ----------------------------------------------------------------- recursive / undying fodder
card('Butcher Ghoul', '1B', 'C', pt=(1, 1), kw={'undying'}, sub={'Zombie'}, threat=2, role='fodder', val=2)
card('Evernight Shade', '3B', 'C', pt=(1, 1), kw={'undying'}, sub={'Shade'}, threat=2, role='fodder', val=2)


def _messenger(g, p):        # enters tapped; ETB target opponent loses 2
    L = g.living()
    if L:
        g.drain(min(L, key=lambda j: g.opps[j].life), 2, p.name)
card("Geralf's Messenger", 'BBB', 'C', pt=(3, 2), kw={'undying', 'etb_tapped'}, sub={'Zombie'}, threat=4,
     role='fodder', val=3, etb=_messenger)


def _traitor_gy(g, name, perm):   # another creature put into your gy from battlefield: may pay B, return
    if perm.name == name or name not in g.gy:
        return
    if 'B' in g.pool and (g.my_active or len(g.pool) >= 1):
        g.pool.remove('B')
        g.from_gy(name)
card('Nether Traitor', 'BB', 'C', pt=(1, 1), kw={'haste', 'shadow'}, sub={'Spirit'}, threat=2, role='fodder',
     val=1.5, gy_creature_to_gy=_traitor_gy)


def _ghast_land(g, name):         # landfall: return Bloodghast from graveyard to battlefield
    if name in g.gy:
        g.from_gy(name)
card('Bloodghast', 'BB', 'C', pt=(2, 1), kw={'cant_block'}, sub={'Vampire', 'Spirit'}, threat=2, role='fodder',
     val=1.5, gy_landfall=_ghast_land)
card('Reassembling Skeleton', '1B', 'C', pt=(1, 1), sub={'Skeleton', 'Warrior'}, threat=1, role='fodder', val=1.2)
card('Phyrexian Reclamation', 'B', 'E', threat=3, role='recursion', val=3)

# ----------------------------------------------------------------- creatures with ETB removal / beaters
def _best_opp(g, filt=None):
    cs = [(i, c) for i, c in g.opp_creatures() if filt is None or filt(c)]
    if not cs:
        return None
    return max(cs, key=lambda ic: g.opower(ic[1]) + 2 * ic[1].fly + g.otough(ic[1]) * 0.3)


def _destroy_best(g, filt=None):
    t = _best_opp(g, filt)
    if t:
        g.opp_kill(t[0], [t[1]])
        return True
    return False

card('Ravenous Chupacabra', '2BB', 'C', pt=(2, 2), sub={'Horror'}, threat=2, role='removal', val=2,
     etb=lambda g, p: _destroy_best(g))


def _shriek(g, p):
    _destroy_best(g, lambda c: (c.p + c.t) % 5 != 0)    # ~80% of opposing creatures count as nonblack nonartifact
    if g.flags.pop('evoke', False):
        g.sac(p)
card('Shriekmaw', '4B', 'C', pt=(3, 2), kw={'fear'}, sub={'Elemental'}, threat=2, role='removal', val=2, etb=_shriek)


def _maha_etb(g, p):
    g.flags['maha'] = True
def _maha_dies(g, q, ev):
    if ev['perm'] is q:
        g.flags['maha'] = False
        g.sba()
card('Maha, Its Feathers Night', '3BB', 'C', pt=(6, 5), kw={'flying', 'trample'}, sub={'Elemental', 'Bird'},
     threat=7, role='payoff', val=6, etb=_maha_etb, dies=_maha_dies)
card('Dauthi Voidwalker', 'BB', 'C', pt=(3, 2), kw={'shadow'}, sub={'Dauthi', 'Minion'}, threat=4, role='beater', val=3)

# ----------------------------------------------------------------- spells
def _destroy_spell(life=0):
    def h(g, x=0, **kw):
        t = _best_opp(g)
        if t:
            if life:
                g.lose_life(life)
            g.opp_kill(t[0], [t[1]])
    return h

card('Infernal Grasp', '1B', 'I', threat=0, role='removal', val=2, spell=_destroy_spell(2))
card('Bitter Triumph', 'B', 'I', threat=0, role='removal', val=2, spell=_destroy_spell(3))
card('Feed the Swarm', '1B', 'S', threat=0, role='removal', val=2, spell=_destroy_spell(3))


def _rollick(g, x=0, **kw):  # exile target creature (no death trigger)
    t = _best_opp(g)
    if t:
        g.opps[t[0]].cr.remove(t[1])
card('Deadly Rollick', '3B', 'I', threat=0, role='removal', val=2, spell=_rollick)


def _slip(g, x=0, **kw):
    t = _best_opp(g)
    if t:
        n = 13 if g.died_mine_turn or g.flags.get('opp_died_turn') else 1
        t[1].tt -= n; t[1].tp -= n
        g.sba()
card('Tragic Slip', 'B', 'I', threat=0, role='removal', val=1.5, spell=_slip)


def _damnation(g, x=0, **kw):
    g.wipe_all()
card('Damnation', '2BB', 'S', threat=0, role='wipe', val=2, spell=_damnation)


def _deluge(g, x=0, life=0, **kw):   # pay X life: all creatures get -X/-X
    x = life
    g.lose_life(x)
    for q in g.creatures():
        q.tp -= x; q.tt -= x
    for i, c in g.opp_creatures():
        c.tp -= x; c.tt -= x
    g.sba()
card('Toxic Deluge', '2B', 'S', threat=0, role='wipe', val=2, spell=_deluge)


def _whisper(g, x=0, **kw):
    g.draw(2); g.lose_life(2)
card("Night's Whisper", '1B', 'S', threat=0, role='draw', val=2, spell=_whisper)


def _rites(g, x=0, sac=None, **kw):
    if sac is not None and sac in g.perms:
        g.sac(sac)
        g.draw(2)
card('Village Rites', 'B', 'I', threat=0, role='draw', val=2, spell=_rites)


def _undying_evil(g, x=0, target=None, **kw):
    if target is not None and target in g.perms:
        target.tkw.add('undying')
card('Undying Evil', 'B', 'I', threat=0, role='protect', val=2, spell=_undying_evil)


def _reanimate(g, x=0, **kw):
    best = best_gy_creature(g)
    if best:
        g.from_gy(best)
card('Animate Dead', '1B', 'E', threat=0, role='recursion', val=3)   # handled as a spell below
card('Necromancy', '2B', 'E', threat=0, role='recursion', val=3)
CARDS['Animate Dead']['types'] = {'S'}; CARDS['Animate Dead']['spell'] = _reanimate
CARDS['Necromancy']['types'] = {'S'}; CARDS['Necromancy']['spell'] = _reanimate


def best_gy_creature(g, max_mv=99):
    cs = [c for c in sorted(set(g.gy)) if c in CARDS and 'C' in CARDS[c]['types'] and CARDS[c]['mv'] <= max_mv
          and c != 'Treacherous Pit-Dweller']   # would go straight to an opponent
    if not cs:
        return None
    return max(cs, key=lambda c: CARDS[c]['val'] + (1.5 if CARDS[c].get('etb') else 0))


def _agadeem(g, x=0, **kw):  # return creature cards with different mana values X or less
    taken = set()
    cs = sorted([c for c in sorted(set(g.gy)) if c in CARDS and 'C' in CARDS[c]['types'] and CARDS[c]['mv'] <= x
                 and c != 'Treacherous Pit-Dweller'],
                key=lambda c: -CARDS[c]['val'])
    for c in cs:
        if CARDS[c]['mv'] not in taken:
            taken.add(CARDS[c]['mv'])
            g.from_gy(c)
card("Agadeem's Awakening // Agadeem, the Undercrypt", 'XBBB', 'S', threat=0, role='recursion', val=3,
     spell=_agadeem)

card('Dark Ritual', 'B', 'I', threat=0, role='ritual', val=1)

# ----------------------------------------------------------------- mana and equipment
card('Sol Ring', '1', 'A', colors=set(), threat=2, role='rock', val=3, mana='CC')
card('Arcane Signet', '2', 'A', colors=set(), threat=1, role='rock', val=2, mana='B')
card('Fellwar Stone', '2', 'A', colors=set(), threat=1, role='rock', val=2, mana='B')
card('Mind Stone', '2', 'A', colors=set(), threat=1, role='rock', val=2, mana='C')
card('Charcoal Diamond', '2', 'A', kw={'etb_tapped'}, colors=set(), threat=1, role='rock', val=2, mana='B')
card('Jet Medallion', '2', 'A', colors=set(), threat=1, role='rock', val=2,
     reduce=lambda g, q, d: 1 if 'B' in d['colors'] and d['g'] > 0 else 0)
card('Lightning Greaves', '2', 'A', colors=set(), threat=1, role='equip', val=2)

# ----------------------------------------------------------------- lands
land('Swamp', 'B', swamp=True)
land('Takenuma, Abandoned Mire', 'B')
land('Castle Locthwain', 'B', etb='castle')
land('Bojuka Bog', 'B', etb='tapped')
land('Blast Zone', 'C')
land('War Room', 'C')
land('Cabal Coffers', 'C', prio=-2)
land("Agadeem's Awakening // Agadeem, the Undercrypt", 'B', etb='mdfc', prio=-3)


# ----------------------------------------------------------------- candidates (bought 28 Nov; tested as swaps)
MIK = 'Mikaeus, the Unhallowed'
PIT = 'Treacherous Pit-Dweller'
def _non_human_other(g, q, p):
    return p is not q and 'C' in p.d['types'] and not g.is_type(p, 'Human')
# Other non-Human creatures you control get +1/+1 and have undying.
card(MIK, '3BB', 'C', pt=(5, 5), sub={'Zombie', 'Cleric'}, threat=8, role='engine', val=6, key=True,
     buff=lambda g, q, p: (1, 1) if _non_human_other(g, q, p) else (0, 0),
     grant=lambda g, q, p: {'undying'} if _non_human_other(g, q, p) else set())

# Whenever you cast a creature spell, create X 1/1 Thrulls (X = its mana value). 7+ Thrulls: sacrifice Endrek.
def _endrek(g, q, name):
    d = CARDS.get(name)
    if d and 'C' in d['types'] and q in g.perms:
        g.token('Thrull Token', d['mv'])
        if sum(1 for p in g.creatures() if p.name == 'Thrull Token') >= 7 and q in g.perms:
            g.sac(q)
card('Endrek Sahr, Master Breeder', '4B', 'C', pt=(2, 2), sub={'Human', 'Wizard'}, threat=5, role='fodder', val=3,
     on_cast=_endrek)
card('Thrull Token', '0', 'C', pt=(1, 1), sub={'Thrull'}, colors=B, role='token', val=0.15)

# At the beginning of your end step, if you control no decayed creatures, create a 2/2 decayed Zombie.
def _jadar(g, q):
    if not g.has('Decayed Zombie Token'):
        g.token('Decayed Zombie Token')
card('Jadar, Ghoulcaller of Nephalia', '1B', 'C', pt=(1, 1), sub={'Human', 'Wizard'}, threat=3, role='fodder', val=3,
     on_my_end=_jadar)
card('Decayed Zombie Token', '0', 'C', pt=(2, 2), kw={'cant_block', 'decayed'}, sub={'Zombie'}, colors=B, role='token', val=0.15)

# When this dies, add {C}.
def _moon(g, q, ev):
    if ev['perm'] is q:
        g.pool.append('C')
card('Myr Moonvessel', '1', 'AC', pt=(1, 1), sub={'Myr'}, colors=set(), threat=1, role='fodder', val=1.5, dies=_moon)

card('Sightless Ghoul', '3B', 'C', pt=(2, 2), kw={'undying', 'cant_block'}, sub={'Zombie', 'Soldier'}, threat=2, role='fodder', val=2)

# Undying. When it enters from your graveyard, target opponent gains control of it.
def _pit(g, p):
    if g.flags.get('from_gy') and g.living():
        if hasattr(g.plan, 'pit_response') and g.plan.pit_response(g, p):
            return                       # sacrificed in response to the control-change trigger
        from engine.core import OC
        i = min(g.living(), key=lambda j: (len(g.opps[j].cr), -g.opps[j].life))
        c = OC(g.power(p), g.tough(p)); c.tapped = False
        g.leave(p)
        g.opps[i].cr.append(c)
        g.L('Treacherous Pit-Dweller goes to opponent', i)
card(PIT, 'BB', 'C', pt=(4, 3), kw={'undying'}, sub={'Demon'}, threat=3, role='beater', val=2.5, etb=_pit)

# Search your library for a card, put it into your hand.
def _tutor(g, **kw):
    pick = g.plan.tutor_pick(g) if hasattr(g.plan, 'tutor_pick') else None
    if pick and pick in g.lib:
        g.lib.remove(pick); g.hand.append(pick); g.rng.shuffle(g.lib)
        g.seen.setdefault(pick, g.round)
        g.L('tutor', pick)
card('Diabolic Tutor', '2BB', 'S', threat=0, role='tutor', val=4, spell=_tutor)

# ----------------------------------------------------------------- salt
REAL = {'Sol Ring': 1.5939, 'Arcane Signet': 0.4, 'Fellwar Stone': 0.0, 'Dark Ritual': 0.6474,
        'Damnation': 0.6577, 'Toxic Deluge': 0.813, 'Feed the Swarm': 0.186, 'Infernal Grasp': 0.1981,
        'Lightning Greaves': 0.5296}
# Placeholders (not real scores): cards on EDHREC's top-100 salt list get 1.8, the commander 1.5,
# everything else 0.5. Replace with real values before trusting archenemy results.
EST_HIGH = {'Grave Pact', 'Dictate of Erebos', 'Maha, Its Feathers Night'}
SALT_TODO = []
for n, d in list(CARDS.items()):
    if d['role'] == 'token' or n == 'BLANK':
        continue
    if n in REAL:
        d['salt'] = REAL[n]
    elif d['salt'] is None:
        d['salt'] = 1.8 if n in EST_HIGH else (1.5 if n == Y else 0.5)
        SALT_TODO.append(n)

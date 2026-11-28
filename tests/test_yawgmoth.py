"""Rules checks for the engine with Yawgmoth cards. Run: python3 tests/test_yawgmoth.py"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from engine.core import Game, BASE, OC, Win, Lose
import decks.yawgmoth.cards  # noqa
from decks.yawgmoth import plan
from decks.yawgmoth.cards import Y

FAILS = []


def fresh(mode='goldfish', lib=60):
    P = dict(BASE); P['mode'] = mode
    g = Game(['Swamp'] * 99, Y, P, 1, plan)
    g.hand = []; g.lib = ['Swamp'] * lib; g.perms = []; g.gy = []
    g.round = 5; g.my_active = True
    return g


def check(name, cond):
    print(('PASS ' if cond else 'FAIL ') + name)
    if not cond:
        FAILS.append(name)


# 1. undying returns with a +1/+1 counter, and not a second time
g = fresh()
p = g.enter('Butcher Ghoul')
g.sac(p)
q = g.mine('Butcher Ghoul')
check('undying returns with +1/+1', len(q) == 1 and q[0].plus == 1)
g.sac(q[0])
check('undying does not return twice', not g.has('Butcher Ghoul') and 'Butcher Ghoul' in g.gy)

# 2. +1/+1 and -1/-1 counters annihilate
g = fresh()
p = g.enter('Butcher Ghoul', plus=1)
g.add_minus(p, 1)
check('counters annihilate', p.plus == 0 and p.minus == 0 and p in g.perms)

# 3. Yawgmoth + two undying creatures + Zulaport = table dead
g = fresh()
g.enter(Y); g.enter('Butcher Ghoul'); g.enter('Evernight Shade', plus=1); g.enter('Zulaport Cutthroat')
try:
    plan.yawg_loop(g, 'main')
    won = False
except Win:
    won = True
check('Yawgmoth + 2 undying + Zulaport wins', won)

# 4. Yawgmoth + Nest of Scarabs + Blood Artist grinds an 8/8 to death, an Insect per counter
g = fresh(lib=200)
g.enter(Y); g.enter('Nest of Scarabs'); g.enter('Blood Artist'); g.token('Insect Token')
big = OC(8, 8); g.opps[0].cr.append(big)
try:
    plan.yawg_loop(g, 'main')
except Win:
    pass
lost = sum(40 - o.life for o in g.opps)
check('Yawgmoth + Nest + Blood Artist kills the 8/8 and drains >= 9', big not in g.opps[0].cr and lost >= 9)

# 5. without a drain payoff, an undying loop stops before decking
g = fresh(lib=20)
g.enter(Y); g.enter('Butcher Ghoul'); g.enter('Evernight Shade', plus=1)
plan.yawg_loop(g, 'main')
check('loop with no payoff leaves the library alone', len(g.lib) >= 2)

# 6. Grave Pact makes each opponent sacrifice
g = fresh('flat')
g.enter('Grave Pact'); p = g.enter('Butcher Ghoul')
for o in g.opps:
    o.cr = [OC(3, 3), OC(5, 5)]
g.sac(p)
check('Grave Pact: each opponent sacrifices the smaller creature',
      all(len(o.cr) == 1 and o.cr[0].p == 5 for o in g.opps))

# 7. Massacre Wurm: -2/-2 kills 2-toughness creatures and drains 2 each
g = fresh('flat')
g.opps[0].cr = [OC(2, 2), OC(4, 4)]
g.enter('Massacre Wurm')
check('Massacre Wurm kills x/2 and drains 2', len(g.opps[0].cr) == 1 and g.opps[0].life == 38)

# 8. Gray Merchant counts devotion including itself
g = fresh()
g.enter('Bitterblossom')    # 1 B pip
g.enter('Gray Merchant of Asphodel')   # 2 B pips
check('Gray Merchant drains devotion (3)', all(o.life == 37 for o in g.opps) and g.life == 49)

# 9. Skullclamp on a 1/1 token draws two
g = fresh(); g.pool = ['B']
g.enter('Skullclamp'); g.token('Insect Token')
h = len(g.hand)
plan.skullclamp(g)
check('Skullclamp on a 1-toughness token draws 2', len(g.hand) == h + 2 and not g.has('Insect Token'))

# 10. commander goes to the command zone, tax increases
g = fresh(); g.pool = ['B'] * 4; g.cmd_zone = True
g.cast(Y, zone='cmd')
p = g.mine(Y)[0]
g.destroy(p)
check('commander returns to command zone', g.cmd_zone and Y not in g.gy and g.cost(Y)[0] == 4)

# 11. Kalitas exiles opposing creatures (no death triggers) and makes Zombies
g = fresh('flat')
g.enter('Kalitas, Traitor of Ghet'); g.enter('Blood Artist')
c = OC(3, 3); g.opps[0].cr = [c]
g.opp_kill(0, [c])
check('Kalitas: exile, Zombie, no Blood Artist drain', g.has('Zombie Token') and all(o.life == 40 for o in g.opps))

# 12. blocking: unblocked flier connects, ground creature blocked by a bigger one dies
g = fresh('flat')
k = g.enter('Kokusho, the Evening Star'); k.sick = False
s = g.enter('Butcher Ghoul', plus=1); s.sick = False
g.opps[0].cr = [OC(4, 4)]
for c in g.opps[0].cr:
    c.sick = False
g.my_attack([k, s], 0)
check('flier unblocked, small attacker blocked', g.opps[0].life == 40 - 5 and not any(p.name == 'Butcher Ghoul' and p.plus for p in g.perms))

# 13. Nether Traitor returns when another creature dies, if B is open
g = fresh(); g.gy = ['Nether Traitor']; g.pool = ['B']
g.sac(g.token('Insect Token')[0])
check('Nether Traitor returns for B', g.has('Nether Traitor') and not g.pool)

# 14. Bloodghast returns on landfall
g = fresh(); g.gy = ['Bloodghast']; g.hand = ['Swamp']
g.play_land()
check('Bloodghast returns on landfall', g.has('Bloodghast'))

# ---- candidates (28 Nov)
from decks.yawgmoth.cards import MIK, PIT
# Mikaeus: other non-Humans +1/+1 and undying; Humans and Mikaeus himself don't get it
g = fresh(); m = g.enter(MIK); a = g.enter('Insect Token'); h = g.enter('Zulaport Cutthroat'); r = g.enter('Carrier Thrall')
check('Mikaeus buffs non-Humans only', g.power(a) == 2 and g.power(h) == 1 and g.power(m) == 5)
check('Mikaeus grants undying to non-Humans only', 'undying' in g.kws(r) and 'undying' not in g.kws(h) and 'undying' not in g.kws(m))
g.sac(r)
check('Mikaeus: nontoken non-Human returns with +1/+1', len(g.mine('Carrier Thrall')) == 1 and g.mine('Carrier Thrall')[0].plus == 1)
# Yawgmoth + Mikaeus + two non-Humans + a drain card loops to a win
g = fresh(); g.life = 40
for n in (Y, MIK, 'Carrier Thrall', 'Blight Mound', 'Zulaport Cutthroat'):
    g.enter(n)
try:
    plan.yawg_loop(g, 'main'); won = False
except Win:
    won = True
check('Yawgmoth + Mikaeus + 2 non-Humans + Zulaport kills the table', won)
# Pit-Dweller: undying return goes to an opponent
g = fresh('archenemy'); p = g.enter(PIT); g.sac(p)
check('Pit-Dweller with no outlet returns under an opponent\'s control', not g.mine(PIT) and any(c.p == 5 and c.t == 4 for i, c in g.opp_creatures()))
g = fresh('archenemy'); g.enter(Y); g.enter('Zulaport Cutthroat'); p = g.enter(PIT); before = sum(o.life for o in g.opps); g.sac(p)
check('Pit-Dweller with Yawgmoth: sacrificed in response, never donated', not g.opp_creatures() and PIT in g.gy and sum(o.life for o in g.opps) == before - 6)
g = fresh('archenemy'); g.enter(Y); g.enter('Zulaport Cutthroat'); g.enter('Butcher Ghoul'); p = g.enter(PIT); g.sac(p)
check('Pit-Dweller + Butcher Ghoul with Yawgmoth: reset and loop, never donated', not g.opp_creatures() and all(o.life <= 36 for o in g.opps))
# Endrek: X Thrulls per creature spell, sacrificed at 7+
g = fresh(); g.enter('Endrek Sahr, Master Breeder'); g.pool = ['B'] * 10
g.hand = ['Ravenous Chupacabra', 'Sightless Ghoul']; g.cast('Ravenous Chupacabra')
check('Endrek: 4 Thrulls for a 4-drop', len(g.mine('Thrull Token')) == 4)
g.cast('Sightless Ghoul')
check('Endrek sacrificed at 7+ Thrulls', len(g.mine('Thrull Token')) == 8 and not g.has('Endrek Sahr, Master Breeder'))
# Jadar: one decayed Zombie at a time; it is sacrificed after attacking
g = fresh(); g.enter('Jadar, Ghoulcaller of Nephalia'); g.emit('my_end'); g.emit('my_end')
check('Jadar: one decayed Zombie', len(g.mine('Decayed Zombie Token')) == 1)
z = g.mine('Decayed Zombie Token')[0]; z.sick = False
plan.combat(g)
check('decayed Zombie sacrificed after attacking', not g.mine('Decayed Zombie Token'))
# Myr Moonvessel adds {C} when it dies
g = fresh(); g.pool = []; g.sac(g.enter('Myr Moonvessel'))
check('Myr Moonvessel adds C', g.pool == ['C'])
# Diabolic Tutor finds a card from the library
g = fresh(); g.lib = ['Swamp'] * 20 + ["Geralf's Messenger", 'Tragic Slip']; g.pool = ['B'] * 4; g.hand = ['Diabolic Tutor']
g.cast('Diabolic Tutor')
check('Diabolic Tutor fetches a creature', "Geralf's Messenger" in g.hand)

print('ALL PASS' if not FAILS else f'{len(FAILS)} FAILED')

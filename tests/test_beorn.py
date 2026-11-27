"""Rules checks for the Beorn cards. Run: python3 tests/test_beorn.py"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from engine.core import Game, BASE, OC, Win
import decks.beorn.cards  # noqa
from decks.beorn import plan
from decks.beorn.cards import BEORN

FAILS = []


def fresh(mode='goldfish'):
    P = dict(BASE); P['mode'] = mode
    g = Game(['Forest'] * 99, BEORN, P, 1, plan)
    g.hand = []; g.lib = ['Forest'] * 40; g.perms = []; g.gy = []
    g.round = 5; g.my_active = True
    return g


def check(name, cond):
    print(('PASS ' if cond else 'FAIL ') + name)
    if not cond:
        FAILS.append(name)


g = fresh()
b = g.enter(BEORN); a = g.enter('Ashcoat Bear'); v = g.enter('Masked Vandal'); e = g.enter('Llanowar Elves')
check('Beorn: other Bears +2/+2, changeling counts, non-Bear does not',
      g.power(a) == 4 and g.power(v) == 3 and g.power(e) == 1 and g.power(b) == 6)

g = fresh()
g.enter('Metallic Mimic'); a = g.enter('Ashcoat Bear'); e = g.enter('Llanowar Elves')
check('Metallic Mimic: Bears enter with a +1/+1 counter', a.plus == 1 and e.plus == 0)

g = fresh(); g.lands = [dict(n='Forest', tapped=False)] * 5
l = g.enter('Lumra, Bellow of the Woods')
check('Lumra P/T = lands (5 + lands milled back)', g.power(l) == len(g.lands) and len(g.lands) >= 5)

g = fresh()
g.enter('Dancing from Dark to Dawn'); g.enter("Beorn's Hospitality"); b = g.enter(BEORN)
g.put_land('Forest', tapped=True)
check('landfall: Dancing makes a Bear token, Hospitality adds a counter', g.has('Bear Token') and b.plus == 1)

g = fresh()
for _ in range(3):
    g.token('Bear Token')
g.enter('Craterhoof Behemoth')
t = g.mine('Bear Token')[0]
check('Craterhoof: +X/+X and trample, X = creatures (4)', g.power(t) == 6 and 'trample' in g.kws(t))

g = fresh('flat')
p = g.enter('Evercoat Ursine'); p.sick = False
g.opps[0].cr = [OC(2, 2)]; g.opps[0].cr[0].sick = False; g.opps[0].life = 6
g.my_attack([p], 0)
check('trample: facing lethal, opponent chumps; 6 power through a 2/2 deals 4', g.opps[0].life == 2 and not g.opps[0].cr)

g = fresh('flat')
g.enter('Ruxa, Patient Professor'); t = g.token('Bear Token')[0]; t.sick = False
g.opps[0].cr = [OC(5, 5)]; g.opps[0].cr[0].sick = False
g.my_attack([t], 0)
check('Ruxa: vanilla Bear (3/3) deals damage to the player though blocked', g.opps[0].life == 37)

g = fresh(); g.pool = ['G'] * 6; g.hand = ["Green Sun's Zenith"]; g.lib += ['Owlbear']
g.cast("Green Sun's Zenith", x=5)
check("Green Sun's Zenith: finds a creature, shuffles itself back",
      len(g.creatures()) == 1 and "Green Sun's Zenith" in g.lib and "Green Sun's Zenith" not in g.gy)

g = fresh(); g.enter('Goreclaw, Terror of Qal Sisma')
check('Goreclaw: Gigantic Big Bear costs 2 less', g.cost('Gigantic Big Bear')[0] == 3)

g = fresh()
g.enter(BEORN); g.token('Bear Token'); g.token('Bear Token'); e = g.enter('Llanowar Elves')
h = len(g.hand)
plan.beginning_of_combat(g)
check('Beorn trigger: trample counter makes a non-trampler a Bear; 3+ Bears draws 2',
      len(g.hand) == h + 2 and any('trample' in p.pkw and g.is_type(p, 'Bear') for p in g.creatures()))

g = fresh(); g.lands = [dict(n='Forest', tapped=False)] * 4
g.enter('The Earth King'); fk = g.mine('Bear 4/4 Token')[0]; fk.sick = False
g.opps[0].life = 100
n0 = len(g.lands)
plan.combat(g)
check('The Earth King: a power-4 attacker fetches a basic', len(g.lands) == n0 + 1)

g = fresh('flat'); g.pool = ['G', 'G']; g.hand = ['Heroic Intervention']
b = g.enter(BEORN); g.opps[0].cr = [OC(3, 3)]
g.opp_wipe()
check('Heroic Intervention saves the board from a wipe', g.has(BEORN) and not g.opps[0].cr)

print('ALL PASS' if not FAILS else f'{len(FAILS)} FAILED')

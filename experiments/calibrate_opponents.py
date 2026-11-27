"""Compare opponent pressure in the new engine (real creatures) with the old Nekusar model
(a board-power number). Uses a deck of only lands, so you never interact: what is measured
is how much damage opponents deal and how big their boards get, by round, in flat mode."""
import sys, os, random, json
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from engine.core import Game, BASE
import decks.yawgmoth.cards  # noqa
from decks.yawgmoth import plan

def new_model(P, n=2000):
    deck = ['Swamp'] * 99
    life = [0.0] * 17; power = [0.0] * 17; ncr = [0.0] * 17
    for s in range(n):
        g = Game(deck, 'Yawgmoth, Thran Physician', P, s, plan)
        g.cmd_zone = False
        g.life = 10 ** 6
        try:
            for r in range(1, 17):
                g.round = r
                for seat in range(4):
                    if seat != g.seat:
                        g.opp_turn([x for x in range(4) if x != g.seat].index(seat))
                life[r] += (10 ** 6 - g.life) / n
                power[r] += sum(max(0, g.opower(c)) for o in g.opps for c in o.cr) / 3 / n
                ncr[r] += sum(len(o.cr) for o in g.opps) / 3 / n
        except Exception as e:
            print('err', e)
    return life, power, ncr

def old_model(n=2000):
    """The Nekusar sim's opponent rules with nothing cast by you (A=0 -> flat 1/k)."""
    life = [0.0] * 17; power = [0.0] * 17
    for s in range(n):
        rng = random.Random(s)
        pw = [0, 0, 0]; lost = 0
        for r in range(1, 17):
            for i in range(3):
                if r >= 2:
                    rng.random()  # removal roll
                    if r >= 4 and rng.random() < 0.04:
                        pw = [0, 0, 0]
                    if r >= 3 and rng.random() < 1 / 3:
                        lost += int(pw[i] * 0.6)
                    pw[i] += rng.choice((0, 1, 1, 2, 2, 3))
            life[r] += lost / n
            power[r] += sum(pw) / 3 / n
    return life, power

if __name__ == '__main__':
    ol, op = old_model()
    out = {'old': dict(life=ol, power=op)}
    print('round      ' + ' '.join(f'{r:6d}' for r in range(2, 13)))
    print('old life   ' + ' '.join(f'{ol[r]:6.1f}' for r in range(2, 13)))
    print('old power  ' + ' '.join(f'{op[r]:6.1f}' for r in range(2, 13)))
    variants = [dict()] + [eval(a) for a in sys.argv[1:]]
    for v in variants:
        P = dict(BASE); P['mode'] = 'flat'; P.update(v)
        nl, npw, nc = new_model(P)
        print(v)
        print('new life   ' + ' '.join(f'{nl[r]:6.1f}' for r in range(2, 13)))
        print('new power  ' + ' '.join(f'{npw[r]:6.1f}' for r in range(2, 13)))
        print('new count  ' + ' '.join(f'{nc[r]:6.1f}' for r in range(2, 13)))

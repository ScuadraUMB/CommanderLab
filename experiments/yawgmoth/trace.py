import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from decks.yawgmoth.run import *
mode = sys.argv[1]; seed = int(sys.argv[2])
P = dict(BASE); P['mode'] = mode
g = Game(MAIN, CMD, P, seed, plan); g.log = []
r = g.play()
for l in g.log: print(l)
print(r['win'], r['turn'], r['reason'], 'life', r['life'], 'opp', r['opp_life'])

import sys
from sim import *
cmd, main, side = load_deck('deck.txt')
P=dict(BASE); P['mode']=sys.argv[1]
seed=int(sys.argv[2])
g=Game(main,P,seed)
orig=Game.my_turn
def mt(self):
    h0=list(self.hand)
    c0=Counter(self.casts)
    orig(self)
    cast=[k for k in self.casts if self.casts[k]>c0.get(k,0)]
    print(f"R{self.round} seat{self.seat} lands={len(self.lands)} cast={cast}")
    print(f"   perms={[p['n'][:18] for p in self.perms]} tok={self.tokens} trance={self.trance}")
    print(f"   opp_life={self.opp_life} opp_hand={self.opp_hand} life={self.life} hand={len(self.hand)} A={self.A:.1f} pme={self.p_me():.2f} pow={self.opp_power}")
Game.my_turn=mt
print('opening', g.hand)
r=g.play()
print(r['reason'], r['turn'], {k:v for k,v in sorted(r['dmg'].items(), key=lambda x:-x[1])}, 'removed', r['removed'])

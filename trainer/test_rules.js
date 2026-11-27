const { Game, legalActions, applyAction, DATA, NEK } = require('./load.js');
function setup(hand, lands, perms = []) {
  const g = new Game(DATA.DECKS.four, { mode: 'goldfish' }, 9); g.manual = true; g.drawOpening(); g.start();
  g.hand = hand.slice(); g.lands = lands.map((n) => ({ n, entered: 0, tapped: false })); g.perms = perms.map((n) => ({ n, sick: false }));
  g.pool = []; g.stack = []; g.land_played = true; g.opp_hand = [3, 3, 3]; g.opp_life = [40, 40, 40];
  return g;
}
const act = (g, key, hold = true) => { const a = legalActions(g, { hold }).find((x) => x.key === key); if (!a) throw new Error('missing ' + key + ' have ' + legalActions(g, { hold }).map((x) => x.key)); applyAction(g, a); };
let ok = true; const check = (name, cond) => { console.log((cond ? 'PASS ' : 'FAIL ') + name); ok = ok && cond; };

// 1. hold priority: Windfall, respond with Vision Skeins -> opponents have 3+2 = 5 when Windfall resolves
let g = setup(['Windfall', 'Vision Skeins', 'Island'], ['Island', 'Island', 'Island', 'Island', 'Island', 'Watery Grave'], [NEK]);
act(g, 'c:Windfall');
check('Windfall waits on the stack', g.stack.length === 1);
check('sorcery-speed cards not offered while stack is up', !legalActions(g, { hold: true }).some((x) => x.key === 'c:Island' || x.key === 'pass'));
act(g, 'c:Vision Skeins');
check('Skeins on top', g.stack.at(-1).n === 'Vision Skeins');
act(g, 'resolve');
check('after Skeins opponents hold 5', g.opp_hand.every((h) => h === 5));
const lifeBefore = g.opp_life.slice();
act(g, 'resolve');
check('Windfall then refills everyone to 5 (max hand), Nekusar pings', g.opp_hand.every((h) => h === 5) && g.opp_life[0] < lifeBefore[0]);
check('mana was auto-tapped (6 lands used)', g.lands.filter((L) => L.tapped).length === 5);

// 2. Twincast copying a wheel resolves first
g = setup(['Windfall', 'Twincast'], ['Island', 'Island', 'Island', 'Island', 'Island']);
act(g, 'c:Windfall');
const wid = g.stack[0].id;
act(g, 'tw:' + wid);
check('Twincast above Windfall', g.stack.at(-1).n === 'Twincast');
act(g, 'resolve');
check('copy of Windfall now on top', g.stack.at(-1).kind === 'copy' && g.stack.at(-1).n === 'Windfall');
act(g, 'resolveall');
check('stack empty after resolve all', g.stack.length === 0);

// 3. Galvanic then a wheel gets copied on cast
g = setup(['Galvanic Iteration', 'Windfall'], ['Steam Vents', 'Steam Vents', 'Island', 'Island', 'Island']);
act(g, 'c:Galvanic Iteration', false);
check('Galvanic armed', g.copy_pending === 1);
act(g, 'c:Windfall');
check('Windfall and its copy on the stack', g.stack.length === 2 && g.stack[1].kind === 'copy');

// 4. signets need {1}
g = setup([], ['Island'], ['Dimir Signet']);
const pidx = g.perms.findIndex((p) => p.n === 'Dimir Signet');
check('signet refuses with no floating mana', g.tapRock(pidx, ['U', 'B']) === false);
g.tapLand(0, ['U']);
check('signet: pay U, get U+B', g.tapRock(pidx, ['U', 'B']) && g.pool.map((u) => u[0]).join('') === 'UB');

// 5. manual tapping colors & floating
g = setup(['Counterspell'], ['Command Tower', 'Sulfurous Springs']);
g.tapLand(0, ['R']); g.tapLand(1, ['B']);
check('floating R + B', g.pool.map((u) => u[0]).sort().join('') === 'BR');

// 6. Day's Undoing ends the turn and clears the stack
g = setup(["Day's Undoing", 'Vision Skeins'], ['Island', 'Island', 'Island', 'Island', 'Island']);
act(g, "c:Day's Undoing");
act(g, 'c:Vision Skeins');
act(g, 'resolve'); act(g, 'resolve');
check('turn over, only End turn left', g.turn_over && legalActions(g).length === 1 && legalActions(g)[0].key === 'pass');

// 7. Mikokoro needs itself plus {2}
g = setup([], ['Mikokoro, Center of the Sea', 'Island', 'Island']);
act(g, 'a:miko', false);
check('Mikokoro activation taps all three and draws', g.lands.every((L) => L.tapped) && g.opp_hand.every((h) => h === 4));
console.log(ok ? 'ALL PASS' : 'SOME FAILED');

const { Game, legalActions, applyAction, DATA, CARDS, NEK, RNG } = require('./load.js');
let games = 0, wins = 0, errs = 0, responses = 0, taps = 0, copies = 0, maxStack = 0;
for (let s = 1; s <= 3000; s++) {
  const rng = new RNG(s * 77);
  const mode = s % 2 ? 'goldfish' : 'archenemy';
  const g = new Game(DATA.DECKS.four, { mode }, s); g.manual = true; g.drawOpening(); g.start();
  let steps = 0;
  try {
    while (g.phase === 'main' && steps++ < 2000) {
      // sometimes tap a random source by hand first
      if (rng.random() < 0.4) {
        const srcs = [];
        g.lands.forEach((L, i) => { if (!L.tapped) srcs.push({ land: L, i }); });
        g.perms.forEach((p, i) => { if (CARDS[p.n].mana && !p.tapped) srcs.push({ perm: p, i }); });
        if (srcs.length) {
          const src = rng.choice(srcs), ch = rng.choice(g.tapChoices(src));
          if (src.land ? g.tapLand(src.i, ch) : g.tapRock(src.i, ch)) taps++;
        }
      }
      const acts = legalActions(g, { hold: rng.random() < 0.5 });
      if (!acts.length) throw new Error('no actions in main phase');
      let a = rng.random() < 0.15 ? acts.find((x) => x.kind === 'pass') : null;
      a = a || rng.choice(acts);
      if (g.stack.length && a.kind !== 'resolve') responses++;
      applyAction(g, a);
      maxStack = Math.max(maxStack, g.stack.length);
      if (g.stack.some((x) => x.kind === 'copy')) copies++;
      // invariants
      if (g.pool.some((u) => typeof u[0] !== 'string')) throw new Error('bad pool');
      if (g.hand.some((c) => !CARDS[c] && !(c in DATA.LANDS))) throw new Error('bad card');
    }
  } catch (e) { errs++; if (errs < 4) console.log('seed', s, e.stack.split('\n').slice(0, 4).join(' | ')); }
  games++; if (g.result && g.result.win) wins++;
}
console.log({ games, wins, errs, responses, taps, copies, maxStack });
// a playout from a mid-stack, partly tapped state must work
const g = new Game(DATA.DECKS.four, { mode: 'goldfish' }, 42); g.manual = true; g.drawOpening(); g.start();
const r = g.rollout(5).playOut(); console.log('rollout from turn 1:', r);

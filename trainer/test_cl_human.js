// Random human play must never crash; "always pick the AI option" must reproduce AI-quality results;
// a rollout from any decision point must work.
const { CL, CL_DECKS, CLH } = require('./load_cl.js');
const D = CL_DECKS[process.env.DECK || 'yawgmoth'];
function play(seed, mode, pick) {
  const g = new CL.Game(D.main, D.cmd, { mode }, seed, CL.PLANS.yawgmoth, { manual: true });
  g.start(); let n = 0;
  while (g.phase !== 'over' && n < 3000) {
    const acts = CLH.legalActions(g);
    if (!acts.length) throw new Error('no actions at ' + JSON.stringify(g.pending));
    CLH.applyAction(g, pick(g, acts, n)); n++;
  }
  return [g, n];
}
let kinds = {}, wins = 0, N = 300, err = 0;
for (let s = 1; s <= N; s++) {
  const rng = new CL.RNG(s * 7);
  try {
    const [g] = play(s, s % 2 ? 'archenemy' : 'flat', (g, a) => { kinds[g.pending.kind] = (kinds[g.pending.kind] || 0) + 1;
      const ends = a.filter((x) => x.ends); return rng.random() < 0.6 && a.length > ends.length ? a.filter((x) => !x.ends)[Math.floor(rng.random() * (a.length - ends.length))] : (ends.length ? ends : a)[Math.floor(rng.random() * (ends.length || a.length))]; });
    if (g.result.win) wins++;
  } catch (e) { err++; if (err < 4) console.log('seed', s, e.stack); }
}
console.log('random play: errors', err, 'wins', wins, '/', N, 'decisions seen', JSON.stringify(kinds));
// pick the option that ends the decision the AI way (main: "loop" then end; others: AI option)
let w2 = 0, M = 300;
for (let s = 1; s <= M; s++) {
  const [g] = play(s, 'goldfish', (g, a) => { const ai = a.find((x) => /:ai$/.test(x.key)); return ai || a.find((x) => x.ends) || a[0]; });
  if (g.result.win) w2++;
}
console.log('human always takes the AI option: goldfish wins', w2, '/', M);
// rollouts from a mid-game decision
const g = new CL.Game(D.main, D.cmd, { mode: 'archenemy' }, 5, CL.PLANS.yawgmoth, { manual: true }); g.start();
for (let k = 0; k < 12 && g.phase !== 'over'; k++) CLH.applyAction(g, CLH.legalActions(g).find((x) => x.ends));
let rw = 0; for (let r = 0; r < 200; r++) { const c = g.rollout(r + 1); const res = c.playOut(); if (res.win) rw++; }
console.log('rollouts from round', g.round, g.pending && g.pending.kind, 'win', rw, '/ 200; original untouched:', g.phase);

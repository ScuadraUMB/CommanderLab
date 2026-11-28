// The JS port's AI should match the Python model (decks/yawgmoth) within sampling noise.
const { CL, CL_DECKS } = require('./load_cl.js');
const D = CL_DECKS.yawgmoth;
for (const mode of ['goldfish', 'archenemy']) {
  const N = +(process.argv[2] || 3000); let w = 0, w7 = 0, w10 = 0, tsum = 0; const why = {};
  const t0 = Date.now();
  for (let s = 0; s < N; s++) {
    const g = new CL.Game(D.main, D.cmd, { mode }, s + 1, CL.PLANS.yawgmoth);
    const r = g.playOut();
    why[r.reason] = (why[r.reason] || 0) + 1;
    if (r.win) { w++; tsum += r.turn; if (r.turn <= 7) w7++; if (r.turn <= 10) w10++; }
  }
  console.log(mode, 'win', (w / N * 100).toFixed(1), 'by T7', (w7 / N * 100).toFixed(1), 'by T10', (w10 / N * 100).toFixed(1),
    'mean win turn', (tsum / w).toFixed(2), JSON.stringify(why), `${Date.now() - t0} ms`);
}

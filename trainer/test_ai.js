const { Game, DATA } = require('./load.js');
for (const mode of ['goldfish', 'archenemy']) {
  const deck = DATA.DECKS.four, N = 4000; let w = 0, w7 = 0;
  for (let s = 0; s < N; s++) { const r = new Game(deck, { mode }, s + 1, { mull: 'ai' }).playOut(); if (r.win) { w++; if (r.turn <= 7) w7++; } }
  console.log(mode, 'win', (w / N * 100).toFixed(1), 'T7', (w7 / N * 100).toFixed(1));
}

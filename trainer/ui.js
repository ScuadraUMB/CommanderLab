{
// ---------------------------------------------------------------- grading
const GRADES = [
  { name: 'Best', cls: 'best' }, { name: 'Excellent', cls: 'exc' }, { name: 'Good', cls: 'good' },
  { name: 'Inaccuracy', cls: 'inac' }, { name: 'Mistake', cls: 'mist' }, { name: 'Blunder', cls: 'blun' }];
const CUT = { goldfish: [0.08, 0.2, 0.4, 0.8, 1.6], archenemy: [1.5, 3, 6, 12, 24] };
const TAU = { goldfish: 0.7, archenemy: 10 };
const tick = () => new Promise((r) => setTimeout(r, 0));

function score(mode, results) {
  const n = results.length;
  if (mode === 'goldfish') {
    const t = results.map((r) => (r.win ? r.turn : 17));
    return { v: -t.reduce((a, b) => a + b, 0) / n, show: t.reduce((a, b) => a + b, 0) / n, raw: t.map((x) => -x) };
  }
  const w = results.map((r) => (r.win ? 100 : 0));
  return { v: w.reduce((a, b) => a + b, 0) / n, show: w.reduce((a, b) => a + b, 0) / n, raw: w };
}
function gradeOf(mode, loss) {
  const c = CUT[mode]; let i = 0;
  while (i < c.length && loss > c[i]) i++;
  return GRADES[i];
}
// play every option out many times on the same reshuffled futures and compare
async function analyze(g, opts, mode, onProgress) {
  const k = opts.length;
  const N = Math.max(60, Math.min(220, Math.round(1500 / k)));
  const res = opts.map(() => []);
  const seed0 = 7919 * (S.decisions.length + 1) + 31 * g.round + S.seed;
  let t = performance.now();
  for (let j = 0; j < N; j++) {
    const base = opts.base(seed0 + j);
    for (let a = 0; a < k; a++) res[a].push(opts.play(base.clone(false), opts[a]));
    if (performance.now() - t > 25) { onProgress((j + 1) / N); await tick(); t = performance.now(); }
  }
  const sc = res.map((r) => score(mode, r));
  let best = 0; for (let a = 1; a < k; a++) if (sc[a].v > sc[best].v) best = a;
  return opts.map((o, a) => {
    const diffs = sc[best].raw.map((x, j) => x - sc[a].raw[j]);
    const loss = diffs.reduce((p, q) => p + q, 0) / N;
    const sd = Math.sqrt(diffs.reduce((p, q) => p + (q - loss) ** 2, 0) / N);
    const se = sd / Math.sqrt(N);
    const eff = Math.max(0, loss - se);
    return { label: o.label, key: o.key, show: sc[a].show, loss, se, eff, grade: gradeOf(mode, eff), best: a === best, n: N };
  });
}
const mainOpts = (g) => {
  const acts = legalActions(g, { hold: S.hold });
  acts.base = (seed) => g.rollout(seed);
  acts.play = (c, a) => { applyAction(c, a); return c.phase === 'over' ? c.result : c.playOut(); };
  return acts;
};
function worstCards(hand, k) {
  const h = hand.slice(); const out = [];
  for (let i = 0; i < k; i++) {
    const nl = h.filter(isLand).length;
    let pick;
    if (nl > 4) pick = h.find(isLand);
    else pick = h.filter((c) => !isLand(c)).sort((a, b) => (CARDS[b].g + CARDS[b].pips.length) - (CARDS[a].g + CARDS[a].pips.length))[0] || h[0];
    out.push(pick); h.splice(h.indexOf(pick), 1);
  }
  return out;
}
const mullOpts = (g) => {
  const opts = [{ key: 'keep', label: 'Keep this hand' }, { key: 'mull', label: 'Mulligan' }];
  opts.base = (seed) => g.rollout(seed);
  opts.play = (c, o) => {
    if (o.key === 'mull') {
      c.lib.push(...c.hand); c.hand = []; c.rng.shuffle(c.lib); c.drawOpening();
      for (const x of worstCards(c.hand, c.mulls)) c.bottom(x);
      c.mulls++;
    }
    return c.playOut();
  };
  return opts;
};

// ---------------------------------------------------------------- state
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const S = { mode: 'goldfish', deck: 'four', analysis: true, auto: false, hold: false, src: null, undo: [], flash: '', seed: 1, g: null, keys: [], decisions: [], bottomLeft: 0, sel: null, busy: false, cache: null, log: [], hint: null };

function newGame(seed, keys) {
  S.seed = seed; S.keys = []; S.decisions = []; S.bottomLeft = 0; S.sel = null; S.cache = null; S.log = []; S.hint = null;
  S.g = new Game(DATA.DECKS[S.deck], { mode: S.mode }, seed);
  S.g.manual = true; S.g.drawOpening(); S.undo = []; S.src = null; S.flash = '';
  S.g.events = [];
  addLog(`New game. You're in seat ${S.g.seat + 1} of 4${S.g.seat === 0 ? ', so you skip your first draw' : ''}.`);
  if (keys) for (const k of keys) replayKey(k);
  render();
}
function replayKey(k) {
  const g = S.g;
  if (k === 'keep') doKeep();
  else if (k === 'mull') doMull();
  else if (k.startsWith('bottom:')) doBottom(k.slice(7));
  else if (k.startsWith('tap:')) { const [, t, i, cols] = k.split(':'); doTap(t, +i, cols.split(''), true); }
  else { const [key, h] = k.split('|'); const a = legalActions(g, { hold: h === 'h' }).find((x) => x.key === key); if (a) doAction(a, h === 'h'); }
}
function doTap(t, i, cols, replay) {
  const g = S.g;
  if (!replay) S.undo.push({ g: g.clone(false), n: S.keys.length });
  const ok = t === 'L' ? g.tapLand(i, cols) : g.tapRock(i, cols);
  if (!ok) { if (!replay) { S.undo.pop(); S.flash = t === 'R' ? 'A Signet needs {1} of floating mana to activate.' : 'That land is already tapped.'; } return; }
  g.manual = true; S.keys.push(`tap:${t}:${i}:${cols.join('')}`);
  S.cache = null; S.hint = null; S.src = null; S.flash = '';
}
function undoTap() {
  const u = S.undo.pop(); if (!u) return;
  const ev = S.g.events; S.g = u.g; S.g.events = ev; S.keys.length = u.n; S.cache = null; S.hint = null; S.flash = '';
}
function addLog(msg, cls) { S.log.unshift({ msg, cls }); if (S.log.length > 80) S.log.pop(); }

// ---------------------------------------------------------------- moves
function oppSnap(g) { return { life: g.opp_life.slice(), hand: g.opp_hand.slice(), me: g.hand.length, my: g.life, draws: g.my_draws }; }
function lifeLine(before, g) {
  const parts = [];
  for (let i = 0; i < 3; i++) { const d = before.life[i] - g.opp_life[i]; if (d > 0) parts.push(`opponent ${i + 1} −${d}`); }
  return parts.length ? parts.join(', ') : 'no damage';
}
function flushEvents(g) { if (g.events && g.events.length) { for (const e of g.events) addLog(e, 'opp'); g.events = []; } }
function doKeep() {
  const g = S.g; S.keys.push('keep');
  const before = oppSnap(g);
  g.start(); g.events = g.events || [];
  flushEvents(g);
  turnStartLog(g, before);
}
function doMull() {
  const g = S.g; S.keys.push('mull');
  S.bottomLeft = g.humanMulligan();
  addLog(S.bottomLeft ? `Mulligan ${g.mulls}: put ${S.bottomLeft} card${S.bottomLeft > 1 ? 's' : ''} on the bottom.` : 'Free mulligan: new 7.');
}
function doBottom(card) { S.cache = null; S.hint = null; S.g.bottom(card); S.bottomLeft--; S.keys.push('bottom:' + card); if (!S.bottomLeft) addLog('Hand set. Keep it or mulligan again.'); }
function turnStartLog(g, before) {
  if (g.phase === 'over') return;
  addLog(`Turn ${g.round}: your turn. Opponents' turns since yours: ${lifeLine(before, g)}.`, 'turn');
}
function doAction(a, held) {
  const g = S.g; S.keys.push(a.key + ((held === undefined ? S.hold : held) ? '|h' : ''));
  const before = oppSnap(g);
  const r0 = g.round;
  g.events = [];
  applyAction(g, a);
  if (a.kind === 'pass') {
    flushEvents(g);
    if (g.phase !== 'over') turnStartLog(g, before);
  } else {
    const drew = g.my_draws - before.draws;
    let line = (a.kind === 'cast' || a.kind === 'activate') && g.stack.length ? `${a.label}: on the stack` : `${a.label}: ${lifeLine(before, g)}`;
    if (a.kind !== 'land' && drew > 0) line += `; you drew ${drew}`;
    addLog(line + '.');
    flushEvents(g);
  }
  S.sel = null; S.src = null; S.cache = null; S.hint = null; S.undo = [];
  if (g.phase === 'over') endGame();
}
function endGame() {
  const r = S.g.result;
  addLog(r.win ? `You won on turn ${r.turn}.` : `Game over on turn ${r.turn}: ${reasonText(r.reason)}.`, r.win ? 'win' : 'loss');
}
const reasonText = (r) => ({ died: 'you ran out of life', opponent_won: 'another player won', decked: 'you drew from an empty library', timeout: 'no win by turn 16' }[r] || r);

async function choose(kind, key) {
  if (S.busy) return;
  const g = S.g;
  let opts = kind === 'mull' ? mullOpts(g) : mainOpts(g);
  const chosen = opts.find((o) => o.key === key);
  if (!chosen) return;
  if (kind === 'main' && chosen.cost && !S.auto && Game.solve(g.pool, chosen.cost[0], chosen.cost[1]) === null) {
    S.flash = `Not enough floating mana: tap for ${fmtCost(chosen.cost)} first, or turn on auto-tap.`;
    render(); return;
  }
  S.flash = '';
  if (S.analysis && opts.length > 1) {
    let an = S.cache;
    if (!an) { S.busy = true; render(); an = await analyze(g, opts, S.mode, progress); S.busy = false; }
    const mine = an.find((x) => x.key === key), best = an.find((x) => x.best);
    S.decisions.push({ turn: kind === 'mull' ? 0 : g.round, label: chosen.label, grade: mine.grade, eff: mine.eff, show: mine.show, best: best.label, bestShow: best.show, n: mine.n, table: an.slice().sort((p, q) => q.best - p.best || p.loss - q.loss).slice(0, 7) });
  }
  S.cache = null; S.hint = null;
  if (kind === 'mull') { if (key === 'keep') doKeep(); else doMull(); }
  else doAction(chosen);
  render(); save();
}
async function hint() {
  if (S.busy || !S.g || S.g.phase === 'over' || S.bottomLeft) return;
  const g = S.g;
  const opts = g.phase === 'mull' ? mullOpts(g) : mainOpts(g);
  if (opts.length < 2) return;
  S.busy = true; render();
  S.cache = await analyze(g, opts, S.mode, progress);
  S.busy = false;
  S.hint = S.cache.find((x) => x.best).label;
  render();
}
function fmtCost(c) { return (c[0] ? `{${c[0]}}` : '') + c[1].map((x) => (x.length > 1 ? `{${x[0]}/${x[1]}}` : `{${x}}`)).join('') || '{0}'; }
function progress(f) { const p = $('prog'); if (p) { p.style.width = Math.round(f * 100) + '%'; } }

// ---------------------------------------------------------------- rendering
const TYPE = { C: 'Creature', A: 'Artifact', E: 'Enchantment', I: 'Instant', S: 'Sorcery', P: 'Planeswalker', X: '' };
function cardColor(n) {
  if (isLand(n)) return 'land';
  const d = CARDS[n]; const cols = new Set(d.pips.join('').split('').filter((c) => 'UBR'.includes(c)));
  if (cols.size > 1) return 'gold';
  if (cols.size === 1) return { U: 'blue', B: 'black', R: 'red' }[[...cols][0]];
  return 'art';
}
function pips(n) {
  if (isLand(n)) return '';
  const d = CARDS[n]; let h = '';
  if (d.g || !d.pips.length) h += `<i class="p p-c">${d.act ? 'X' : d.g}</i>`;
  for (const p of d.pips) h += p.length > 1 ? `<i class="p p-h">${p[0]}/${p[1]}</i>` : `<i class="p p-${p.toLowerCase()}">${p}</i>`;
  return h;
}
function costPips(s) { return s.replace(/\{(\w)\}/g, (_, c) => `<i class="p p-${'UBR'.includes(c) ? c.toLowerCase() : 'c'}">${c}</i>`); }
function tile(n, extra = '', attrs = '') {
  const t = isLand(n) ? 'Land' : TYPE[CARDS[n].t];
  return `<button class="card ${cardColor(n)} ${extra}" ${attrs}><span class="nm">${esc(n)}</span><span class="cost">${pips(n)}</span><span class="ty">${t}</span></button>`;
}
function oppHtml(g) {
  return [0, 1, 2].map((i) => {
    const l = g.opp_life[i], dead = l <= 0;
    const w = Math.max(0, Math.min(100, l / 40 * 100));
    const pw = S.mode !== 'goldfish' ? `<span>board ${g.opp_power[i]}</span>` : '';
    return `<div class="opp ${dead ? 'dead' : ''}"><div class="oh"><span>Opponent ${i + 1}</span><b>${dead ? 'out' : l}</b></div>
      <div class="bar"><i style="width:${w}%"></i></div><div class="om"><span>${g.opp_hand[i]} in hand</span><span>${g.opp_lands[i]} lands</span>${pw}</div></div>`;
  }).join('');
}
function poolHtml(g) {
  if (g.phase !== 'main') return '<span class="muted">—</span>';
  const left = g.availUnits().length;
  const tail = `<span class="lbl">${left} untapped source${left === 1 ? '' : 's'}</span>${S.undo.length ? '<button class="link" id="undot">Undo tap</button>' : ''}`;
  if (!g.pool.length) return '<span class="muted">nothing floating</span>' + tail;
  return poolUnits(g.pool) + tail;
}
function poolUnits(pool) {
  const cnt = {};
  for (const u of pool) cnt[u[0]] = (cnt[u[0]] || 0) + 1;
  return Object.entries(cnt).sort((a, b) => a[0].length - b[0].length).map(([c, k]) =>
    `<span class="mu"><i class="p ${c.length > 1 ? 'p-m' : 'p-' + c.toLowerCase()}">${c.length > 1 ? [...c].join('') : c}</i>×${k}</span>`).join('');
}
function stackHtml(g) {
  if (!g.stack.length) return '';
  return `<h4 class="hl">The stack (top first)</h4><ol class="stack">${g.stack.slice().reverse().map((it) => {
    const nm = it.kind === 'copy' ? `Copy of ${it.n}` : it.kind === 'ability' ? `${it.n} ability` : it.n;
    const tgt = it.target ? ` → copying ${g.stack.find((x) => x.id === it.target)?.n || 'nothing'}` : '';
    return `<li>${esc(nm)}${esc(tgt)}</li>`; }).join('')}</ol>`;
}
function boardHtml(g) {
  const lands = g.lands.map((L) => L.n);
  const groups = [
    ['Creatures and planeswalkers', g.perms.filter((p) => 'CP'.includes(CARDS[p.n].t))],
    ['Enchantments', g.perms.filter((p) => CARDS[p.n].t === 'E')],
    ['Artifacts', g.perms.filter((p) => CARDS[p.n].t === 'A')]];
  let h = '';
  for (const [title, list] of groups) {
    if (!list.length) continue;
    h += `<div class="zone"><h4>${title}</h4><div class="row">${list.map((p) => { const i = g.perms.indexOf(p); return tile(p.n, (p.sick && CARDS[p.n].t === 'C' && !g.haste() ? 'sick' : '') + (p.tapped ? ' tapped' : '') + (S.src && S.src.t === 'R' && S.src.i === i ? ' on' : ''), `data-perm="${i}"`); }).join('')}</div></div>`;
  }
  if (g.tokens) h += `<div class="zone"><h4>Tokens</h4><p class="tok">${g.tokens} Kuja Wizard token${g.tokens > 1 ? 's' : ''}${g.trance ? ', Trance Kuja doubles Wizard damage' : ''}</p></div>`;
  const untapped = g.lands.filter((L) => !L.tapped).length;
  h += `<div class="zone"><h4>Lands (${untapped} of ${lands.length} untapped) · tap one to add its mana</h4><div class="lands">${g.lands.map((L, i) => {
    const cols = g.landColors(L);
    return `<button class="lchip${L.tapped ? ' tapped' : ''}${S.src && S.src.t === 'L' && S.src.i === i ? ' on' : ''}" data-land="${i}" ${L.tapped ? 'aria-pressed="true"' : ''}>${esc(L.n)} <span class="lc">${cols === 'C' ? '<i class="p p-c">C</i>' : [...cols].map((c) => `<i class="p p-${c.toLowerCase()}">${c}</i>`).join('')}</span></button>`; }).join('') || '<span class="muted">none yet</span>'}</div></div>`;
  return h;
}
function srcDetail(g) {
  const s = S.src; const src = s.t === 'L' ? { land: g.lands[s.i] } : { perm: g.perms[s.i] };
  const n = s.t === 'L' ? src.land.n : src.perm.n;
  const tapped = s.t === 'L' ? src.land.tapped : src.perm.tapped;
  const ch = g.tapChoices(src);
  const sig = s.t === 'R' && /Signet$/.test(n) && n !== 'Arcane Signet';
  return `<div class="dt ${cardColor(n)}"><div class="dn"><b>${esc(n)}</b><span>${isLand(n) ? '' : pips(n)}</span></div><p>${costPips(esc(isLand(n) ? landText(n) : (TEXT[n] || '')))}</p>
    ${tapped ? '<p class="muted">Tapped.</p>' : ch.map((c) => `<button class="act" data-tap="${s.t}:${s.i}:${c.join('')}">Tap for ${costPips(c.map((x) => '{' + x + '}').join(''))}${sig ? '<small>pays {1} of your floating mana</small>' : ''}</button>`).join('')}</div>`;
}
function detailHtml(g, acts) {
  if (S.src && g.phase === 'main') return srcDetail(g);
  const n = S.sel;
  if (!n) return '<p class="muted">Pick a card to see its text and what you can do with it.</p>';
  const isL = isLand(n);
  const text = isL ? landText(n) : (TEXT[n] || '');
  const mine = acts.filter((a) => a.card === n);
  const t = isL ? 'Land' : TYPE[CARDS[n].t];
  const salt = isL ? '' : ` · salt ${CARDS[n].salt.toFixed(2)}`;
  return `<div class="dt ${cardColor(n)}"><div class="dn"><b>${esc(n)}</b><span>${pips(n)}</span></div><div class="dty">${t}${salt}</div><p>${costPips(esc(text))}</p>
    ${mine.length ? mine.map((a) => `<button class="act" data-act="${esc(a.key)}">${costPips(esc(a.label))}${a.note ? `<small>${esc(a.note)}</small>` : ''}</button>`).join('') : '<p class="muted">Nothing to do with this card right now.</p>'}</div>`;
}
function coachHtml() {
  const d = S.decisions;
  const acc = d.length ? d.reduce((a, x) => a + 100 * Math.exp(-x.eff / TAU[S.mode]), 0) / d.length : null;
  const unit = S.mode === 'goldfish' ? (v) => `kill turn ${v.toFixed(2)}` : (v) => `win ${v.toFixed(0)}%`;
  let h = `<div class="acc"><div><span>Accuracy</span><b>${acc === null ? '—' : acc.toFixed(0)}</b></div><div class="tally">${GRADES.map((G) => { const k = d.filter((x) => x.grade.name === G.name).length; return `<span class="gr ${G.cls}${k ? '' : ' zero'}">${k}<em>${G.name}</em></span>`; }).join('')}</div></div>`;
  if (S.busy) h += `<div class="busy"><span>Playing out every option…</span><div class="pbar"><i id="prog"></i></div></div>`;
  else if (S.hint) h += `<div class="hint">Best here: <b>${costPips(esc(S.hint))}</b></div>`;
  const last = d[d.length - 1];
  if (last) {
    h += `<div class="last"><div class="lg"><span class="gr big ${last.grade.cls}">${last.grade.name}</span><span class="when">${last.turn ? 'Turn ' + last.turn : 'Mulligan'}</span></div>
      <p>You: <b>${costPips(esc(last.label))}</b></p>
      ${last.grade.name !== 'Best' ? `<p>Best: <b>${costPips(esc(last.best))}</b></p>` : (last.label !== last.best ? `<p class="muted small">Within sampling noise of the top option (${costPips(esc(last.best))}).</p>` : '')}
      <table><thead><tr><th>Option</th><th class="r">${S.mode === 'goldfish' ? 'Avg kill turn' : 'Win chance'}</th></tr></thead><tbody>
      ${last.table.map((o) => `<tr class="${o.label === last.label ? 'me' : ''}"><td>${costPips(esc(o.label))}</td><td class="r">${S.mode === 'goldfish' ? o.show.toFixed(2) : o.show.toFixed(0) + '%'}</td></tr>`).join('')}</tbody></table>
      <p class="muted small">${last.n} playouts per option, same reshuffled futures for each. ${S.mode === 'goldfish' ? 'Unfinished games count as turn 17.' : ''}</p></div>`;
  } else if (!S.busy) h += `<p class="muted">${S.analysis ? 'Every choice you make gets played out a few hundred times against the alternatives.' : 'Grading is off. Turn it on to rate your moves.'}</p>`;
  return h;
}
function reviewHtml() {
  const r = S.g.result, d = S.decisions;
  const acc = d.length ? d.reduce((a, x) => a + 100 * Math.exp(-x.eff / TAU[S.mode]), 0) / d.length : null;
  return `<div class="over"><h2>${r.win ? `You won on turn ${r.turn}` : 'Game over: ' + reasonText(r.reason)}</h2>
    <p>${acc === null ? 'No graded moves.' : `Accuracy <b>${acc.toFixed(0)}</b> over ${d.length} graded decisions.`}</p>
    <div class="scroll"><table class="rev"><thead><tr><th>When</th><th>Your move</th><th>Grade</th><th>Best move</th></tr></thead><tbody>
    ${d.map((x) => `<tr><td>${x.turn ? 'T' + x.turn : 'Mull'}</td><td>${costPips(esc(x.label))}</td><td><span class="gr ${x.grade.cls}">${x.grade.name}</span></td><td>${x.grade.name === 'Best' ? '' : costPips(esc(x.best))}</td></tr>`).join('')}</tbody></table></div>
    <div class="btns"><button id="again" class="primary">New game</button><button id="replay">Replay this deal</button></div></div>`;
}
function render() {
  const g = S.g;
  $('opps').innerHTML = oppHtml(g);
  const nekStatus = g.has(NEK) ? 'on the battlefield' : `command zone, costs ${g.costOf(NEK)[0] + 3}`;
  const ae = S.mode !== 'goldfish' ? ` · archenemy score ${g.A.toFixed(1)}, ${Math.round(g.pMe() * 100)}% of attention on you` : '';
  $('status').innerHTML = `<b>${g.phase === 'mull' ? 'Opening hand' : 'Turn ' + g.round}</b><span>Life ${g.life}</span><span>Library ${g.lib.length}</span><span>Nekusar: ${nekStatus}</span>${ae ? `<span>${ae.slice(3)}</span>` : ''}`;
  $('pool').innerHTML = `<span class="lbl">Mana</span>${poolHtml(g)}${g.phase === 'main' ? `<span class="lbl">${g.land_played ? 'Land played' : 'Land drop open'}</span>` : ''}${g.copy_pending ? '<span class="lbl">Next instant or sorcery is copied</span>' : ''}`;
  $('board').innerHTML = boardHtml(g);
  const acts = g.phase === 'main' ? legalActions(g, { hold: S.hold }) : [];
  $('stack').innerHTML = stackHtml(g); $('stack').hidden = !g.stack.length;
  $('flash').textContent = S.flash; $('flash').hidden = !S.flash;
  const playable = new Set(acts.map((a) => a.card));
  let hh = '';
  if (g.phase === 'mull' && S.bottomLeft) hh = `<p class="ask">Choose ${S.bottomLeft} card${S.bottomLeft > 1 ? 's' : ''} to put on the bottom.</p>`;
  $('handlbl').innerHTML = `Hand (${g.hand.length})` + (g.gy.length ? ` <button class="link" id="gyb">Graveyard (${g.gy.length})</button>` : '');
  $('hand').innerHTML = hh + g.hand.slice().sort((a, b) => (isLand(b) - isLand(a)) || a.localeCompare(b)).map((n) => tile(n, (playable.has(n) ? 'ok' : '') + (S.sel === n ? ' on' : ''), `data-sel="${esc(n)}"`)).join('');
  $('detail').innerHTML = g.phase === 'main' ? detailHtml(g, acts) : (S.sel ? detailHtml(g, []) : '<p class="muted">Pick a card to read it.</p>');
  let bar = '';
  if (g.phase === 'mull') {
    if (!S.bottomLeft) bar = `<button class="primary" data-mull="keep">Keep</button><button data-mull="mull">Mulligan${g.mulls ? ` (bottom ${g.mulls})` : ' (free)'}</button>`;
  } else if (g.phase === 'main') {
    for (const a of acts) if (a.kind !== 'land' && a.kind !== 'pass' && a.kind !== 'resolve' && (!g.hand.includes(a.card) || a.key.startsWith('tw:'))) bar += `<button data-act="${esc(a.key)}">${costPips(esc(a.label))}</button>`;
    for (const a of acts) if (a.kind === 'resolve') bar += `<button class="primary" data-act="${esc(a.key)}">${esc(a.label)}</button>`;
    if (!g.stack.length) bar += `<button class="primary" data-act="pass">End turn</button>`;
  }
  if (g.phase !== 'over') bar += `<button class="ghost" id="hintb" ${S.busy || S.bottomLeft ? 'disabled' : ''}>Show best move</button>`;
  $('bar').innerHTML = bar;
  $('coach').innerHTML = coachHtml();
  $('log').innerHTML = S.log.map((l) => `<li class="${l.cls || ''}">${costPips(esc(l.msg))}</li>`).join('');
  $('overlay').innerHTML = g.phase === 'over' ? reviewHtml() : '';
  $('overlay').hidden = g.phase !== 'over';
  document.querySelectorAll('button').forEach((b) => { if (S.busy && (b.dataset.act || b.dataset.mull)) b.disabled = true; });
}

// ---------------------------------------------------------------- events
document.addEventListener('click', (e) => {
  if (CLUI.S.active) { const bb = e.target.closest('button'); if (bb && bb.id === 'newg') { CLUI.newGame(); return; } CLUI.onClick(e); return; }
  const b = e.target.closest('button'); if (!b) return;
  if (b.dataset.act) { choose('main', b.dataset.act); return; }
  if (b.dataset.mull) { choose('mull', b.dataset.mull); return; }
  if (b.dataset.land !== undefined && S.g.phase === 'main') {
    const i = +b.dataset.land, L = S.g.lands[i];
    if (!L.tapped) { const ch = S.g.tapChoices({ land: L }); if (ch.length === 1) doTap('L', i, ch[0]); else S.src = { t: 'L', i }; }
    else S.src = { t: 'L', i };
    S.sel = null; render(); save(); return;
  }
  if (b.dataset.perm !== undefined) {
    const i = +b.dataset.perm, p = S.g.perms[i];
    if (CARDS[p.n].mana && S.g.phase === 'main') S.src = { t: 'R', i }; else { S.src = null; S.sel = S.sel === p.n ? null : p.n; }
    render(); return;
  }
  if (b.dataset.tap) { const [t, i, c] = b.dataset.tap.split(':'); doTap(t, +i, c.split('')); render(); save(); return; }
  if (b.id === 'undot') { undoTap(); render(); save(); return; }
  if (b.dataset.sel) {
    S.src = null;
    const n = b.dataset.sel;
    if (S.g.phase === 'mull' && S.bottomLeft && b.closest('#hand')) { doBottom(n); render(); save(); return; }
    S.sel = S.sel === n ? null : n; render(); return;
  }
  if (b.id === 'hintb') { hint(); return; }
  if (b.id === 'newg' || b.id === 'again') { readSettings(); newGame(Math.floor(Math.random() * 1e9)); save(); return; }
  if (b.id === 'replay') { readSettings(); newGame(S.seed); save(); return; }
  if (b.id === 'gyb') { const g = S.g; addLog('Graveyard: ' + (g.gy.join(', ') || 'empty') + '.'); render(); return; }
});
function readSettings() { S.mode = $('mode').value; S.deck = $('deck').value; S.analysis = $('ana').checked; S.auto = $('auto').checked; S.hold = $('hold').checked; }
['auto', 'hold'].forEach((id) => $(id).addEventListener('change', () => { S.auto = $('auto').checked; S.hold = $('hold').checked; S.cache = null; S.hint = null; render(); save(); }));
$('ana').addEventListener('change', () => { if (CLUI.S.active) { CLUI.setAnalysis($('ana').checked); return; } S.analysis = $('ana').checked; render(); save(); });
document.addEventListener('change', (e) => { if (CLUI.S.active) CLUI.onChange(e); });
function useNekusar() {
  CLUI.S.active = false;
  document.querySelector('header h1').innerHTML = 'Nekusar <span>Trainer</span>'; document.title = 'Nekusar Trainer';
  for (const id of ['auto', 'hold']) $(id).closest('label').style.display = '';
  $('helpdeck').innerHTML = NEK_HELP;
}
const NEK_HELP = $('helpdeck').innerHTML;
function lastDeck(v) { try { if (v) localStorage.setItem('commander-lab-deck', v); return localStorage.getItem('commander-lab-deck'); } catch (e) { return null; } }
$('mode').addEventListener('change', () => { if (CLUI.S.active) { CLUI.newGame(); return; } readSettings(); newGame(Math.floor(Math.random() * 1e9)); save(); });
$('deck').addEventListener('change', () => {
  const v = $('deck').value; lastDeck(v);
  if (CLUI.DECKS[v]) { CLUI.activate(v, CLUI.load()); return; }
  if (CLUI.S.active) useNekusar();
  readSettings(); newGame(Math.floor(Math.random() * 1e9)); save();
});
document.addEventListener('keydown', (e) => { if (e.key === 'Escape') { if (CLUI.S.active) { CLUI.S.sel = null; CLUI.S.custom = null; CLUI.render(); return; } S.sel = null; S.src = null; render(); } });

// ---------------------------------------------------------------- persistence
function snap() { return { seed: S.seed, mode: S.mode, deck: S.deck, analysis: S.analysis, auto: S.auto, hold: S.hold, keys: S.keys, decisions: S.decisions }; }
function save() { try { localStorage.setItem('nekusar-trainer', JSON.stringify(snap())); } catch (e) {} }
function start(data) {
  if (data && data.cl) { $('deck').value = data.cl.deck; CLUI.activate(data.cl.deck, data.cl); return; }
  const ld = lastDeck();
  if (ld && CLUI.DECKS[ld]) { $('deck').value = ld; CLUI.activate(ld, CLUI.load()); return; }
  let d = data && data.keys ? data : null;
  if (!d) { try { d = JSON.parse(localStorage.getItem('nekusar-trainer') || 'null'); } catch (e) { d = null; } }
  if (d && d.keys) {
    S.mode = d.mode; S.deck = d.deck; S.analysis = d.analysis !== false; S.auto = !!d.auto; S.hold = !!d.hold;
    $('mode').value = S.mode; $('deck').value = S.deck; $('ana').checked = S.analysis; $('auto').checked = S.auto; $('hold').checked = S.hold;
    const saved = d.decisions || [];
    newGame(d.seed, d.keys);
    S.decisions = saved; render();
  } else newGame(Math.floor(Math.random() * 1e9));
}
window.claude?.hot?.snapshot?.(() => (CLUI.S.active ? { cl: CLUI.snap() } : snap()));
window.claude?.hot?.ready ? window.claude.hot.ready(start) : start(window.claude?.hot?.data ?? {});
window.__S = S;
}

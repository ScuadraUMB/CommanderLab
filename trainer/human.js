// ---------------------------------------------------------------- your mana and the stack
// In a human game (g.manual) g.pool is your floating mana. Lands and rocks are tapped by you,
// or by auto-tap. Spells go on g.stack; playouts hand everything to the AI with toAI().
const SIGNETS = new Set(['Dimir Signet', 'Izzet Signet', 'Rakdos Signet']);

Game.prototype.availUnits = function () {
  const u = [];
  for (const L of this.lands) if (!L.tapped) u.push([this.landColors(L), 'L']);
  for (const p of this.perms) { const m = CARDS[p.n].mana; if (m && !p.tapped) for (const x of m) u.push([x, 'A']); }
  return u;
};
// what a source can add when you tap it: a list of choices, each a list of mana symbols
Game.prototype.tapChoices = function (src) {
  if (src.land) {
    const cols = this.landColors(src.land);
    return cols === 'C' ? [['C']] : [...cols].map((c) => [c]);
  }
  const n = src.perm.n, m = CARDS[n].mana;
  if (n === 'Sol Ring') return [['C', 'C']];
  if (SIGNETS.has(n)) { const [a, b] = m[0]; return [[a, a], [a, b], [b, b]]; }
  if (m[0] === 'C') return [['C']];
  return [...m[0]].map((c) => [c]);
};
Game.prototype.tapLand = function (idx, colors) {
  const L = this.lands[idx]; if (!L || L.tapped) return false;
  L.tapped = true; for (const c of colors) this.pool.push([c, 'L']);
  return true;
};
Game.prototype.tapRock = function (pidx, colors) {
  const p = this.perms[pidx]; if (!p || p.tapped || !CARDS[p.n].mana) return false;
  if (SIGNETS.has(p.n)) {               // signets need {1} to activate
    if (!this.pool.length) return false;
    let k = this.pool.findIndex((u) => u[0] === 'C'); if (k < 0) k = 0;
    this.pool.splice(k, 1);
  }
  p.tapped = true; for (const c of colors) this.pool.push([c, 'A']);
  return true;
};
// tap the fewest, least flexible sources that cover a cost (floating mana is used first)
Game.prototype.autoTap = function (gen, pips) {
  if (Game.solve(this.pool, gen, pips) !== null) return true;
  const ent = this.pool.map((u) => ({ u, src: null }));
  this.lands.forEach((L) => { if (!L.tapped) ent.push({ u: [this.landColors(L), 'L'], src: { land: L } }); });
  this.perms.forEach((p) => { const m = CARDS[p.n].mana; if (m && !p.tapped) for (const x of m) ent.push({ u: [x, 'A'], src: { perm: p } }); });
  const avail = ent.slice(), used = [];
  const fits = (e, pip) => e.u[0] !== 'C' && [...pip].some((c) => e.u[0].includes(c));
  const order = pips.slice().sort((a, b) => avail.filter((e) => fits(e, a)).length - avail.filter((e) => fits(e, b)).length);
  for (const pip of order) {
    let best = null;
    for (const e of avail) if (fits(e, pip) && (!best || (e.src ? 1 : 0) - (best.src ? 1 : 0) < 0 || ((!!e.src === !!best.src) && e.u[0].length < best.u[0].length))) best = e;
    if (!best) return false;
    avail.splice(avail.indexOf(best), 1); used.push(best);
  }
  avail.sort((a, b) => ((a.src ? 1 : 0) - (b.src ? 1 : 0)) || ((a.u[0] !== 'C') - (b.u[0] !== 'C')) || (a.u[0].length - b.u[0].length));
  if (avail.length < gen) return false;
  used.push(...avail.slice(0, gen));
  const done = new Set();
  for (const e of used) {
    if (!e.src) continue;
    const key = e.src.land || e.src.perm;
    if (done.has(key)) continue; done.add(key);
    if (e.src.land) { e.src.land.tapped = true; this.pool.push([this.landColors(e.src.land), 'L']); }
    else { e.src.perm.tapped = true; for (const x of CARDS[e.src.perm.n].mana) this.pool.push([x, 'A']); }
  }
  return Game.solve(this.pool, gen, pips) !== null;
};
Game.prototype.payH = function (gen, pips) {
  if (this.pay(gen, pips)) return true;
  if (!this.autoTap(gen, pips)) return false;
  return this.pay(gen, pips);
};
Game.prototype.canAfford = function (gen, pips) { return Game.solve(this.pool.concat(this.availUnits()), gen, pips) !== null; };
Game.prototype.toAI = function () {
  this.resolveAll();
  if (this.manual) {
    this.pool = this.pool.concat(this.availUnits());
    this.land_units_total = this.pool.filter((u) => u[1] === 'L').length;
    this.manual = false;
  }
};

// ---- the stack
Game.prototype.castH = function (n, zone, alt) {
  const d = CARDS[n];
  const [gen, p] = zone === 'fb' ? this.costOf(n, d.fb) : this.costOf(n, alt);
  if (!this.payH(gen, p)) return false;
  if (zone === 'hand') removeOne(this.hand, n);
  else if (zone === 'fb' || zone === 'kess') { removeOne(this.gy, n); if (zone === 'kess') { this.kess_used = true; this.inc(this.casts, 'Kess flashback: ' + n); } }
  this.inc(this.casts, n); this.A += d.salt;
  if (d.t !== 'C') this.onNoncreatureCast();
  if (this.oppCounters(n)) {
    if (n === NEK) this.nek_casts++; else if (zone === 'hand') this.gy.push(n);
    return true;
  }
  const id = ++this.sid;
  this.stack.push({ id, kind: 'spell', n, zone, overload: alt && n === 'Cyclonic Rift' });
  if ((d.t === 'I' || d.t === 'S') && this.copy_pending > 0) {
    this.copy_pending--; this.stack.push({ id: ++this.sid, kind: 'copy', n, of: id });
    this.log(`Galvanic Iteration copied ${n}.`);
  }
  return true;
};
Game.prototype.twincastH = function (targetId) {
  const [gen, p] = this.costOf('Twincast');
  if (!this.payH(gen, p)) return false;
  removeOne(this.hand, 'Twincast');
  this.inc(this.casts, 'Twincast'); this.A += CARDS['Twincast'].salt; this.onNoncreatureCast();
  if (this.oppCounters('Twincast')) { this.gy.push('Twincast'); return true; }
  this.stack.push({ id: ++this.sid, kind: 'spell', n: 'Twincast', zone: 'hand', target: targetId });
  return true;
};
Game.prototype.activateH = function (n) {
  if (n === "Jace's Archivist") {
    const pm = this.perms.find((q) => q.n === n);
    if (!pm || !this.payH(0, ['U'])) return false;
    pm.tapped = true;
  } else if (n === 'Magus of the Wheel') {
    if (!this.payH(1, ['R'])) return false;
    this.removePerm('Magus of the Wheel');
  } else if (n === 'Mikokoro, Center of the Sea') {
    const L = this.lands.find((x) => x.n === n && !x.tapped);
    if (!L) return false;
    L.tapped = true;
    if (!this.payH(2, [])) { L.tapped = false; return false; }
    this.mik_used = true;
  }
  this.inc(this.casts, n + ' (activation)');
  this.stack.push({ id: ++this.sid, kind: 'ability', n });
  return true;
};
Game.prototype.resolveTop = function () {
  const it = this.stack.pop(); if (!it) return;
  if (it.kind === 'ability') {
    if (it.n === "Jace's Archivist") this.doWheel('greatest');
    else if (it.n === 'Magus of the Wheel') this.doWheel('discard7');
    else { for (const i of this.living()) this.oppDraw(i, 1, 0); this.drawMe(1); }
  } else if (it.kind === 'copy') {
    const d = CARDS[it.n];
    if (d.role === 'wheel') this.doWheel(d.wk === 'timespiral' ? 'shuffle7' : d.wk);
    else if (d.role === 'ritual') this.pool.push(['B', 'X'], ['B', 'X'], ['B', 'X']);
    else if (d.role === 'removal') this.killOppThreat();
    else if (it.n === 'Cyclonic Rift') this.riftOverload();
  } else {
    const n = it.n, d = CARDS[n], ex = it.zone === 'fb' || it.zone === 'kess';
    if (n === 'Twincast') {
      const t = this.stack.find((x) => x.id === it.target);
      if (t) this.stack.push({ id: ++this.sid, kind: 'copy', n: t.n, of: t.id });
      this.gy.push(n);
    } else if (n === 'Galvanic Iteration') { this.copy_pending++; if (!ex) this.gy.push(n); }
    else if (n === 'Cyclonic Rift') { if (it.overload) this.riftOverload(); else this.killOppThreat(); this.gy.push(n); }
    else this.resolve(n, ex ? 'gy' : (it.zone === 'cmd' ? 'cmd' : 'hand_done'));
  }
  if (this.turn_over) this.stack = [];   // Day's Undoing exiles everything left on the stack
};
Game.prototype.resolveAll = function () { let k = 0; while (this.stack.length && k++ < 30) this.resolveTop(); };

// ---------------------------------------------------------------- your options
// Every option you can take right now: {key, label, card, kind, run(g)}.
// Costs are paid from floating mana; if that is short, auto-tap covers it (playouts always auto-tap).
function legalActions(g, opt = {}) {
  const acts = [];
  if (g.phase !== 'main') return acts;
  const hold = !!opt.hold;
  const stackOn = g.stack.length > 0;
  const after = (x) => { if (!hold) x.resolveAll(); };
  const add = (key, label, card, kind, run, note, cost) => acts.push({ key, label, card, kind, run, note, cost });
  const aff = (c, p) => g.canAfford(c, p);
  const fmt = (c, p) => (c ? `{${c}}` : '') + p.map((x) => x.length > 1 ? `{${x[0]}/${x[1]}}` : `{${x}}`).join('');
  const instant = (n) => CARDS[n] && CARDS[n].t === 'I';
  if (g.turn_over) { add('pass', 'End turn', null, 'pass', () => {}); return acts; }
  // miracle (first thing you do in the turn)
  if (!stackOn && g.miracle_ready && g.actions_this_turn === 0 && g.hand.includes('Reforge the Soul') && aff(1, ['R']))
    add('miracle', 'Cast Reforge the Soul for its miracle cost {1}{R}', 'Reforge the Soul', 'cast', (x) => { x.castH('Reforge the Soul', 'hand', [1, ['R']]); x.inc(x.casts, 'Reforge (miracle)'); after(x); }, null, [1, ['R']]);
  if (!stackOn && !g.land_played) {
    for (const n of uniq(g.hand.filter(isLand))) {
      const un = g.landUntapped(n), r = LANDS[n][1];
      let note = un ? 'enters untapped' : 'enters tapped';
      if (r === 'shock' && g.round <= 8) note = 'enters untapped, you pay 2 life';
      if (r === 'fetch') note = 'fetches a dual, you pay 1 life';
      add('land:' + n, `Play ${n}`, n, 'land', (x) => x.playLandNamed(n), note);
    }
  }
  if (!stackOn && !g.has(NEK)) { const [c, p] = g.costOf(NEK); if (aff(c, p)) add('nek', `Cast ${NEK} from the command zone`, NEK, 'cast', (x) => { x.castH(NEK, 'cmd'); after(x); }, null, [c, p]); }
  for (const n of uniq(g.hand)) {
    if (isLand(n) || !CARDS[n]) continue;
    const d = CARDS[n], r = d.role;
    if (['counter', 'protect', 'blank'].includes(r)) continue;
    if (stackOn && !instant(n)) continue;
    if (r === 'copy') {
      for (const t of g.stack) if (t.kind === 'spell' && ['I', 'S'].includes(CARDS[t.n].t) && t.n !== 'Twincast' && aff(...g.costOf('Twincast')))
        add('tw:' + t.id, `Cast Twincast copying ${t.n}`, n, 'cast', (x) => { x.twincastH(t.id); after(x); }, null, g.costOf('Twincast'));
      continue;
    }
    if (r === 'rift') {
      if (aff(6, ['U'])) add('rift', 'Overload Cyclonic Rift: bounce all their nonland permanents to hand', n, 'cast', (x) => { x.castH(n, 'hand', [6, ['U']]); after(x); }, null, [6, ['U']]);
      continue;
    }
    if (g.has(n) && 'CAEP'.includes(d.t)) continue;
    const [c, p] = g.costOf(n);
    if (!aff(c, p)) continue;
    let label = `Cast ${n}`;
    if (r === 'galvanic') label = 'Cast Galvanic Iteration (copies your next instant or sorcery this turn)';
    if (r === 'ritual') label = 'Cast Dark Ritual (add {B}{B}{B})';
    add('c:' + n, label, n, 'cast', (x) => { x.castH(n, 'hand'); after(x); }, null, [c, p]);
  }
  // flashback and Kess
  if (!stackOn && g.gy.includes('Echo of Eons')) { const [c, p] = g.costOf('Echo of Eons', CARDS['Echo of Eons'].fb); if (aff(c, p)) add('fb:echo', 'Flash back Echo of Eons {2}{U}', 'Echo of Eons', 'cast', (x) => { x.castH('Echo of Eons', 'fb'); after(x); }, null, [c, p]); }
  if (g.gy.includes('Galvanic Iteration')) { const [c, p] = g.costOf('Galvanic Iteration', CARDS['Galvanic Iteration'].fb); if (aff(c, p)) add('fb:galv', 'Flash back Galvanic Iteration {1}{U}{R}', 'Galvanic Iteration', 'cast', (x) => { x.castH('Galvanic Iteration', 'fb'); after(x); }, null, [c, p]); }
  if (g.has('Kess, Dissident Mage') && !g.kess_used) {
    for (const n of uniq(g.gy)) {
      const d = CARDS[n]; if (!d || !(d.t === 'I' || d.t === 'S')) continue;
      if (['counter', 'protect', 'copy', 'rift'].includes(d.role) || n === 'Echo of Eons') continue;
      if (stackOn && d.t !== 'I') continue;
      const [c, p] = g.costOf(n); if (!aff(c, p)) continue;
      add('k:' + n, `Kess: recast ${n} from your graveyard`, n, 'cast', (x) => { x.castH(n, 'kess'); after(x); }, null, [c, p]);
    }
  }
  // activated abilities (instant speed)
  for (const n of ["Jace's Archivist", 'Magus of the Wheel']) {
    const pm = g.perms.find((p) => p.n === n);
    if (!pm || pm.tapped || (pm.sick && !g.haste())) continue;
    if (n === "Jace's Archivist" && aff(0, ['U'])) add('a:arch', "Activate Jace's Archivist {U}: everyone discards and draws", n, 'activate', (x) => { x.activateH(n); after(x); }, null, [0, ['U']]);
    if (n === 'Magus of the Wheel' && aff(1, ['R'])) add('a:magus', 'Activate Magus of the Wheel {1}{R}: everyone discards and draws 7', n, 'activate', (x) => { x.activateH(n); after(x); }, null, [1, ['R']]);
  }
  const miko = g.lands.find((L) => L.n === 'Mikokoro, Center of the Sea' && !L.tapped);
  if (miko && !g.mik_used) {
    const others = g.pool.concat(g.availUnits()).length - 1;
    if (others >= 2) add('a:miko', 'Activate Mikokoro {2}, tap: each player draws a card', 'Mikokoro, Center of the Sea', 'activate', (x) => { x.activateH('Mikokoro, Center of the Sea'); after(x); }, null, [2, []]);
  }
  if (stackOn) {
    const top = g.stack[g.stack.length - 1];
    add('resolve', `Let ${top.kind === 'copy' ? 'the copy of ' + top.n : top.n} resolve`, null, 'resolve', (x) => x.resolveTop());
    if (g.stack.length > 1) add('resolveall', 'Let everything resolve', null, 'resolve', (x) => x.resolveAll());
  } else add('pass', 'End turn', null, 'pass', () => {});
  return acts;
}
// apply one choice (yours, or the same choice inside a playout)
function applyAction(g, act) {
  if (act.kind === 'pass') { g.endMyTurn(); return; }
  try { act.run(g); g.actions_this_turn++; if (act.key !== 'miracle' && act.kind !== 'resolve') g.miracle_ready = false; }
  catch (e) { g.finish(e); }
}

if (typeof module !== 'undefined') module.exports = { Game, legalActions, applyAction, RNG, CARDS, LANDS, NEK, isLand, Win, Lose };

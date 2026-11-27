// Nekusar trainer engine: a JavaScript port of sim.py, split into turn steps so a
// person can make the main-phase decisions while the AI plays everything else.
const CARDS = DATA.CARDS, LANDS = DATA.LANDS, BASICS = new Set(DATA.BASICS);
const NEK = 'Nekusar, the Mindrazer';
const WIZ = new Set(Object.keys(CARDS).filter((n) => CARDS[n].wiz));
const isLand = (c) => Object.prototype.hasOwnProperty.call(LANDS, c);
const cost0 = (c) => CARDS[c].g + CARDS[c].pips.length;

class Win extends Error {}
class Lose extends Error { constructor(r) { super(r); this.reason = r; } }

// small, clonable PRNG (mulberry32)
class RNG {
  constructor(seed) { this.s = (seed >>> 0) || 1; }
  random() {
    let t = (this.s = (this.s + 0x6D2B79F5) >>> 0);
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  }
  randrange(n) { return Math.floor(this.random() * n); }
  choice(a) { return a[this.randrange(a.length)]; }
  shuffle(a) { for (let i = a.length - 1; i > 0; i--) { const j = this.randrange(i + 1); const t = a[i]; a[i] = a[j]; a[j] = t; } return a; }
  clone() { const r = new RNG(1); r.s = this.s; return r; }
}

function removeOne(arr, x) { const i = arr.indexOf(x); if (i >= 0) { arr.splice(i, 1); return true; } return false; }
function uniq(arr) { return [...new Set(arr)]; }

const BASE = Object.assign({}, DATA.BASE);

class Game {
  constructor(deck, P, seed, opts = {}) {
    this.P = Object.assign({}, BASE, P);
    this.mode = this.P.mode;
    this.rng = new RNG(seed);
    this.eval = false;
    this.autoRitual = true;
    this.lib = this.rng.shuffle(deck.slice());
    this.hand = []; this.gy = [];
    this.lands = []; this.perms = [];
    this.tokens = 0; this.trance = false; this.locusts = 0;
    this.nek_casts = 0; this.life = 40;
    this.opp_life = [40, 40, 40]; this.opp_hand = [7, 7, 7];
    this.opp_lands = [0, 0, 0]; this.opp_power = [0, 0, 0];
    this.lost_turn = [0, 0, 0]; this.drawn_turn = [0, 0, 0];
    this.round = 0; this.seat = this.rng.randrange(4); this.s = 0;
    this.my_active = false; this.pool = []; this.land_units_total = 0;
    this.A = 0; this.bloodchief = 0;
    this.first_draw_done = true; this.miracle_ready = false; this.kess_used = false;
    this.turn_over = false; this.land_played = false; this.mik_used = false;
    this.copy_pending = 0; this.actions_this_turn = 0;
    this.open_mana = 0; this.nek_first = null; this.my_draws = 0;
    this.manual = false; this.stack = []; this.sid = 0;
    this.dmg = {}; this.casts = {}; this.removed = {}; this.saves = {};
    this.events = null;           // set to [] to collect a readable log
    this.phase = 'mull';           // mull -> main -> over
    this.result = null;
    this.mulls = 0;
    if (opts.mull === 'ai') this.aiMulligan();
  }

  // ------------------------------------------------------------ cloning
  clone(evalMode = true) {
    const g = Object.create(Game.prototype);
    Object.assign(g, this);
    for (const k of ['lib', 'hand', 'gy', 'pool', 'opp_life', 'opp_hand', 'opp_lands', 'opp_power', 'lost_turn', 'drawn_turn'])
      g[k] = this[k].slice();
    g.pool = this.pool.map((u) => u.slice());
    g.lands = this.lands.map((x) => Object.assign({}, x));
    g.stack = this.stack.map((x) => Object.assign({}, x));
    g.perms = this.perms.map((x) => Object.assign({}, x));
    g.dmg = Object.assign({}, this.dmg); g.casts = Object.assign({}, this.casts);
    g.removed = Object.assign({}, this.removed); g.saves = Object.assign({}, this.saves);
    g.rng = this.rng.clone();
    g.eval = evalMode;
    g.events = null;
    return g;
  }
  // a playout copy: hidden information (library order, future randomness) is re-rolled
  rollout(seed) {
    const g = this.clone(false);
    g.rng = new RNG(seed * 2654435761 + 12345);
    g.rng.shuffle(g.lib);
    g.autoRitual = true;
    return g;
  }

  inc(map, k, v = 1) { map[k] = (map[k] || 0) + v; }
  log(msg) { if (this.events) this.events.push(msg); }

  // ------------------------------------------------------------ mulligan
  drawOpening() { this.hand = []; for (let i = 0; i < 7; i++) this.hand.push(this.lib.pop()); }
  aiMulligan() {
    let attempt;
    for (attempt = 0; attempt < 3; attempt++) {
      this.drawOpening();
      const nl = this.hand.filter(isLand).length;
      if ((nl >= 2 && nl <= 5) || attempt === 2) break;
      this.lib.push(...this.hand); this.hand = []; this.rng.shuffle(this.lib);
    }
    if (attempt === 2) {
      let worst = null, wv = -9;
      for (const c of this.hand) { const v = isLand(c) ? -1 : cost0(c); if (v > wv) { wv = v; worst = c; } }
      removeOne(this.hand, worst); this.lib.unshift(worst);
    }
    this.mulls = attempt;
  }
  // human mulligan: shuffle back, draw 7; the 2nd+ mulligan needs cards put on the bottom
  humanMulligan() {
    this.lib.push(...this.hand); this.hand = []; this.rng.shuffle(this.lib);
    this.drawOpening(); this.mulls += 1;
    return Math.max(0, this.mulls - 1); // cards to bottom (first mulligan is free)
  }
  bottom(card) { removeOne(this.hand, card); this.lib.unshift(card); }

  // ------------------------------------------------------------ basics
  has(n) { for (const p of this.perms) if (p.n === n) return true; return false; }
  living() { const L = []; for (let i = 0; i < 3; i++) if (this.opp_life[i] > 0) L.push(i); return L; }
  checkWin() { if (this.opp_life.every((l) => l <= 0)) throw new Win(); }
  hit(i, amt, src) {
    if (amt <= 0 || this.opp_life[i] <= 0) return;
    const extra = (this.my_active && this.has('Bloodletter of Aclazotz')) ? amt : 0;
    const d = Math.min(amt, this.opp_life[i]);
    const d2 = Math.min(amt + extra, this.opp_life[i]) - d;
    this.opp_life[i] -= amt + extra; this.lost_turn[i] += amt + extra;
    this.inc(this.dmg, src, d);
    if (d2) this.inc(this.dmg, 'Bloodletter of Aclazotz', d2);
    if (this.opp_life[i] <= 0) this.checkWin();
  }
  loseLife(a) { this.life -= a; if (this.life <= 0 && !this.eval) throw new Lose('died'); }
  wizardCount() { let n = this.tokens; for (const p of this.perms) if (WIZ.has(p.n)) n++; return n; }
  redPerm() { return this.perms.some((p) => CARDS[p.n].red); }
  ping(i, src, wizard = false) {
    const d = (wizard && this.trance) ? 2 : 1;
    this.hit(i, d, src);
    if (d === 1 && this.has('Ghyrson Starn, Kelermorph')) this.hit(i, 2, 'Ghyrson Starn, Kelermorph');
  }
  perDrawEst(i) {
    const one = this.has('Ghyrson Starn, Kelermorph') ? 3 : 1;
    let v = 0;
    if (this.has(NEK)) v += (this.has('Harmonic Prodigy') ? 2 : 1) * (this.trance ? 2 : one);
    for (const n of ['Underworld Dreams', 'Spiteful Visions', 'Fate Unraveler', 'Razorkin Needlehead']) if (this.has(n)) v += one;
    if (this.has('Kederekt Parasite') && this.redPerm()) v += one;
    if (this.has('Sheoldred, the Apocalypse')) v += 2;
    if (this.has('Scrawling Crawler')) v += 1;
    if (this.has('Ob Nixilis, the Hate-Twisted')) v += 2;
    if (this.has('Phyrexian Tyranny')) v += 1.5;
    return v;
  }

  // ------------------------------------------------------------ drawing
  oppDraw(i, n, payCap = 0, exempt = 0) {
    if (n <= 0 || this.opp_life[i] <= 0) return;
    this.opp_hand[i] += n; this.drawn_turn[i] += n;
    const nek = this.has(NEK), trig = this.has('Harmonic Prodigy') ? 2 : 1;
    const pingers = ['Underworld Dreams', 'Spiteful Visions', 'Fate Unraveler', 'Razorkin Needlehead'].filter((s) => this.has(s));
    if (this.has('Kederekt Parasite') && this.redPerm()) pingers.push('Kederekt Parasite');
    const sheol = this.has('Sheoldred, the Apocalypse'), scrawl = this.has('Scrawling Crawler');
    const ob = this.has('Ob Nixilis, the Hate-Twisted'), tyr = this.has('Phyrexian Tyranny'), bow = this.has('Orcish Bowmasters');
    if (!(nek || pingers.length || sheol || scrawl || ob || tyr || bow)) return;
    for (let k = 0; k < n; k++) {
      if (this.opp_life[i] <= 0) return;
      if (nek) for (let t = 0; t < trig; t++) this.ping(i, NEK, true);
      for (const s of pingers) this.ping(i, s);
      if (bow && k >= exempt) this.ping(i, 'Orcish Bowmasters');
      if (sheol) this.hit(i, 2, 'Sheoldred, the Apocalypse');
      if (scrawl) this.hit(i, 1, 'Scrawling Crawler');
      if (ob) this.hit(i, 2, 'Ob Nixilis, the Hate-Twisted');
      if (tyr) { if (payCap > 0) payCap--; else this.hit(i, 2, 'Phyrexian Tyranny'); }
    }
  }
  drawMe(n) {
    for (let k = 0; k < n; k++) {
      if (!this.lib.length) { if (this.eval) return; throw new Lose('decked'); }
      const c = this.lib.pop(); this.hand.push(c); this.my_draws++;
      if (this.my_active && !this.first_draw_done) {
        this.first_draw_done = true;
        if (c === 'Reforge the Soul') this.miracle_ready = true;
      }
      if (this.has('Psychosis Crawler')) for (const i of this.living()) this.ping(i, 'Psychosis Crawler');
      if (this.has('Spiteful Visions')) this.loseLife(1);
      if (this.has('Sheoldred, the Apocalypse')) this.life += 2;
      if (this.has('Phyrexian Tyranny')) {
        if (this.my_active && this.life <= 8 && this.pool.length >= 2) this.pool = this.pool.slice(2);
        else this.loseLife(2);
      }
      if (this.has('The Locust God')) this.locusts++;
    }
  }
  oppDiscard(i, n) {
    if (n <= 0 || this.opp_life[i] <= 0) return;
    this.opp_hand[i] -= n;
    const meg = this.has('Megrim'), car = this.has("Liliana's Caress");
    const blood = this.bloodchief >= 3 && this.has('Bloodchief Ascension'), waste = this.has('Waste Not');
    for (let k = 0; k < n; k++) {
      if (this.opp_life[i] <= 0) return;
      if (meg) this.hit(i, 2, 'Megrim');
      if (car) this.hit(i, 2, "Liliana's Caress");
      if (blood) { this.hit(i, 2, 'Bloodchief Ascension'); this.life += 2; }
      if (waste) {
        const r = this.rng.random();
        if (r < 0.38) { if (this.my_active) this.pool.push(['B', 'X'], ['B', 'X']); }
        else if (r >= 0.68) this.drawMe(1);
      }
    }
  }
  oppToGy(i, n) {
    if (this.bloodchief >= 3 && this.has('Bloodchief Ascension'))
      for (let k = 0; k < n; k++) { this.hit(i, 2, 'Bloodchief Ascension'); this.life += 2; }
  }

  // ------------------------------------------------------------ mana
  landColors(L) {
    const cols = LANDS[L.n][0];
    if (L.n === 'Hidden Lair' && !(this.lands.some((x) => BASICS.has(x.n)) || L.entered === this.round)) return 'C';
    return cols;
  }
  costOf(name, alt) {
    const d = CARDS[name];
    let g = alt ? alt[0] : d.g; const pips = alt ? alt[1] : d.pips;
    if (name === NEK && !alt) g += 2 * this.nek_casts;
    if (d.act && !alt) g = Math.max(0, 8 - this.creatureCount());
    if (this.has('Nightscape Familiar') && (d.red || d.blue) && 'CAEISP'.includes(d.t)) g = Math.max(0, g - 1);
    return [g, pips];
  }
  creatureCount() {
    let mine = this.tokens; for (const p of this.perms) if (CARDS[p.n].t === 'C') mine++;
    return mine + this.opp_power.reduce((a, p) => a + Math.floor(p / 2), 0);
  }
  static solve(pool, g, pips, reserve = 0) {
    const avail = pool.slice();
    const sup = (p) => avail.filter((u) => [...p].some((c) => u[0].includes(c))).length;
    const order = pips.slice().sort((a, b) => sup(a) - sup(b));
    for (const pip of order) {
      let best = -1;
      for (let k = 0; k < avail.length; k++) {
        const u = avail[k];
        if (u[0] !== 'C' && [...pip].some((c) => u[0].includes(c)) && (best < 0 || u[0].length < avail[best][0].length)) best = k;
      }
      if (best < 0) return null;
      avail.splice(best, 1);
    }
    if (avail.length - reserve < g) return null;
    avail.sort((a, b) => ((a[0] !== 'C') - (b[0] !== 'C')) || (a[0].length - b[0].length));
    return avail.slice(g);
  }
  canPay(g, pips, reserve = 0) { return Game.solve(this.pool, g, pips, reserve) !== null; }
  pay(g, pips, reserve = 0) { const r = Game.solve(this.pool, g, pips, reserve); if (r === null) return false; this.pool = r; return true; }
  kessOk(n) { return this.my_active && !this.kess_used && this.gy.includes(n) && this.has('Kess, Dissident Mage'); }
  kessTake(n) { removeOne(this.gy, n); this.kess_used = true; this.inc(this.casts, 'Kess flashback: ' + n); }
  ritualHelp(g, pips, reserve = 0) {
    if (this.pay(g, pips, reserve)) return true;
    if (!this.autoRitual) return false;
    for (const src of ['hand', 'kess']) {
      if (src === 'hand' && !this.hand.includes('Dark Ritual')) continue;
      if (src === 'kess' && !this.kessOk('Dark Ritual')) continue;
      let trial = Game.solve(this.pool, 0, ['B']);
      if (trial === null) continue;
      trial = trial.concat([['B', 'X'], ['B', 'X'], ['B', 'X']]);
      if (Game.solve(trial, g, pips, reserve) === null) continue;
      if (src === 'hand') { removeOne(this.hand, 'Dark Ritual'); this.gy.push('Dark Ritual'); } else this.kessTake('Dark Ritual');
      this.inc(this.casts, 'Dark Ritual'); this.A += CARDS['Dark Ritual'].salt; this.onNoncreatureCast();
      this.pool = trial;
      return this.pay(g, pips, reserve);
    }
    return false;
  }

  // ------------------------------------------------------------ archenemy
  pMe() {
    const k = this.living().length; if (!k) return 0;
    if (this.mode === 'flat') return 1 / k;
    const S = this.P.salt_rate * this.round + 0.5;
    return this.A > 0 ? this.A / (this.A + (k - 1) * S) : 0.05;
  }
  aggroMult() { return this.pMe() * this.living().length; }

  // ------------------------------------------------------------ threats
  threat(n) {
    let t = CARDS[n].threat;
    if (n === 'Harmonic Prodigy' && !this.has(NEK)) t = 2;
    if (n === 'Kederekt Parasite' && !this.redPerm()) t = 1;
    if (n === 'Bloodchief Ascension' && this.bloodchief >= 3) t = 6;
    if (n === 'Kuja, Genome Sorcerer' && this.trance) t = 8;
    return t;
  }
  protectedSet() {
    const neq = this.perms.filter((p) => CARDS[p.n].role === 'equip').length;
    if (!neq) return new Set();
    const cr = this.perms.filter((p) => CARDS[p.n].t === 'C').map((p) => p.n).sort((a, b) => this.threat(b) - this.threat(a));
    return new Set(cr.slice(0, neq));
  }
  haste() { return this.perms.some((p) => CARDS[p.n].role === 'equip'); }
  removePerm(n) {
    const k = this.perms.findIndex((p) => p.n === n);
    if (k >= 0) this.perms.splice(k, 1);
    if (n === NEK) return;
    if (n === 'Kuja, Genome Sorcerer') this.trance = false;
    this.gy.push(n);
  }
  wipeCreatures() {
    for (const p of this.perms.slice()) if (CARDS[p.n].t === 'C') this.removePerm(p.n);
    this.tokens = 0; this.trance = false; this.locusts = 0;
  }

  // ------------------------------------------------------------ casting
  keySpell(n) { const d = CARDS[n]; return d.role === 'commander' || d.role === 'wheel' || d.threat >= 5; }
  held(roles) { return this.hand.filter((c) => CARDS[c] && roles.includes(CARDS[c].role)); }
  reserve() {
    if (!this.P.hold_up || this.mode === 'goldfish') return 0;
    if (!(this.has(NEK) || this.perms.reduce((a, p) => a + this.threat(p.n), 0) >= 12)) return 0;
    const hc = this.held(['counter']); if (!hc.length) return 0;
    return Math.min(...hc.map(cost0));
  }
  onNoncreatureCast() {
    if (!this.tokens) return;
    const trig = this.has('Harmonic Prodigy') ? 2 : 1;
    for (const i of this.living()) for (let k = 0; k < this.tokens * trig; k++) this.ping(i, 'Kuja, Genome Sorcerer', true);
  }
  oppCounters(n) {
    if (this.eval || this.mode === 'goldfish' || this.round < 3 || !this.keySpell(n)) return false;
    const m = this.aggroMult();
    for (const i of this.living()) {
      if (this.rng.random() < this.P.p_counter * m) {
        for (const c of this.held(['counter'])) {
          if (this.pay(CARDS[c].g, CARDS[c].pips)) {
            removeOne(this.hand, c); this.gy.push(c); this.inc(this.casts, c); this.A += CARDS[c].salt;
            this.log(`An opponent tried to counter ${n}; you countered back with ${c}.`);
            return false;
          }
        }
        for (const c of uniq(this.gy).filter((x) => CARDS[x] && CARDS[x].role === 'counter')) {
          if (this.kessOk(c) && this.pay(CARDS[c].g, CARDS[c].pips)) {
            this.kessTake(c); this.inc(this.casts, c); this.A += CARDS[c].salt;
            this.log(`An opponent tried to counter ${n}; Kess recast ${c} to counter back.`);
            return false;
          }
        }
        this.log(`Opponent ${i + 1} countered ${n}.`);
        return true;
      }
    }
    return false;
  }
  consumeCopy(n) {
    const d = CARDS[n];
    if (this.copy_pending > 0 && (d.t === 'I' || d.t === 'S')) { this.copy_pending--; return 1; }
    return 0;
  }
  cast(n, zone = 'hand', alt = null, reserve = 0) {
    const [g, pips] = this.costOf(n, alt);
    if (!this.ritualHelp(g, pips, reserve)) return false;
    if (zone === 'hand') removeOne(this.hand, n); else if (zone === 'gy') removeOne(this.gy, n);
    this.inc(this.casts, n); this.A += CARDS[n].salt;
    const d = CARDS[n];
    if (d.t !== 'C') this.onNoncreatureCast();
    const copies = this.consumeCopy(n);
    if (this.oppCounters(n)) {
      if (n === NEK) this.nek_casts++; else if (zone !== 'gy') this.gy.push(n);
      return true;
    }
    for (let k = 0; k < copies; k++) this.resolveCopy(n);
    this.resolve(n, zone);
    return true;
  }
  resolveCopy(n) {
    const r = CARDS[n].role;
    if (r === 'removal') this.killOppThreat();
    if (r === 'ritual') this.pool.push(['B', 'X'], ['B', 'X'], ['B', 'X']);
  }
  resolve(n, zone) {
    const d = CARDS[n], r = d.role;
    if (n === NEK) { this.nek_casts++; if (this.nek_first === null) this.nek_first = this.round; }
    if ('CAEP'.includes(d.t)) {
      this.perms.push({ n, sick: true });
      if (n === 'Orcish Bowmasters') { const L = this.living(); if (L.length) this.ping(L.reduce((a, b) => this.opp_life[b] < this.opp_life[a] ? b : a), 'Orcish Bowmasters'); }
      if (r === 'rock' && !this.manual) for (const m of d.mana) this.pool.push([m, 'A']);
      if (n === 'Whirlpool Warrior') this.doWheel('me_shuffle');
      return;
    }
    let exile = zone === 'gy';
    if (r === 'wheel') {
      this.doWheel(d.wk);
      if (n === 'Time Spiral') { this.untapLands(6); exile = true; }
    } else if (r === 'removal') this.killOppThreat();
    else if (r === 'wipe') {
      if (n === 'Toxic Deluge') this.loseLife(4);
      this.opp_power = [0, 0, 0]; this.wipeCreatures();
    } else if (r === 'ritual') this.pool.push(['B', 'X'], ['B', 'X'], ['B', 'X']);
    if (!exile) this.gy.push(n);
  }
  untapLands(k) {
    if (this.manual) { let n = k; for (const L of this.lands) if (L.tapped && n > 0) { L.tapped = false; n--; } return; }
    const used = this.land_units_total - this.pool.filter((u) => u[1] === 'L').length;
    const cols = this.lands.map((L) => this.landColors(L)).sort((a, b) => b.length - a.length);
    for (const c of cols.slice(0, Math.min(k, used))) this.pool.push([c, 'L']);
  }
  killOppThreat() {
    const L = this.living(); if (!L.length) return;
    const i = L.reduce((a, b) => this.opp_power[b] > this.opp_power[a] ? b : a);
    this.opp_power[i] = Math.max(0, this.opp_power[i] - 4);
  }

  // ------------------------------------------------------------ wheels
  doWheel(kind) {
    const L = this.living();
    const cap = (i) => (this.opp_lands[i] >= 4 ? 1 : 0);
    if (['greatest', 'minus1', 'discard7', 'incendiary'].includes(kind)) {
      const myN = this.hand.length; this.gy.push(...this.hand); this.hand = [];
      const ns = {}; for (const i of L) ns[i] = this.opp_hand[i];
      for (const i of L) this.oppDiscard(i, ns[i]);
      if (kind === 'greatest') {
        const N = Math.max(myN, ...L.map((i) => ns[i]));
        this.drawMe(N); for (const i of L) this.oppDraw(i, N, cap(i));
      } else if (kind === 'minus1') {
        this.drawMe(Math.max(0, myN - 1)); for (const i of L) this.oppDraw(i, Math.max(0, ns[i] - 1), cap(i));
      } else if (kind === 'discard7') {
        this.drawMe(7); for (const i of L) this.oppDraw(i, 7, cap(i));
      } else {
        this.drawMe(myN); for (const i of L) this.oppDraw(i, ns[i], cap(i));
        const L2 = this.living();
        if (L2.length) this.hit(L2.reduce((a, b) => this.opp_life[b] < this.opp_life[a] ? b : a), 4, 'Incendiary Command');
      }
    } else if (kind === 'shuffle_same' || kind === 'me_shuffle') {
      const myN = this.hand.length; this.lib.push(...this.hand); this.hand = []; this.rng.shuffle(this.lib);
      this.drawMe(myN);
      if (kind === 'shuffle_same') for (const i of L) { const h = this.opp_hand[i]; this.opp_hand[i] = 0; this.oppDraw(i, h, cap(i)); }
    } else if (kind === 'shuffle7' || kind === 'timespiral') {
      this.lib.push(...this.hand, ...this.gy); this.hand = []; this.gy = []; this.rng.shuffle(this.lib);
      this.drawMe(7);
      for (const i of L) { this.opp_hand[i] = 0; this.oppDraw(i, 7, cap(i)); }
    } else if (kind === 'psyche') {
      const metal = this.perms.filter((p) => CARDS[p.n].t === 'A').length >= 3;
      const myN = this.hand.length; this.lib.push(...this.hand); this.hand = []; this.rng.shuffle(this.lib);
      this.drawMe(myN);
      for (const i of L) {
        const h = this.opp_hand[i]; this.opp_hand[i] = 0; this.oppDraw(i, h, cap(i));
        if (metal) this.hit(i, this.drawn_turn[i], 'Molten Psyche');
      }
    } else if (kind === 'daysundo') {
      this.doWheel('shuffle7'); this.turn_over = true;
    } else if (kind === 'inquiry') {
      this.drawMe(3);
      for (let k = 0; k < Math.min(3, this.hand.length); k++) this.gy.push(this.hand.splice(this.rng.randrange(this.hand.length), 1)[0]);
      for (const i of L) { this.oppDraw(i, 3, cap(i)); this.oppDiscard(i, Math.min(3, this.opp_hand[i])); }
    } else if (kind === 'skeins') {
      this.drawMe(2); for (const i of L) this.oppDraw(i, 2, cap(i));
    } else if (kind === 'wnd') {
      for (const i of L) { this.oppDiscard(i, this.opp_hand[i]); this.oppDraw(i, 7, cap(i)); }
      this.drawMe(1);
    } else if (kind === 'khorvath') {
      const myN = this.hand.length; this.gy.push(...this.hand); this.hand = [];
      this.drawMe(myN + 1);
      const discVal = 2 * ((this.has('Megrim') ? 1 : 0) + (this.has("Liliana's Caress") ? 1 : 0) + ((this.bloodchief >= 3 && this.has('Bloodchief Ascension')) ? 1 : 0));
      for (const i of L) {
        const h = this.opp_hand[i];
        const friend = (h + 1) * this.perDrawEst(i) + h * discVal;
        if (friend > h) { this.oppDiscard(i, h); this.oppDraw(i, h + 1, cap(i)); }
        else this.hit(i, h, "Khorvath's Fury");
      }
    }
  }
  riftOverload() { for (const i of this.living()) { this.opp_hand[i] += 2 + Math.floor(this.opp_power[i] / 2); this.opp_power[i] = 0; } }

  wheelActions() {
    const base = [];
    for (const c of uniq(this.hand).sort()) if (CARDS[c] && CARDS[c].role === 'wheel') base.push(['hand', c]);
    if (this.gy.includes('Echo of Eons')) base.push(['fb', 'Echo of Eons']);
    if (this.has('Kess, Dissident Mage') && !this.kess_used)
      for (const c of uniq(this.gy).sort()) if (CARDS[c] && CARDS[c].role === 'wheel' && c !== 'Echo of Eons') base.push(['kess', c]);
    for (const n of ["Jace's Archivist", 'Magus of the Wheel'])
      if (this.perms.some((p) => p.n === n && (!p.sick || this.haste()))) base.push(['act', n]);
    if (!base.length) return [];
    const extras = [null];
    if (this.hand.includes('Twincast')) extras.push('twincast');
    if (this.hand.includes('Galvanic Iteration')) extras.push('galvanic_hand');
    if (this.gy.includes('Galvanic Iteration')) extras.push('galvanic_fb');
    if (this.hand.includes('Cyclonic Rift')) extras.push('rift');
    const acts = [];
    for (const b of base) for (const e of extras) { if (e && b[0] === 'act' && e !== 'rift') continue; acts.push([b, e]); }
    return acts;
  }
  runAction(act, reserve = 0) {
    const [[zone, n], ex] = act;
    if (ex === 'rift') {
      if (!this.ritualHelp(6, ['U'], reserve)) return false;
      removeOne(this.hand, 'Cyclonic Rift'); this.gy.push('Cyclonic Rift');
      this.inc(this.casts, 'Cyclonic Rift'); this.A += CARDS['Cyclonic Rift'].salt; this.onNoncreatureCast();
      this.riftOverload();
    }
    let copies = 0;
    if (ex === 'galvanic_hand' || ex === 'galvanic_fb') {
      const z = ex === 'galvanic_hand' ? 'hand' : 'gy';
      const [g, p] = this.costOf('Galvanic Iteration', z === 'hand' ? null : CARDS['Galvanic Iteration'].fb);
      if (!this.ritualHelp(g, p, reserve)) return false;
      removeOne(z === 'hand' ? this.hand : this.gy, 'Galvanic Iteration');
      if (z === 'hand') this.gy.push('Galvanic Iteration');
      this.inc(this.casts, 'Galvanic Iteration'); this.A += CARDS['Galvanic Iteration'].salt; this.onNoncreatureCast();
      copies = 1;
    }
    if (zone === 'act') {
      if (n === "Jace's Archivist") {
        if (!this.pay(0, ['U'], reserve) || !this.has(n)) return false;
        const p = this.perms.find((q) => q.n === n); if (p) p.tapped = true;
        this.doWheel('greatest');
      } else {
        if (!this.pay(1, ['R'], reserve)) return false;
        this.removePerm('Magus of the Wheel'); this.doWheel('discard7');
      }
      this.inc(this.casts, n + ' (activation)');
      return true;
    }
    const d = CARDS[n];
    const [g, p] = zone === 'fb' ? this.costOf(n, d.fb) : this.costOf(n);
    if (ex === 'twincast') {
      const [tg, tp] = this.costOf('Twincast');
      if (Game.solve(this.pool, g + tg, p.concat(tp), reserve) === null && !(this.autoRitual && this.hand.includes('Dark Ritual'))) return false;
    }
    if (!this.ritualHelp(g, p, reserve)) return false;
    if (zone === 'hand') removeOne(this.hand, n);
    else { removeOne(this.gy, n); if (zone === 'kess') { this.kess_used = true; this.inc(this.casts, 'Kess flashback: ' + n); } }
    this.inc(this.casts, n); this.A += d.salt; this.onNoncreatureCast();
    copies += this.consumeCopy(n);
    if (ex === 'twincast' && this.hand.includes('Twincast')) {
      const [tg, tp] = this.costOf('Twincast');
      if (this.ritualHelp(tg, tp, reserve)) {
        removeOne(this.hand, 'Twincast'); this.gy.push('Twincast');
        this.inc(this.casts, 'Twincast'); this.A += CARDS['Twincast'].salt; this.onNoncreatureCast();
        copies++;
      }
    }
    if (this.oppCounters(n)) { if (zone === 'hand') this.gy.push(n); return true; }
    for (let k = 0; k < copies; k++) this.doWheel(d.wk !== 'timespiral' ? d.wk : 'shuffle7');
    this.resolve(n, (zone === 'fb' || zone === 'kess') ? 'gy' : 'hand_done');
    return true;
  }
  evaluate(act, reserve = 0) {
    const c = this.clone(true);
    const before = this.opp_life.reduce((a, l) => a + Math.max(0, l), 0);
    const h0 = this.hand.length;
    let ok;
    try { ok = c.runAction(act, reserve); }
    catch (e) {
      if (e instanceof Win) return { ok: true, lethal: true, dmg: before, gain: 0, mana: this.pool.length - c.pool.length };
      if (e instanceof Lose) return { ok: false };
      throw e;
    }
    if (!ok) return { ok: false };
    const after = c.opp_life.reduce((a, l) => a + Math.max(0, l), 0);
    return { ok: true, lethal: false, dmg: before - after, gain: c.hand.length - h0, mana: this.pool.length - c.pool.length, selfdmg: this.life - c.life };
  }

  // ------------------------------------------------------------ lands
  landUntapped(n) {
    const rule = LANDS[n][1];
    const types = this.lands.map((L) => LANDS[L.n][2]).join('');
    const nb = this.lands.filter((L) => BASICS.has(L.n)).length;
    if (rule === 'u' || rule === 'lair') return true;
    if (rule === 'tapped') return false;
    if (rule === 'fast') return this.lands.length <= 2;
    if (rule.startsWith('check:')) return [...rule.slice(6)].some((t) => types.includes(t));
    if (rule.startsWith('reveal:')) { const want = rule.slice(7); return this.hand.some((c) => isLand(c) && c !== n && [...want].some((t) => LANDS[c][2].includes(t))); }
    if (rule === 'basics2') return nb >= 2;
    return true;
  }
  aiPickLand() {
    const lands = this.hand.filter(isLand); if (!lands.length) return null;
    let need = false; const size = this.pool.length;
    for (const c of this.hand) if (CARDS[c] && !['counter', 'removal', 'blank'].includes(CARDS[c].role)) { const [g, p] = this.costOf(c); if (g + p.length === size + 1) need = true; }
    const score = (n) => {
      const un = this.landUntapped(n), cols = LANDS[n][0];
      let s = (cols !== 'C' ? cols.length : 0) + 2 * [...'UBR'].filter((col) => cols.includes(col) && !this.pool.some((u) => u[0].includes(col))).length;
      s += un ? (need ? 10 : 0) : (need ? 0 : 5);
      if (n === 'Mikokoro, Center of the Sea') s -= 1;
      return s;
    };
    let best = lands[0]; for (const n of lands) if (score(n) > score(best)) best = n;
    return best;
  }
  playLandNamed(n) {
    removeOne(this.hand, n);
    let un = this.landUntapped(n);
    const rule = LANDS[n][1];
    if (rule === 'shock') { if (this.round <= 8) this.loseLife(2); else un = false; }
    if (rule === 'fetch') this.loseLife(1);
    const L = { n, entered: this.round }; this.lands.push(L);
    if (this.manual) L.tapped = !un;
    else if (un) { this.pool.push([this.landColors(L), 'L']); this.land_units_total++; }
    this.land_played = true;
    return un;
  }

  // ------------------------------------------------------------ AI policy
  nekCastable() { if (this.has(NEK)) return false; const [a, p] = this.costOf(NEK); return this.canPay(a, p); }
  nekOk() {
    const pol = this.P.nek_policy;
    if (pol === 'asap' || this.round >= 7) return true;
    return true;
  }
  enginePrio(n) {
    const d = CARDS[n]; let t = this.threat(n);
    if (n === 'Propaganda') t = this.mode !== 'goldfish' ? 3 : 0.5;
    if (n === 'Nightscape Familiar') t = 3.5;
    if (n === 'Harmonic Prodigy') t = (this.has(NEK) || this.has('Kuja, Genome Sorcerer')) ? 6 : 2;
    if (n === 'Forced Fruition') t = this.perDrawEst(0) >= 2 ? 8 : 3;
    const selfhurt = ["Teferi's Puzzle Box", 'Phyrexian Tyranny', 'Spiteful Visions'];
    if (selfhurt.includes(n)) {
      if (this.life <= 12) return -1;
      if (n === "Teferi's Puzzle Box" && (this.has('Phyrexian Tyranny') || this.has('Spiteful Visions'))) t = 1;
      if (n !== "Teferi's Puzzle Box" && this.has("Teferi's Puzzle Box")) t = Math.min(t, 2);
    }
    return t - 0.3 * (d.g + d.pips.length);
  }
  aiMain() {
    if (this.miracle_ready && this.hand.includes('Reforge the Soul') && this.actions_this_turn === 0) {
      const r = this.evaluateMiracle();
      if (r && (r.lethal || r.dmg >= 0.6 * this.P.wheel_min || this.hand.length <= 3)) this.castMiracle();
    }
    this.miracle_ready = false;
    if (!this.land_played && !this.turn_over) { const n = this.aiPickLand(); if (n) this.playLandNamed(n); }
    for (let it = 0; it < 40; it++) {
      if (this.turn_over) break;
      const res = this.reserve();
      let did = false;
      const rocks = this.hand.filter((c) => CARDS[c] && CARDS[c].role === 'rock').sort((a, b) => ((a !== 'Sol Ring') - (b !== 'Sol Ring')) || (CARDS[a].g - CARDS[b].g));
      for (const c of rocks) {
        const [g, p] = this.costOf(c);
        if (!this.canPay(g, p)) continue;
        if (this.nekCastable() && c !== 'Sol Ring') {
          const [gn, pn] = this.costOf(NEK);
          let sim = Game.solve(this.pool, g, p).concat(CARDS[c].mana.map((m) => [m, 'A']));
          if (Game.solve(sim, gn, pn) === null) continue;
        }
        this.cast(c); did = true; break;
      }
      if (did) continue;
      if (!this.has(NEK) && this.nekOk()) {
        const [g, p] = this.costOf(NEK);
        if ((this.canPay(g, p) || this.hand.includes('Dark Ritual')) && this.cast(NEK, 'cmd')) continue;
      }
      if (this.perms.some((q) => CARDS[q.n].t === 'C' && this.threat(q.n) >= 5) ||
          this.hand.some((c) => CARDS[c] && CARDS[c].role === 'engine' && CARDS[c].t === 'C' && CARDS[c].threat >= 6)) {
        const eqs = this.hand.filter((c) => CARDS[c] && CARDS[c].role === 'equip');
        if (eqs.length && this.perms.filter((q) => CARDS[q.n].role === 'equip').length < 2) {
          const [g, p] = this.costOf(eqs[0]);
          if (this.canPay(g, p, res)) { this.cast(eqs[0], 'hand', null, res); continue; }
        }
      }
      const engines = uniq(this.hand.filter((c) => CARDS[c] && CARDS[c].role === 'engine')).sort((a, b) => this.enginePrio(b) - this.enginePrio(a));
      for (const c of engines) {
        if (this.has(c) || this.enginePrio(c) <= 0) continue;
        const [g, p] = this.costOf(c);
        if (this.canPay(g, p, res)) { this.cast(c, 'hand', null, res); did = true; break; }
      }
      if (did) continue;
      if (this.tryWheels(res)) continue;
      if (this.mode !== 'goldfish' && this.useRemoval(res)) continue;
      break;
    }
    this.endMain(this.reserve());
  }
  tryWheels(res) {
    const acts = this.wheelActions(); if (!acts.length) return false;
    let best = null, bestv = -1e9, bestr = null, lethal = null;
    for (const a of acts) {
      const r = this.evaluate(a, 0);
      if (!r.ok) continue;
      if (r.lethal) { if (!lethal || r.mana < lethal[1]) lethal = [a, r.mana]; continue; }
      const r2 = res === 0 ? r : this.evaluate(a, res);
      if (!r2.ok) continue;
      const v = r.dmg + 0.4 * r.gain - 0.15 * r.mana - 0.5 * Math.max(0, (r.selfdmg || 0) - 6);
      if (a[1]) { const plain = this.evaluate([a[0], null], res); if (plain.ok && r.dmg - plain.dmg < 6) continue; }
      if (v > bestv) { best = a; bestv = v; bestr = r; }
    }
    if (lethal) { this.runAction(lethal[0], 0); return true; }
    if (!best) return false;
    const castableOther = this.hand.filter((c) => CARDS[c] && ['engine', 'rock', 'commander'].includes(CARDS[c].role) && this.canPay(...this.costOf(c))).length;
    if (bestr.dmg >= this.P.wheel_min || (castableOther === 0 && this.hand.length <= 2 && bestr.gain >= 3)) {
      if (this.life - (bestr.selfdmg || 0) <= 3) return false;
      return this.runAction(best, res);
    }
    return false;
  }
  useRemoval(res) {
    const L = this.living(); if (!L.length) return false;
    const pw = L.reduce((a, i) => a + this.opp_power[i], 0), mx = Math.max(...L.map((i) => this.opp_power[i]));
    const mine = this.perms.filter((p) => CARDS[p.n].t === 'C').reduce((a, p) => a + this.threat(p.n), 0);
    if (pw >= 18 || (this.life <= 15 && pw >= 10)) {
      if (mine <= 6 || this.life <= 12)
        for (const c of this.held(['wipe'])) { const [g, p] = this.costOf(c); if (this.canPay(g, p, res)) return this.cast(c, 'hand', null, res); }
    }
    if (mx >= 7 || (this.life <= 20 && mx >= 4)) {
      for (const c of uniq(this.gy).filter((x) => CARDS[x] && CARDS[x].role === 'removal')) {
        const [g, p] = this.costOf(c);
        if (this.kessOk(c) && this.canPay(g, p, res) && !this.held(['removal']).length) {
          this.pay(g, p, res); this.kessTake(c); this.inc(this.casts, c); this.A += CARDS[c].salt;
          this.onNoncreatureCast(); this.killOppThreat(); return true;
        }
      }
      for (const c of this.held(['removal', 'removal_weak']).sort((a, b) => (CARDS[a].t === 'I') - (CARDS[b].t === 'I'))) {
        const [g, p] = this.costOf(c);
        if (this.canPay(g, p, res)) {
          if (CARDS[c].role === 'removal_weak') {
            if (this.cast(c, 'hand', null, res)) { const i = L.reduce((a, b) => this.opp_power[b] > this.opp_power[a] ? b : a); this.opp_power[i] = Math.max(0, this.opp_power[i] - 2); return true; }
            return false;
          }
          return this.cast(c, 'hand', null, res);
        }
      }
    }
    return false;
  }
  mikokoroReady() { return !this.mik_used && this.lands.some((L) => L.n === 'Mikokoro, Center of the Sea') && this.pool.length >= 3; }
  activateMikokoro() {
    this.pool = this.pool.slice(3); this.mik_used = true;
    this.inc(this.casts, 'Mikokoro (activation)');
    for (const i of this.living()) this.oppDraw(i, 1, 0);
    this.drawMe(1);
  }
  endMain(res) {
    if (this.mikokoroReady() && this.pool.length - res >= 3 && (this.perDrawEst(0) >= 1 || this.has('Psychosis Crawler'))) this.activateMikokoro();
  }
  evaluateMiracle() {
    const c = this.clone(true);
    const before = this.opp_life.reduce((a, l) => a + Math.max(0, l), 0);
    let ok;
    try { ok = c.castMiracle(); }
    catch (e) { if (e instanceof Win) return { lethal: true, dmg: before }; if (e instanceof Lose) return null; throw e; }
    if (!ok) return null;
    return { lethal: false, dmg: before - c.opp_life.reduce((a, l) => a + Math.max(0, l), 0) };
  }
  castMiracle() {
    if (!this.pay(1, ['R'])) return false;
    removeOne(this.hand, 'Reforge the Soul');
    this.inc(this.casts, 'Reforge the Soul'); this.inc(this.casts, 'Reforge (miracle)');
    this.A += CARDS['Reforge the Soul'].salt; this.onNoncreatureCast();
    this.miracle_ready = false;
    const copies = this.consumeCopy('Reforge the Soul');
    if (this.oppCounters('Reforge the Soul')) { this.gy.push('Reforge the Soul'); return true; }
    for (let k = 0; k <= copies; k++) this.doWheel('discard7');
    this.gy.push('Reforge the Soul');
    return true;
  }

  // ------------------------------------------------------------ turn structure
  endStepMe() {
    if (this.has('Fevered Visions') && !this.turn_over) this.drawMe(1);
    if (this.has('Kuja, Genome Sorcerer') && !this.trance && !this.turn_over) {
      this.tokens += this.has('Harmonic Prodigy') ? 2 : 1;
      if (this.wizardCount() >= 4) this.trance = true;
    }
    if (this.locusts) { const L = this.living(); for (let k = 0; k < this.locusts; k++) if (L.length) this.hit(L[k % L.length], 1, 'The Locust God'); }
    this.bloodchiefCheck();
    if (!this.perms.some((p) => CARDS[p.n] && CARDS[p.n].nomax)) {
      const ex = this.hand.length - 7;
      if (ex > 0) {
        const key = (c) => [isLand(c) ? 0 : 1, CARDS[c] ? -cost0(c) : 0];
        this.hand.sort((a, b) => { const ka = key(a), kb = key(b); return (ka[0] - kb[0]) || (ka[1] - kb[1]); });
        this.gy.push(...this.hand.slice(0, ex)); this.hand = this.hand.slice(ex);
        this.log(`You discarded ${ex} card${ex > 1 ? 's' : ''} down to 7.`);
      }
    }
    this.open_mana = this.pool.length + (this.manual ? this.availUnits().length : 0);
    if (this.manual) this.pool = [];
  }
  bloodchiefCheck() { if (this.has('Bloodchief Ascension') && this.lost_turn.some((x) => x >= 2)) this.bloodchief++; }
  beginMyTurn() {
    this.my_active = true; this.lost_turn = [0, 0, 0]; this.drawn_turn = [0, 0, 0];
    for (const p of this.perms) { p.sick = false; p.tapped = false; }
    this.pool = this.lands.map((L) => [this.landColors(L), 'L']);
    this.land_units_total = this.pool.length;
    for (const p of this.perms) { const m = CARDS[p.n].mana; if (m) for (const x of m) this.pool.push([x, 'A']); }
    if (this.manual) { for (const L of this.lands) L.tapped = false; this.pool = []; this.stack = []; }
    this.first_draw_done = false; this.turn_over = false; this.miracle_ready = false;
    this.kess_used = false; this.land_played = false; this.mik_used = false;
    this.copy_pending = 0; this.actions_this_turn = 0;
    if (this.has('Stormfist Crusader')) {
      this.drawMe(1); this.loseLife(1);
      for (const i of this.living()) { this.oppDraw(i, 1, this.opp_lands[i] >= 4 ? 1 : 0); this.hit(i, 1, 'Stormfist Crusader'); }
    }
    if (this.has('Scrawling Crawler')) this.drawMe(1);
    if (this.has("Teferi's Puzzle Box")) { const n = this.hand.length; this.lib = this.hand.concat(this.lib); this.hand = []; this.drawMe(n); }
    let n = (this.round === 1 && this.seat === 0) ? 0 : 1;
    if (this.has(NEK)) n += this.has('Harmonic Prodigy') ? 2 : 1;
    if (this.has('Spiteful Visions')) n++;
    if (this.has('Kami of the Crescent Moon')) n++;
    this.drawMe(n);
  }
  removalOnMe(who) {
    const r = this.rng.random();
    const kind = r < 0.55 ? 'C' : (r < 0.70 ? 'AE' : 'any');
    const prot = this.protectedSet();
    const cands = this.perms.filter((p) => !prot.has(p.n) && !(kind === 'C' && CARDS[p.n].t !== 'C') && !(kind === 'AE' && !'AE'.includes(CARDS[p.n].t))).map((p) => p.n);
    if (!cands.length) return;
    const tgt = cands.reduce((a, b) => this.threat(b) > this.threat(a) ? b : a);
    if (this.threat(tgt) < 2) return;
    if (CARDS[tgt].ward && this.rng.random() < 0.5) { this.log(`Opponent ${who + 1} tried to remove ${tgt}, but ward stopped it.`); return; }
    if (this.threat(tgt) >= 5 && this.hand.includes('Deflecting Swat')) {
      const free = this.has(NEK);
      if (free || this.open_mana >= 3) {
        if (!free) this.open_mana -= 3;
        removeOne(this.hand, 'Deflecting Swat'); this.gy.push('Deflecting Swat');
        this.inc(this.casts, 'Deflecting Swat'); this.A += CARDS['Deflecting Swat'].salt; this.inc(this.saves, 'Deflecting Swat');
        this.log(`Opponent ${who + 1} targeted ${tgt}; you redirected it with Deflecting Swat.`);
        return;
      }
    }
    if (this.threat(tgt) >= 5) {
      for (const c of this.held(['counter'])) {
        const d = CARDS[c];
        if (this.open_mana >= d.g + d.pips.length) {
          this.open_mana -= d.g + d.pips.length;
          removeOne(this.hand, c); this.gy.push(c); this.inc(this.casts, c); this.A += d.salt; this.inc(this.saves, c);
          this.log(`Opponent ${who + 1} tried to remove ${tgt}; you countered with ${c}.`);
          return;
        }
      }
    }
    this.inc(this.removed, tgt);
    this.log(`Opponent ${who + 1} removed your ${tgt}${tgt === NEK ? ' (back to the command zone)' : ''}.`);
    this.removePerm(tgt);
  }
  oppSeat(i) { return [0, 1, 2, 3].filter((s) => s !== this.seat)[i]; }
  oppTurn(i) {
    if (this.opp_life[i] <= 0) return;
    this.lost_turn = [0, 0, 0]; this.drawn_turn = [0, 0, 0];
    this.opp_lands[i] = Math.min(12, this.opp_lands[i] + (this.rng.random() < 0.85 ? 1 : 0));
    const cap = Math.floor(this.opp_lands[i] / 3);
    if (this.has('Scrawling Crawler')) this.oppDraw(i, 1, cap);
    if (this.has("Teferi's Puzzle Box")) { const h = this.opp_hand[i]; this.opp_hand[i] = 0; this.oppDraw(i, h, cap); }
    let n = (this.round === 1 && this.oppSeat(i) === 0) ? 0 : 1;
    const ex = n;
    if (this.has(NEK)) n += this.has('Harmonic Prodigy') ? 2 : 1;
    if (this.has('Spiteful Visions')) n++;
    if (this.has('Kami of the Crescent Moon')) n++;
    this.oppDraw(i, n, cap, ex);
    if (this.opp_life[i] <= 0) return;
    if (this.opp_hand[i] > 0) this.opp_hand[i]--;
    const h = this.opp_hand[i];
    let spells = Math.min(h, 1 + (h >= 5 ? 1 : 0) + (h >= 8 ? 1 : 0), Math.max(1, Math.floor(this.opp_lands[i] / 2)));
    if (this.has('Forced Fruition')) spells = Math.min(spells, this.rng.random() < 0.6 ? 1 : 0);
    for (let k = 0; k < spells; k++) {
      this.opp_hand[i]--;
      if (this.rng.random() < 0.4) this.oppToGy(i, 1);
      if (this.has('Forced Fruition')) this.oppDraw(i, 7, 0);
      if (this.opp_life[i] <= 0) return;
    }
    if (this.mode !== 'goldfish' && this.round >= 2) {
      const pme = this.pMe();
      if (this.rng.random() < this.P.p_removal && this.rng.random() < pme) this.removalOnMe(i);
      if (this.round >= 4 && this.rng.random() < this.P.p_wipe * (0.5 + 0.5 * this.aggroMult())) {
        const cr = this.perms.filter((p) => CARDS[p.n].t === 'C').map((p) => p.n);
        for (const c of cr) this.inc(this.removed, c);
        if (cr.length) this.log(`Opponent ${i + 1} cast a board wipe: you lost ${cr.join(', ')}.`);
        else this.log(`Opponent ${i + 1} cast a board wipe.`);
        this.wipeCreatures(); this.opp_power = [0, 0, 0];
      }
      if (this.round >= 3 && this.rng.random() < pme) {
        let d = Math.floor(this.opp_power[i] * 0.6);
        if (this.has('Propaganda')) d = Math.floor(d / 2);
        if (d > 0) this.log(`Opponent ${i + 1} attacked you for ${d}.`);
        this.loseLife(d);
      }
      if (this.round >= 2) this.opp_power[i] += this.rng.choice([0, 1, 1, 2, 2, 3]);
    }
    if (this.has('Fevered Visions')) { this.oppDraw(i, 1, 0); if (this.opp_hand[i] >= 4) this.hit(i, 2, 'Fevered Visions'); }
    this.bloodchiefCheck();
    const exc = this.opp_hand[i] - 7;
    if (exc > 0) this.oppDiscard(i, exc);
  }
  hazard() {
    if (this.mode === 'goldfish' || this.round < this.P.hazard_start) return;
    const k = this.living().length;
    const p = Math.min(0.35, 0.05 + 0.03 * (this.round - this.P.hazard_start)) * k / 3;
    if (this.rng.random() < p) {
      for (const c of this.held(['counter'])) {
        const d = CARDS[c];
        if (this.open_mana >= d.g + d.pips.length && this.rng.random() < 0.6) {
          removeOne(this.hand, c); this.gy.push(c); this.inc(this.saves, c); this.open_mana -= d.g + d.pips.length;
          this.log(`Another player went for the win; you stopped it with ${c}.`);
          return;
        }
      }
      for (const c of this.held(['removal', 'rift'])) {
        const d = CARDS[c];
        if (d.t === 'I' && this.open_mana >= d.g + d.pips.length && this.rng.random() < 0.3) {
          removeOne(this.hand, c); this.gy.push(c); this.inc(this.saves, c); this.open_mana -= d.g + d.pips.length;
          this.log(`Another player went for the win; you stopped it with ${c}.`);
          return;
        }
      }
      throw new Lose('opponent_won');
    }
  }

  // ------------------------------------------------------------ driver
  finish(e) {
    if (e instanceof Win) this.result = { win: true, turn: this.round, reason: 'win' };
    else if (e instanceof Lose) this.result = { win: false, turn: this.round, reason: e.reason };
    else throw e;
    this.phase = 'over'; this.my_active = false;
  }
  start() { this.round = 1; this.s = 0; this.phase = 'run'; this.advance(); }
  nextSeat() {
    this.s++;
    if (this.s === 4) {
      this.hazard(); this.s = 0; this.round++;
      if (this.round > this.P.max_rounds) throw new Lose('timeout');
    }
  }
  // run opponents' turns until it is your main phase (or the game ends)
  advance() {
    try {
      for (;;) {
        if (this.s === this.seat) { this.beginMyTurn(); this.phase = 'main'; return; }
        this.oppTurn(this.oppIdx(this.s));
        this.nextSeat();
      }
    } catch (e) { this.finish(e); }
  }
  oppIdx(s) { return [0, 1, 2, 3].filter((x) => x !== this.seat).indexOf(s); }
  endMyTurn() {
    try { this.endStepMe(); this.my_active = false; this.nextSeat(); }
    catch (e) { this.finish(e); return; }
    this.advance();
  }
  // AI plays the rest of the game from the current point
  playOut() {
    if (this.phase === 'main' && (this.manual || this.stack.length)) {
      try { this.toAI(); } catch (e) { this.finish(e); return this.result; }
    }
    if (this.phase === 'mull') { this.start(); }
    else if (this.phase === 'run') { this.advance(); }
    let guard = 0;
    while (this.phase === 'main' && guard++ < 40) {
      try { this.aiMain(); } catch (e) { this.finish(e); break; }
      this.endMyTurn();
    }
    return this.result || { win: false, turn: this.P.max_rounds, reason: 'timeout' };
  }
}


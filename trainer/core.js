// Commander Lab shared engine: a JavaScript port of engine/core.py for the trainer.
// The game runs as a step machine. In a human game (g.manual) it stops at each decision
// (main-phase actions, attacks, blocks, responses to removal and wipes, the end of the turn
// before yours) and waits for applyDecision(). A clone with manual = false plays on with the AI,
// which is how moves are graded. Everything in a Game is plain data, so clone() is a JSON copy.
const CL = (() => {
  const CARDS = {}, LANDS = {};
  const has = (o, k) => Object.prototype.hasOwnProperty.call(o, k);

  function parseCost(s) {
    const num = s.replace(/[^0-9]/g, '');
    const pips = [...s].filter((ch) => /[A-Z]/.test(ch) && ch !== 'X');
    return [num ? +num : 0, pips];
  }
  function card(name, cost, types, o = {}) {
    const [g, pips] = parseCost(cost);
    const d = Object.assign({ name, cost, g, pips, mv: g + pips.length, types: new Set(types), pt: null, kw: new Set(), sub: new Set(),
      colors: null, salt: null, threat: 0, role: 'other', val: 1.0, X: cost.includes('X') }, o);
    d.kw = new Set(o.kw || []); d.sub = new Set(o.sub || []);
    d.colors = new Set(o.colors || pips.filter((p) => 'WUBRG'.includes(p)));
    CARDS[name] = d;
    return d;
  }
  function land(name, prod = 'B', etb = 'u', swamp = false, o = {}) { LANDS[name] = Object.assign({ name, prod, etb, swamp }, o); }
  card('BLANK', '0', 'X', { role: 'blank', val: 0 });
  card('Treasure', '0', 'A', { role: 'token', val: 0.3, colors: [] });
  card('Zombie Token', '0', 'C', { pt: [2, 2], sub: ['Zombie'], colors: ['B'], role: 'token', val: 0.4 });
  card('Eldrazi Spawn', '0', 'C', { pt: [0, 1], sub: ['Eldrazi'], colors: [], role: 'token', val: 0.15 });
  card('Eldrazi Scion', '0', 'C', { pt: [1, 1], sub: ['Eldrazi'], colors: [], role: 'token', val: 0.2 });

  const BASE = { mode: 'goldfish', max_rounds: 16, p_removal: 0.30, p_wipe: 0.04, p_counter: 0.06, salt_rate: 0.65,
    hazard_start: 6, p_creature: 0.5, attrition: 0.08, opp_attack: 0.75, block_skill: 1.0 };

  class Win extends Error {}
  class Lose extends Error { constructor(r) { super(r); this.reason = r; } }

  class RNG {   // mulberry32, as in the Nekusar trainer
    constructor(seed) { this.s = (seed >>> 0) || 1; }
    random() {
      let t = (this.s = (this.s + 0x6D2B79F5) >>> 0);
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    }
    randrange(n) { return Math.floor(this.random() * n); }
    randint(a, b) { return a + this.randrange(b - a + 1); }
    choice(a) { return a[this.randrange(a.length)]; }
    shuffle(a) { for (let i = a.length - 1; i > 0; i--) { const j = this.randrange(i + 1); const t = a[i]; a[i] = a[j]; a[j] = t; } return a; }
  }
  const removeOne = (arr, x) => { const i = arr.indexOf(x); if (i >= 0) { arr.splice(i, 1); return true; } return false; };
  const inc = (o, k, v = 1) => { o[k] = (o[k] || 0) + v; };

  const newPerm = (uid, name, token) => ({ uid, name, token: !!token, tapped: false, sick: true, plus: 0, minus: 0, dmg: 0,
    tp: 0, tt: 0, tkw: [], pkw: [], xsub: [], equip: null, loy: 0, dt_hit: false, entered: 0, data: {} });
  const newOC = (p, t, o = {}) => ({ p, t, fly: !!o.fly, reach: !!o.reach, dt: !!o.dt, tok: !!o.tok, minus: 0, dmg: 0, tp: 0, tt: 0,
    sick: true, tapped: false, dt_hit: false, id: 0 });

  class Game {
    constructor(deck, cmd, P, seed, plan, opts = {}) {
      this.P = Object.assign({}, BASE, P); this.mode = this.P.mode; this.planName = plan.name;
      this.rng = new RNG(seed); this.eval = false; this.manual = !!opts.manual;
      this.cmd = cmd; this.lib = deck.slice(); this.rng.shuffle(this.lib);
      this.hand = []; this.gy = []; this.exile = []; this.lands = []; this.perms = []; this.uid = 0; this.ocid = 0;
      this.life = 40; this.opps = [0, 1, 2].map(() => ({ life: 40, hand: 7, lands: 0, cr: [], lost_turn: 0 }));
      this.round = 0; this.seat = this.rng.randrange(4); this.my_active = false; this.pool = [];
      this.cmd_casts = 0; this.cmd_zone = true; this.A = 0; this.dmg = {}; this.seen = {}; this.casts = {};
      this.removed = {}; this.saves = {}; this.cmd_first = null; this.died_mine_turn = 0; this.flags = {};
      this.events = []; this.mulls = 0; this.phase = 'mull'; this.pending = null; this.step = null; this.result = null;
      this.land_played = false; this.my_draws = 0;
      if (!this.manual) this.mulligan();
      else this.drawOpening();
    }
    get plan() { return PLANS[this.planName]; }

    // ------------------------------------------------------------ utilities
    L(msg) { if (this.manual && !this.eval) this.events.push(msg); }
    clone(manual) {
      const ev = this.events; this.events = [];
      const g = Object.create(Game.prototype);
      Object.assign(g, JSON.parse(JSON.stringify(this)));
      this.events = ev;
      g.rng = new RNG(1); g.rng.s = this.rng.s;
      g.manual = manual === undefined ? this.manual : manual;
      return g;
    }
    // a copy for grading: same position, library reshuffled and a new random future, AI from here on
    rollout(seed) {
      const g = this.clone(false); g.eval = false; g.rng = new RNG(seed); g.rng.shuffle(g.lib); g.events = [];
      return g;
    }
    drawOpening() { this.hand = []; for (let i = 0; i < 7; i++) this.hand.push(this.lib.pop()); for (const c of this.hand) if (!has(this.seen, c)) this.seen[c] = 0; }
    humanMulligan() {
      this.lib.push(...this.hand); this.hand = []; this.rng.shuffle(this.lib); this.drawOpening();
      const k = this.mulls; this.mulls++; return k;      // first mulligan is free
    }
    bottom(c) { if (removeOne(this.hand, c)) this.lib.unshift(c); }
    mulligan() {
      let attempt = 0;
      for (attempt = 0; attempt < 3; attempt++) {
        this.hand = []; for (let i = 0; i < 7; i++) this.hand.push(this.lib.pop());
        const nl = this.hand.filter((c) => this.isLand(c)).length;
        if ((nl >= 2 && nl <= 5) || attempt === 2) break;
        this.lib.push(...this.hand); this.hand = []; this.rng.shuffle(this.lib);
      }
      if (attempt === 2) {
        const worst = this.hand.reduce((a, b) => (this.isLand(b) ? -1 : (CARDS[b] || CARDS.BLANK).mv) > (this.isLand(a) ? -1 : (CARDS[a] || CARDS.BLANK).mv) ? b : a);
        removeOne(this.hand, worst); this.lib.unshift(worst);
      }
      for (const c of this.hand) if (!has(this.seen, c)) this.seen[c] = 0;
    }
    isLand(n) { return has(LANDS, n); }
    living() { return [0, 1, 2].filter((i) => this.opps[i].life > 0); }
    mine(name) { return this.perms.filter((p) => p.name === name); }
    has(name) { return this.perms.some((p) => p.name === name); }
    d(p) { return CARDS[p.name]; }
    creatures() { return this.perms.filter((p) => CARDS[p.name].types.has('C') || p.data.creature); }
    isCreature(p) { return CARDS[p.name].types.has('C') || !!p.data.creature; }
    newUid() { return ++this.uid; }

    // ------------------------------------------------------------ P/T and keywords
    kws(p) {
      const s = new Set(CARDS[p.name].kw); for (const k of p.tkw) s.add(k); for (const k of p.pkw) s.add(k);
      for (const q of this.perms) { const h = CARDS[q.name].grant; if (h) for (const k of h(this, q, p)) s.add(k); }   // Mikaeus
      return s;
    }
    hasUndying(p, kw) { return (kw || this.kws(p)).has('undying') && p.plus === 0; }
    isType(p, t) { const d = CARDS[p.name]; return d.sub.has(t) || p.xsub.includes(t) || d.kw.has('changeling'); }
    countType(t) { return this.creatures().filter((p) => this.isType(p, t)).length; }
    basePt(p) { const d = CARDS[p.name]; if (d.pt_fn) return d.pt_fn(this, p); return d.pt || [0, 0]; }
    power(p) {
      let v = this.basePt(p)[0] + p.plus - p.minus + p.tp;
      for (const q of this.perms) { const h = CARDS[q.name].buff; if (h) v += h(this, q, p)[0]; }
      return v;
    }
    tough(p) {
      let v = this.basePt(p)[1] + p.plus - p.minus + p.tt;
      for (const q of this.perms) { const h = CARDS[q.name].buff; if (h) v += h(this, q, p)[1]; }
      return v;
    }
    opower(c) { return c.p - c.minus + c.tp; }
    otough(c) { return (this.flags.maha ? 1 : c.t) - c.minus + c.tt; }

    // ------------------------------------------------------------ life
    drain(i, n, src) {
      const o = this.opps[i];
      if (n <= 0 || o.life <= 0) return;
      const d = Math.min(n, o.life);
      o.life -= n; o.lost_turn += n; inc(this.dmg, src, d);
      if (o.life <= 0) this.oppDead(i);
    }
    drainEach(n, src) {
      let tot = 0;
      for (const i of this.living()) { const b = this.opps[i].life; this.drain(i, n, src); tot += b - Math.max(0, this.opps[i].life); }
      return tot;
    }
    drainTarget(n, src) {
      const L = this.living();
      if (L.length) { const i = L.reduce((a, b) => (this.opps[b].life < this.opps[a].life ? b : a)); this.drain(i, n, src); }
    }
    oppDead(i) {
      this.opps[i].cr = [];
      this.L(`Opponent ${i + 1} is out.`);
      if (this.opps.every((o) => o.life <= 0)) throw new Win();
    }
    gain(n) { this.life += n; }
    loseLife(n) { if (n <= 0) return; this.life -= n; if (this.life <= 0 && !this.eval) throw new Lose('died'); }

    draw(n = 1) {
      for (let k = 0; k < n; k++) {
        if (!this.lib.length) { if (this.eval) return; throw new Lose('decked'); }
        const c = this.lib.pop(); this.hand.push(c); this.my_draws++;
        if (!has(this.seen, c)) this.seen[c] = this.round;
        this.emit('drew');
      }
    }
    emit(ev, ...a) {
      for (const p of this.perms.slice()) {
        if (!this.perms.includes(p)) continue;
        const h = CARDS[p.name]['on_' + ev];
        if (h) h(this, p, ...a);
      }
    }

    // ------------------------------------------------------------ my zones
    enter(name, o = {}) {
      const p = newPerm(this.newUid(), name, o.token);
      const d = CARDS[name];
      p.tapped = !!o.tapped || d.kw.has('etb_tapped');
      p.plus = o.plus || 0; p.minus = o.minus || 0; p.entered = this.round;
      if (d.types.has('C')) for (const q of this.perms) { const h = CARDS[q.name].enter_plus; if (h) p.plus += h(this, q, p); }
      if (d.types.has('P')) p.loy = d.loyalty || 3;
      this.perms.push(p); this.annihilate(p);
      if (!o.token) this.L(`${name} entered the battlefield.`);
      if (d.etb) d.etb(this, p);
      if (this.perms.includes(p)) this.emit('enter', p);
      this.sba();
      return p;
    }
    token(name, n = 1, tapped = false) { const out = []; for (let k = 0; k < n; k++) out.push(this.enter(name, { token: true, tapped })); return out; }
    annihilate(p) { const k = Math.min(p.plus, p.minus); p.plus -= k; p.minus -= k; }
    addMinus(p, n = 1) { p.minus += n; this.annihilate(p); this.emit('counters', n); this.sba(); }
    addMinusOpp(i, c, n = 1) { c.minus += n; this.emit('counters', n); this.sba(); }
    leave(p) { removeOne(this.perms, p); for (const q of this.perms) if (q.equip === p.uid) q.equip = null; }
    kill(plist, how = 'destroy') {
      plist = plist.filter((p) => this.perms.includes(p));
      if (!plist.length) return;
      const before = this.perms.slice();
      const equipped = {}, lki = {}, lkw = {};
      for (const p of plist) { equipped[p.uid] = before.filter((q) => q.equip === p.uid).map((q) => q.name); lki[p.uid] = [this.power(p), this.tough(p)]; lkw[p.uid] = this.kws(p); }
      for (const p of plist) this.leave(p);
      const returners = [];
      for (const p of plist) {
        const d = CARDS[p.name], isc = d.types.has('C') || p.data.creature;
        if (!p.token && isc) this.L(`${p.name} died${how === 'sac' ? ' (sacrificed)' : ''}.`);
        if (isc) {
          this.died_mine_turn++;
          const ev = { mine: true, token: p.token, black: d.colors.has('B'), name: p.name, perm: p, sub: d.sub, equipped: equipped[p.uid], lki: lki[p.uid] };
          for (const q of before) { const h = CARDS[q.name].dies; if (h && (this.perms.includes(q) || plist.includes(q))) h(this, q, ev); }
        }
        if (p.token) continue;
        const und = this.hasUndying(p, lkw[p.uid]);
        if (p.name === this.cmd && !und) { this.cmd_zone = true; continue; }
        this.gy.push(p.name);
        if (isc) {
          this.gyEvent('creature_to_gy', p);
          const per = lkw[p.uid].has('persist') && p.minus === 0;
          if (und || per) returners.push([p.name, und]);
        }
      }
      for (const p of plist) if (p.token && CARDS[p.name].types.has('C')) this.gyEvent('creature_to_gy', p);
      for (const [name, und] of returners) {
        if (this.gy.includes(name)) {
          removeOne(this.gy, name); this.emit('left_gy', name);
          this.L(`${name} returned with ${und ? 'undying' : 'persist'}.`);
          this.flags.from_gy = true;
          try { this.enter(name, { plus: und ? 1 : 0, minus: und ? 0 : 1 }); } finally { this.flags.from_gy = false; }
        }
      }
      this.sba();
    }
    sac(p) { this.kill([p], 'sac'); }
    destroy(p) { if (this.kws(p).has('indestructible')) return; this.kill([p], 'destroy'); }
    gyEvent(ev, ...a) {
      for (const name of [...new Set(this.gy)].sort()) { const h = (CARDS[name] || {})['gy_' + ev]; if (h) h(this, name, ...a); }
    }
    fromGy(name, tapped = false) {
      if (!this.gy.includes(name)) return null;
      removeOne(this.gy, name); this.emit('left_gy', name);
      this.flags.from_gy = true;
      try { return this.enter(name, { tapped }); } finally { this.flags.from_gy = false; }
    }

    // ------------------------------------------------------------ opponents' creatures
    oppKill(i, clist) {
      const o = this.opps[i];
      clist = clist.filter((c) => o.cr.includes(c));
      if (!clist.length) return;
      for (const c of clist) removeOne(o.cr, c);
      for (const c of clist) {
        if (this.has('Kalitas, Traitor of Ghet') && !c.tok) { this.token('Zombie Token'); continue; }
        const ev = { mine: false, token: c.tok, black: false, name: 'opp', opp: i, perm: null, sub: new Set() };
        for (const q of this.perms.slice()) { const h = CARDS[q.name].dies; if (h) h(this, q, ev); }
      }
      this.sba();
    }
    oppSacrifice(i, n = 1) {
      const o = this.opps[i];
      if (!o.cr.length || o.life <= 0) return;
      const cs = o.cr.slice().sort((a, b) => (this.opower(a) + this.otough(a)) - (this.opower(b) + this.otough(b))).slice(0, n);
      this.oppKill(i, cs);
    }
    oppCreatures() { const out = []; for (const i of this.living()) for (const c of this.opps[i].cr) out.push([i, c]); return out; }

    sba() {
      for (let k = 0; k < 50; k++) {
        const dead = this.perms.filter((p) => (CARDS[p.name].types.has('C') || p.data.creature) &&
          (this.tough(p) <= 0 || (p.dmg > 0 && (p.dmg >= this.tough(p) || p.dt_hit) && !this.kws(p).has('indestructible'))));
        const pw = this.perms.filter((p) => CARDS[p.name].types.has('P') && p.loy <= 0);
        const od = [];
        for (const i of this.living()) for (const c of this.opps[i].cr)
          if (this.otough(c) <= 0 || (c.dmg > 0 && (c.dmg >= this.otough(c) || c.dt_hit))) od.push([i, c]);
        if (!dead.length && !od.length && !pw.length) return;
        if (dead.length) this.kill(dead, 'sba');
        if (pw.length) this.kill(pw, 'sba');
        const by = {};
        for (const [i, c] of od) (by[i] = by[i] || []).push(c);
        for (const i of Object.keys(by)) this.oppKill(+i, by[i]);
      }
    }

    // ------------------------------------------------------------ mana (paid automatically)
    untapMana() {
      this.pool = [];
      for (const L of this.lands) {
        L.tapped = false; this.pool.push(LANDS[L.n].prod);
        if (LANDS[L.n].swamp && this.has('Crypt Ghast')) this.pool.push('B');
      }
      for (const p of this.perms) {
        p.tapped = false;
        const d = CARDS[p.name];
        if (d.types.has('C') && p.sick) continue;
        const m = d.mana_fn ? d.mana_fn(this, p) : d.mana;
        if (m) { this.pool.push(...m); if (d.types.has('C')) p.tapped = true; }
      }
    }
    cost(name, alt) {
      const d = CARDS[name];
      let [g, pips] = alt ? [alt[0], alt[1].slice()] : [d.g, d.pips.slice()];
      if (name === this.cmd && !alt) g += 2 * this.cmd_casts;
      for (const q of this.perms) { const h = CARDS[q.name].reduce; if (h) g = Math.max(0, g - h(this, q, d)); }
      return [g, pips];
    }
    manaSources() {
      return this.pool.length + this.perms.filter((p) => p.name === 'Treasure').length +
        this.perms.filter((p) => p.name === 'Eldrazi Spawn' || p.name === 'Eldrazi Scion').length;
    }
    solve(g, pips, reserve = 0) {
      const pool = this.pool.slice();
      const tre = this.perms.filter((p) => p.name === 'Treasure');
      const spawn = this.perms.filter((p) => p.name === 'Eldrazi Spawn' || p.name === 'Eldrazi Scion');
      const used = [], ut = [], us = [];
      for (const pip of pips) {
        const i = pool.indexOf(pip);
        if (i >= 0) { pool.splice(i, 1); used.push(pip); } else if (tre.length) ut.push(tre.pop()); else return null;
      }
      let need = g;
      pool.sort((a, b) => (a !== 'C') - (b !== 'C'));
      while (need > 0 && pool.length > reserve) { used.push(pool.shift()); need--; }
      while (need > 0 && spawn.length) { us.push(spawn.pop()); need--; }
      while (need > 0 && tre.length) { ut.push(tre.pop()); need--; }
      if (need > 0) return null;
      return [used, ut, us];
    }
    canPay(g, pips, reserve = 0) { return this.solve(g, pips, reserve) !== null; }
    pay(g, pips, reserve = 0) {
      const r = this.solve(g, pips, reserve);
      if (!r) return false;
      const [used, ut, us] = r;
      for (const u of used) removeOne(this.pool, u);
      for (const t of ut) this.kill([t], 'sac');
      for (const s of us) this.kill([s], 'sac');
      return true;
    }

    // ------------------------------------------------------------ casting
    keySpell(name) { const d = CARDS[name]; return name === this.cmd || d.threat >= 5 || !!d.key; }
    oppCounters(name) {
      if (this.eval || this.mode === 'goldfish' || this.round < 3 || !this.keySpell(name)) return false;
      const m = this.aggroMult();
      for (const i of this.living()) {
        if (this.rng.random() < this.P.p_counter * m) {
          if (CARDS[name].uncounterable) return false;
          if (this.plan.stop_counter && this.plan.stop_counter(this, name)) return false;
          this.L(`Opponent ${i + 1} countered ${name}.`);
          return true;
        }
      }
      return false;
    }
    cast(name, o = {}) {
      const zone = o.zone || 'hand', x = o.x || 0;
      let [g, pips] = this.cost(name, o.alt);
      g += x;
      if (!this.pay(g, pips, o.reserve || 0)) return false;
      if (zone === 'hand') removeOne(this.hand, name);
      else if (zone === 'cmd') this.cmd_zone = false;
      else if (zone === 'lib') removeOne(this.lib, name);
      else if (zone === 'exile') removeOne(this.exile, name);
      inc(this.casts, name);
      const d = CARDS[name];
      this.A += d.salt !== null ? d.salt : 0.5;
      this.emit('cast', name);
      if (zone === 'cmd') this.cmd_casts++;
      if (this.oppCounters(name)) { if (zone === 'cmd') this.cmd_zone = true; else this.gy.push(name); return true; }
      this.resolve(name, o);
      return true;
    }
    resolve(name, o = {}) {
      const d = CARDS[name];
      if (name === this.cmd && this.cmd_first === null) this.cmd_first = this.round;
      if (['C', 'A', 'E', 'P'].some((t) => d.types.has(t))) { this.enter(name); return; }
      if (d.spell) d.spell(this, o);
      this.L(`${name} resolved.`);
      if (!this.exile.includes(name) && !d.no_gy) this.gy.push(name);
    }
    landScore(n) { const d = LANDS[n]; let s = 0; if (d.etb === 'u') s += 3; if (d.prod === 'B' || d.prod === 'G') s += 1; return s + (d.prio || 0); }
    playLand(n) {
      if (n === undefined) {
        const lands = this.hand.filter((c) => this.isLand(c));
        if (!lands.length) return false;
        n = lands.reduce((a, b) => (this.landScore(b) > this.landScore(a) ? b : a));
      }
      removeOne(this.hand, n);
      const d = LANDS[n];
      let tapped = d.etb === 'tapped';
      if (d.etb === 'castle') tapped = !this.lands.some((x) => LANDS[x.n].swamp);
      if (d.etb === 'castle_forest') tapped = !this.lands.some((x) => x.n === 'Forest');
      if (d.etb === 'mdfc') { if (this.life > 15) this.loseLife(3); else tapped = true; }
      this.lands.push({ n, tapped });
      this.land_played = true;
      this.L(`You played ${n}${tapped ? ' (tapped)' : ''}.`);
      if (!tapped) { this.pool.push(d.prod); if (d.swamp && this.has('Crypt Ghast')) this.pool.push('B'); }
      this.emit('landfall'); this.gyEvent('landfall');
      return true;
    }
    putLand(n, tapped = true) {
      this.lands.push({ n, tapped });
      if (!tapped) this.pool.push(LANDS[n].prod);
      this.emit('landfall'); this.gyEvent('landfall');
    }
    fetchBasic(tapped = true, basic = 'Forest') {
      if (!this.lib.includes(basic)) return false;
      removeOne(this.lib, basic); this.rng.shuffle(this.lib); this.putLand(basic, tapped); return true;
    }
    mill(n) { const out = []; for (let k = 0; k < n; k++) if (this.lib.length) out.push(this.lib.pop()); this.gy.push(...out); if (out.length) this.emit('discard', out); return out; }

    // ------------------------------------------------------------ archenemy
    pMe() {
      const k = this.living().length;
      if (!k) return 0;
      if (this.mode === 'flat') return 1 / k;
      const S = this.P.salt_rate * this.round + 0.5;
      return this.A > 0 ? this.A / (this.A + (k - 1) * S) : 0.05;
    }
    aggroMult() { return this.pMe() * this.living().length; }

    // ------------------------------------------------------------ combat
    evasiveVs(p, c) {   // can opponent creature c block my creature p?
      const k = this.kws(p);
      if (k.has('shadow') || k.has('unblockable')) return false;
      if (k.has('flying') && !(c.fly || c.reach)) return false;
      return true;
    }
    myAttack(attackers, i) {
      const o = this.opps[i];
      if (!attackers.length || o.life <= 0) return;
      for (const p of attackers) if (!this.kws(p).has('vigilance')) p.tapped = true;
      this.emit('attack', attackers, i);
      const blockers = o.cr.filter((c) => !c.tapped);
      const att = attackers.slice().sort((a, b) => this.power(b) - this.power(a));
      let incoming = att.reduce((s, p) => s + Math.max(0, this.power(p)), 0);
      const blocks = {}, used = new Set();
      const sz = (c) => this.opower(c) + this.otough(c);
      for (const p of att) {
        if (this.rng.random() > this.P.block_skill) continue;
        const pw = this.power(p), tg = this.tough(p);
        let elig = blockers.filter((c) => !used.has(c) && this.evasiveVs(p, c));
        if (this.kws(p).has('menace') && elig.length < 2) elig = [];
        if (!elig.length) continue;
        const kills = elig.filter((c) => this.opower(c) >= tg || c.dt);
        const safe = kills.filter((c) => this.otough(c) > pw && !(this.kws(p).has('deathtouch') && pw > 0));
        let choice = null;
        const minBy = (arr) => arr.reduce((a, b) => (sz(b) < sz(a) ? b : a));
        if (safe.length) choice = minBy(safe);
        else if (incoming >= o.life || (incoming >= 0.5 * o.life && pw >= 3)) choice = minBy(elig);
        else if (kills.length) { const tr = minBy(kills); if (sz(tr) <= pw + tg && this.rng.random() < 0.5) choice = tr; }
        if (choice) { used.add(choice); blocks[p.uid] = choice; incoming -= Math.max(0, pw); }
      }
      let total = 0;
      for (const p of att) {
        const pw = Math.max(0, this.power(p)), c = blocks[p.uid], dt = this.kws(p).has('deathtouch'), kw = this.kws(p);
        const before = o.life;
        if (!c) {
          this.drain(i, pw, p.name);
          if (pw > 0) { this.emit('combat_damage', p, i); if (p.tkw.includes('trash_draw')) this.draw(2); }
        } else if (this.flags.ruxa && CARDS[p.name].kw.has('vanilla')) {
          this.drain(i, pw, p.name); if (pw > 0) this.emit('combat_damage', p, i);
          p.dmg += Math.max(0, this.opower(c)); if (c.dt && this.opower(c) > 0) p.dt_hit = true;
        } else {
          const need = dt ? 1 : Math.max(0, this.otough(c) - c.dmg);
          c.dmg += kw.has('trample') ? Math.min(pw, need) : pw;
          if (dt && pw > 0) c.dt_hit = true;
          if (kw.has('trample') && pw > need) { this.drain(i, pw - need, p.name); this.emit('combat_damage', p, i); }
          p.dmg += Math.max(0, this.opower(c)); if (c.dt && this.opower(c) > 0) p.dt_hit = true;
          this.L(`${p.name} was blocked by a ${this.opower(c)}/${this.otough(c)}.`);
        }
        total += before - Math.max(0, o.life);
      }
      if (total > 0) this.L(`You hit opponent ${i + 1} for ${total}.`);
      this.sba();
    }
    // opponents choose attackers; the blocks come from the plan, or from you
    oppAttackers(i) {
      return this.opps[i].cr.filter((c) => !c.sick && this.opower(c) > 0 && this.rng.random() < this.P.opp_attack);
    }
    resolveOppAttack(i, atk, blocks) {
      let dmg = 0;
      for (const c of atk) {
        const p = blocks[c.id] !== undefined ? this.perms.find((q) => q.uid === blocks[c.id]) : null;
        const cp = Math.max(0, this.opower(c));
        if (!p) { dmg += cp; continue; }
        p.dmg += cp; if (c.dt && cp > 0) p.dt_hit = true;
        const mp = Math.max(0, this.power(p)); c.dmg += mp;
        if (this.kws(p).has('deathtouch') && mp > 0) c.dt_hit = true;
      }
      if (dmg) {
        const red = this.plan.prevent ? this.plan.prevent(this, dmg) : dmg;
        this.L(`Opponent ${i + 1} attacked you for ${red}.`);
        this.loseLife(red);
      }
      this.sba();
    }

    // ------------------------------------------------------------ opponents
    newOppCreature(i) {
      const o = this.opps[i], r = this.rng;
      if (r.random() < 0.15) {
        for (let k = 0; k < 2; k++) { const c = newOC(1, 1, { fly: r.random() < 0.3, tok: true }); c.id = ++this.ocid; o.cr.push(c); }
        return;
      }
      const top = Math.max(2, Math.min(8, o.lands));
      const mv = r.randint(2, top);
      let p = Math.max(1, mv + r.choice([-1, 0, 0, 1])), t = Math.max(1, mv + r.choice([-1, 0, 0, 1]));
      const fly = r.random() < 0.2;
      if (fly) { p = Math.max(1, p - 1); t = Math.max(1, t - 1); }
      const c = newOC(p, t, { fly, reach: r.random() < 0.05, dt: r.random() < 0.05 }); c.id = ++this.ocid;
      o.cr.push(c);
    }
    threat(p) { const d = CARDS[p.name]; return d.threat_fn ? d.threat_fn(this, p) : d.threat; }
    removalTarget() {
      const r = this.rng.random();
      const kind = r < 0.55 ? 'C' : (r < 0.70 ? 'AE' : 'any');
      const prot = this.plan.protected ? this.plan.protected(this) : new Set();
      const cands = this.perms.filter((p) => {
        const d = CARDS[p.name];
        if (prot.has(p.uid) || p.token || d.types.has('L')) return false;
        const k = this.kws(p); if (k.has('hexproof') || k.has('shroud')) return false;
        if (kind === 'C' && !d.types.has('C')) return false;
        if (kind === 'AE' && !(d.types.has('A') || d.types.has('E'))) return false;
        return true;
      });
      if (!cands.length) return null;
      const tgt = cands.reduce((a, b) => (this.threat(b) > this.threat(a) ? b : a));
      return this.threat(tgt) < 2 ? null : tgt;
    }
    finishRemoval(tgt, who) {
      if (!this.perms.includes(tgt)) return;
      inc(this.removed, tgt.name);
      this.L(`Opponent ${who + 1} destroyed your ${tgt.name}${tgt.name === this.cmd ? ' (back to the command zone)' : ''}.`);
      this.kill([tgt], 'destroy');
    }
    wipeAll() {
      const mine = this.perms.filter((p) => CARDS[p.name].types.has('C') && !this.kws(p).has('indestructible'));
      const board = {};
      for (const i of this.living()) { board[i] = this.opps[i].cr.slice(); this.opps[i].cr = []; }
      this.kill(mine, 'destroy');
      for (const i of Object.keys(board)) { this.opps[+i].cr = board[i]; this.oppKill(+i, board[i]); }
    }
    oppWipeResolve(who) {
      const lost = this.creatures().filter((p) => !p.token && !this.kws(p).has('indestructible'));
      for (const p of lost) inc(this.removed, p.name);
      this.L(`Opponent ${who + 1} cast a board wipe${lost.length ? ': you lost ' + lost.map((p) => p.name).join(', ') : ''}.`);
      this.wipeAll();
    }
    oppSeat(i) { return [0, 1, 2, 3].filter((s) => s !== this.seat)[i]; }
    oppIdx(s) { return [0, 1, 2, 3].filter((x) => x !== this.seat).indexOf(s); }
    hazard() {
      if (this.mode === 'goldfish' || this.round < this.P.hazard_start) return;
      const k = this.living().length;
      let p = Math.min(0.35, 0.05 + 0.03 * (this.round - this.P.hazard_start)) * k / 3;
      if (this.rng.random() < p) {
        if (this.plan.stop_hazard && this.plan.stop_hazard(this)) return;
        throw new Lose('opponent_won');
      }
    }
    endOfTurnCleanup() {
      for (const p of this.perms) { p.tp = 0; p.tt = 0; p.tkw = []; p.dmg = 0; p.dt_hit = false; }
      for (const i of this.living()) for (const c of this.opps[i].cr) { c.tp = 0; c.tt = 0; c.dmg = 0; c.dt_hit = false; }
      this.sba();
    }

    // ------------------------------------------------------------ the step machine
    // this.step = {who: 'me' | 'opp', i, stage}; a human decision sets this.pending and returns.
    ask(kind, data) {
      if (!this.manual) return false;
      this.pending = Object.assign({ kind }, data); this.phase = kind;
      return true;
    }
    start() { this.round = 1; this.step = { s: 0, stage: 'begin' }; this.phase = 'run'; this.advance(); }
    advance() {
      try {
        for (let guard = 0; guard < 400; guard++) {
          if (this.pending) return;
          const st = this.step;
          if (st.s === this.seat) { if (this.myStage(st)) return; }
          else if (this.oppStage(st, this.oppIdx(st.s))) return;
          if (st.stage === 'next') this.nextSeat();
        }
      } catch (e) { this.finish(e); }
    }
    nextSeat() {
      const st = this.step;
      st.s++; st.stage = 'begin';
      if (st.s === 4) {
        this.hazard(); st.s = 0; this.round++;
        if (this.round > this.P.max_rounds) throw new Lose('timeout');
      }
    }
    // each returns true when it stopped for a human decision
    myStage(st) {
      const pl = this.plan;
      if (st.stage === 'begin') {
        this.my_active = true; this.died_mine_turn = 0; this.land_played = false;
        for (const o of this.opps) o.lost_turn = 0;
        for (const p of this.perms) p.sick = false;
        this.untapMana();
        this.emit('upkeep'); this.emit('any_upkeep');
        const n = (this.round === 1 && this.seat === 0) ? 0 : 1;
        this.draw(n);
        this.emit('draw_step');
        st.stage = 'main1';
        if (this.manual) { if (pl.start_main_human) pl.start_main_human(this); this.L(`Turn ${this.round}: your turn.`); return this.ask('main', { step: 1 }); }
        pl.main(this, 1); st.stage = 'combat';
        return false;
      }
      if (st.stage === 'main1') { st.stage = 'combat'; return false; }   // a human ended main 1
      if (st.stage === 'combat') {
        st.stage = 'main2';
        if (this.manual && pl.attack_options && pl.attack_options(this)) return this.ask('attack', {});
        pl.combat(this);
        if (this.manual) return this.ask('main', { step: 2 });
        pl.main(this, 2); st.stage = 'end';
        return false;
      }
      if (st.stage === 'main2') {
        if (this.manual) return this.ask('main', { step: 2 });
        st.stage = 'end'; return false;
      }
      if (st.stage === 'end') {
        this.emit('my_end'); this.endOfTurnCleanup();
        const ex = this.hand.length - 7;
        if (ex > 0) {
          this.hand.sort((a, b) => ((!this.isLand(a)) - (!this.isLand(b))) || ((CARDS[a] ? CARDS[a].val : 0) - (CARDS[b] ? CARDS[b].val : 0)));
          const disc = this.hand.slice(0, ex); this.hand = this.hand.slice(ex); this.gy.push(...disc); this.emit('discard', disc);
          this.L(`You discarded ${disc.join(', ')} down to seven.`);
        }
        this.my_active = false; st.stage = 'next';
        return false;
      }
      return false;
    }
    oppStage(st, i) {
      const o = this.opps[i], pl = this.plan;
      if (st.stage === 'begin') {
        if (o.life <= 0) { st.stage = 'next'; return false; }
        o.lost_turn = 0; this.died_mine_turn = 0;
        for (const c of o.cr) { c.sick = false; c.tapped = false; }
        this.emit('any_upkeep');
        o.lands = Math.min(12, o.lands + (this.rng.random() < 0.85 ? 1 : 0));
        const n = (this.round === 1 && this.oppSeat(i) === 0) ? 0 : 1;
        o.hand += n;
        if (o.hand > 0 && this.rng.random() < (o.hand >= 4 ? 0.85 : 0.4)) o.hand--;
        const h = o.hand;
        const spells = Math.min(h, 1 + (h >= 5 ? 1 : 0) + (h >= 8 ? 1 : 0), Math.max(1, Math.floor(o.lands / 2)));
        for (let k = 0; k < spells; k++) {
          o.hand--;
          if (this.round >= 2 && this.rng.random() < this.P.p_creature) this.newOppCreature(i);
        }
        st.stage = 'removal'; st.pme = this.mode !== 'goldfish' && this.round >= 2 ? this.pMe() : 0;
        return false;
      }
      if (st.stage === 'removal') {
        st.stage = 'wipe';
        if (this.mode !== 'goldfish' && this.round >= 2 && this.rng.random() < this.P.p_removal && this.rng.random() < st.pme) {
          const tgt = this.removalTarget();
          if (tgt) {
            st.tgt = tgt.uid;
            if (this.ask('respond_removal', { who: i, tgt: tgt.uid })) return true;
            if (pl.respond_removal && pl.respond_removal(this, tgt)) return false;
            this.finishRemoval(tgt, i);
          }
        }
        return false;
      }
      if (st.stage === 'wipe') {
        st.stage = 'attack';
        if (this.mode !== 'goldfish' && this.round >= 4 && this.rng.random() < this.P.p_wipe * (0.5 + 0.5 * this.aggroMult())) {
          if (this.ask('respond_wipe', { who: i })) return true;
          if (pl.respond_wipe) pl.respond_wipe(this);
          this.oppWipeResolve(i);
        }
        return false;
      }
      if (st.stage === 'attack') {
        st.stage = 'end';
        if (this.mode !== 'goldfish' && this.round >= 3 && this.rng.random() < st.pme) {
          const atk = this.oppAttackers(i);
          if (atk.length) {
            for (const c of atk) c.tapped = true;
            this.emit('opp_combat');
            st.atk = atk.map((c) => c.id);
            if (this.creatures().some((p) => !p.tapped && !this.kws(p).has('cant_block')) && this.ask('block', { who: i, atk: st.atk })) return true;
            this.resolveOppAttack(i, atk, pl.blocks ? pl.blocks(this, atk) : defaultBlocks(this, atk));
          }
        }
        return false;
      }
      if (st.stage === 'end') {
        o.cr = this.mode === 'goldfish' ? [] : o.cr.filter(() => this.rng.random() >= this.P.attrition);
        for (const c of o.cr) { c.dmg = 0; c.dt_hit = false; c.tp = 0; c.tt = 0; }
        for (const p of this.perms) { p.dmg = 0; p.dt_hit = false; }
        st.stage = 'cap';
        if (this.oppSeat(i) === (this.seat + 3) % 4 && this.manual) return this.ask('eot', { who: i });
        if (pl.opp_end_step) pl.opp_end_step(this, i);
        return false;
      }
      if (st.stage === 'cap') { if (o.hand > 7) o.hand = 7; st.stage = 'next'; return false; }
      return false;
    }
    // a human decision has been made: clear it and run on
    resume() { this.pending = null; this.phase = 'run'; this.advance(); }
    finish(e) {
      if (e instanceof Win) this.result = { win: true, turn: this.round, reason: 'win' };
      else if (e instanceof Lose) this.result = { win: false, turn: this.round, reason: e.reason };
      else throw e;
      this.phase = 'over'; this.pending = null; this.my_active = false;
    }
    // AI plays the rest of the game from here (used for grading)
    playOut() {
      this.manual = false;
      if (this.phase === 'mull') this.start();
      else if (this.pending) { const p = this.pending; this.pending = null; try { this.aiDecide(p); } catch (e) { this.finish(e); } if (this.phase !== 'over') { this.phase = 'run'; this.advance(); } }
      else if (this.phase === 'run') this.advance();
      return this.result || { win: false, turn: this.P.max_rounds, reason: 'timeout' };
    }
    // what the AI does at a pending decision
    aiDecide(p) {
      const pl = this.plan, st = this.step;
      if (p.kind === 'main') { pl.main(this, p.step); if (p.step === 1) st.stage = 'combat'; else st.stage = 'end'; return; }
      if (p.kind === 'attack') { pl.combat(this); pl.main(this, 2); st.stage = 'end'; return; }
      if (p.kind === 'respond_removal') {
        const tgt = this.perms.find((q) => q.uid === p.tgt);
        if (tgt && !(pl.respond_removal && pl.respond_removal(this, tgt))) this.finishRemoval(tgt, p.who);
        return;
      }
      if (p.kind === 'respond_wipe') { if (pl.respond_wipe) pl.respond_wipe(this); this.oppWipeResolve(p.who); return; }
      if (p.kind === 'block') {
        const atk = this.opps[p.who].cr.filter((c) => p.atk.includes(c.id));
        this.resolveOppAttack(p.who, atk, pl.blocks ? pl.blocks(this, atk) : defaultBlocks(this, atk));
        return;
      }
      if (p.kind === 'eot') { if (pl.opp_end_step) pl.opp_end_step(this, p.who); }
    }
  }

  function defaultBlocks(g, attackers) {
    const mine = g.creatures().filter((p) => !p.tapped && !g.kws(p).has('cant_block'));
    const blocks = {}, used = new Set();
    let total = attackers.reduce((s, c) => s + Math.max(0, g.opower(c)), 0);
    const fv = (p) => g.plan.fodder_value(g, p);
    for (const c of attackers.slice().sort((a, b) => g.opower(b) - g.opower(a))) {
      const elig = mine.filter((p) => !used.has(p.uid) && (!c.fly || g.kws(p).has('flying') || g.kws(p).has('reach')));
      if (!elig.length) continue;
      const cp = g.opower(c), ct = g.otough(c);
      const good = elig.filter((p) => (g.power(p) >= ct || g.kws(p).has('deathtouch')) && (g.tough(p) > cp && !c.dt));
      const fod = elig.filter((p) => fv(p) <= 0.5);
      const minFv = (arr) => arr.reduce((a, b) => (fv(b) < fv(a) ? b : a));
      let pick = null;
      if (good.length) pick = minFv(good);
      else if (fod.length && (cp >= 3 || g.life <= 20)) pick = minFv(fod);
      else if (total >= g.life) pick = minFv(elig);
      if (pick) { used.add(pick.uid); blocks[c.id] = pick.uid; total -= cp; }
    }
    return blocks;
  }

  const PLANS = {};
  return { CARDS, LANDS, BASE, card, land, Game, RNG, Win, Lose, PLANS, defaultBlocks, removeOne, inc, has, newOC };
})();
if (typeof module !== 'undefined') module.exports = CL;

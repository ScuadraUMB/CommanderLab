// Your options in a shared-engine game (Yawgmoth): every decision the engine stops for.
// Each option is {key, label, card, kind, run(g), ends}. run() works on uids, so it can be applied
// to a clone for grading. ends: the decision is over and the game runs on to the next one.
const CLH = (() => {
  const { CARDS, LANDS } = CL;
  const uniq = (a) => [...new Set(a)];
  const byUid = (g, uid) => g.perms.find((p) => p.uid === uid);
  const groupKey = (p) => `${p.name}${p.plus ? '+' + p.plus : ''}${p.minus ? '-' + p.minus : ''}${p.token ? '' : '#'}`;
  // one representative per kind of creature, so twelve Insects are one choice
  function groups(list) {
    const seen = new Map();
    for (const p of list) { const k = groupKey(p); if (!seen.has(k)) seen.set(k, p); }
    return [...seen.values()];
  }
  const label = (p) => `${p.name}${p.plus ? ` (+${p.plus})` : ''}${p.minus ? ` (−${p.minus})` : ''}`;
  const fmt = (c) => (c[0] ? `{${c[0]}}` : '') + c[1].map((x) => `{${x}}`).join('') || '{0}';
  const oc = (c) => `${c.p - c.minus + c.tp}/${c.t - c.minus + c.tt}${c.fly ? ' flier' : ''}${c.dt ? ' deathtouch' : ''}`;
  const tgtLabel = (g, tgt) => !tgt ? 'no counter' : tgt[0] === 'me' ? `−1/−1 counter on your ${label(tgt[1])}` : `−1/−1 counter on opponent ${tgt[1][0] + 1}'s ${oc(tgt[1][1])}`;
  const encTgt = (tgt) => !tgt ? null : tgt[0] === 'me' ? { me: tgt[1].uid } : { opp: tgt[1][0], cid: tgt[1][1].id };
  const decTgt = (g, t) => {
    if (!t) return null;
    if (t.me !== undefined) { const p = byUid(g, t.me); return p ? ['me', p] : null; }
    const c = g.opps[t.opp].cr.find((x) => x.id === t.cid); return c ? ['opp', [t.opp, c]] : null;
  };

  function yawgActions(g, add, Y, lib) {
    if (!g.has(Y)) return;
    const fods = groups(g.creatures().filter((p) => p.name !== Y));
    if (!fods.length || g.life <= 1) return;
    add('yloop', "Run Yawgmoth's loop: keep sacrificing while it's worth it (the AI's choices)", Y, 'activate', (x) => lib.yawgLoop(x, 'main'));
    for (const f of fods.slice(0, 7)) {
      const ai = lib.chooseTarget(g, f);
      const tg = [ai, null];
      for (const t of tg) {
        if (t === null && ai === null && tg.indexOf(t) === 1) continue;
        const et = encTgt(t), fu = f.uid;
        add(`y:${groupKey(f)}:${et ? JSON.stringify(et) : 'none'}`, `Yawgmoth: pay 1 life, sacrifice ${label(f)}, ${tgtLabel(g, t)}, draw a card`, Y, 'activate',
          (x) => { const ff = byUid(x, fu); if (ff) lib.sacOnce(x, ff, decTgt(x, et), 'yawg'); });
      }
    }
  }
  function seerActions(g, add, Y) {
    if (!g.has('Viscera Seer')) return;
    for (const f of groups(g.creatures().filter((p) => p.name !== Y)).slice(0, 6)) {
      const fu = f.uid;
      add(`seer:${groupKey(f)}`, `Viscera Seer: sacrifice ${label(f)}`, 'Viscera Seer', 'activate', (x) => { const ff = byUid(x, fu); if (ff) x.sac(ff); });
    }
  }
  function instantSpells(g, add, lib, Y) {
    for (const n of uniq(g.hand)) {
      const d = CARDS[n]; if (!d || g.isLand(n)) continue;
      if (!(d.types.has('I') || d.kw.has('flash'))) continue;
      castOptions(g, add, n, lib, Y);
    }
  }
  // the ways to cast card n right now
  function castOptions(g, add, n, lib, Y) {
    const d = CARDS[n];
    if (d.legendary && g.has(n)) return;
    if (d.types.has('P') && g.has(n)) return;
    const [c, p] = g.cost(n);
    const can = (x = 0, alt) => lib.castable(g, n, x, alt);
    const cast = (key, text, o, cost) => add(key, text, n, 'cast', (x) => { x.cast(n, Object.assign({}, o)); }, null, cost);
    if (n === 'Dark Ritual') { if (can()) add('c:' + n, 'Cast Dark Ritual (add {B}{B}{B})', n, 'cast', (x) => { if (x.cast(n)) x.pool.push('B', 'B', 'B'); }, null, [c, p]); return; }
    if (n === 'The Meathook Massacre') {
      const max = Math.max(0, g.manaSources() - c - p.length);
      const xs = uniq([0, lib.meathookX(g), Math.min(max, 2), max]).filter((x) => x <= max).sort((a, b) => a - b);
      for (const X of xs) add(`c:${n}:${X}`, `Cast The Meathook Massacre with X=${X}${X ? ` (every creature gets −${X}/−${X})` : ''}`, n, 'cast', (x) => { x.flags.x_meathook = X; x.cast(n, { x: X }); }, null, [c + X, p]);
      return;
    }
    if (!can() && n !== 'Shriekmaw') return;
    if (n === 'Toxic Deluge') {
      const ts = g.oppCreatures().map(([, cc]) => g.otough(cc));
      const top = Math.min(Math.max(1, ...ts, 1), g.life - 1);
      for (const X of uniq([1, 2, 3, Math.min(top, 6)]).filter((v) => v <= top && v >= 1)) cast(`c:${n}:${X}`, `Cast Toxic Deluge paying ${X} life (all creatures −${X}/−${X})`, { life: X }, [c, p]);
      return;
    }
    if (n === 'Village Rites') {
      for (const f of groups(g.creatures().filter((q) => q.name !== Y)).slice(0, 6)) { const fu = f.uid; cast(`c:${n}:${groupKey(f)}`, `Cast Village Rites sacrificing ${label(f)} (draw 2)`, { sac: fu }, [c, p]); }
      return;
    }
    if (n === 'Undying Evil') {
      for (const t of groups(g.creatures().filter((q) => q.plus === 0 && !q.tkw.includes('undying'))).slice(0, 6)) { const tu = t.uid; cast(`c:${n}:${groupKey(t)}`, `Cast Undying Evil on ${label(t)}`, { target: tu }, [c, p]); }
      return;
    }
    if (n === 'Shriekmaw') {
      if (can()) cast('c:Shriekmaw', 'Cast Shriekmaw (destroy a nonblack creature)', {}, [c, p]);
      if (lib.castable(g, n, 0, [1, ['B']])) add('c:Shriekmaw:evoke', 'Evoke Shriekmaw for {1}{B} (destroy, then it dies)', n, 'cast', (x) => { x.flags.evoke = true; x.cast(n, { alt: [1, ['B']] }); }, null, [1, ['B']]);
      return;
    }
    if (n === 'Diabolic Tutor') {
      const top = lib.tutorScores(g).slice(0, 8).map((t) => t[1]);
      for (const t of top) cast(`c:${n}:${t}`, `Cast Diabolic Tutor for ${t}`, { pick: t }, [c, p]);
      return;
    }
    if (n === 'Deadly Rollick' && g.has(Y)) { cast('c:' + n + ':free', 'Cast Deadly Rollick for free (you control your commander)', { alt: [0, []] }, [0, []]); return; }
    let text = `Cast ${n}`;
    if (d.role === 'removal' && !d.types.has('C')) { const t = lib.bestOpp(g); text += t ? ` on opponent ${t[0] + 1}'s ${oc(t[1])}` : ' (no target)'; if (!t) return; }
    if (n === 'Animate Dead' || n === 'Necromancy') { const b = lib.bestGyCreature(g); if (!b) return; text += ` returning ${b}`; }
    cast('c:' + n, text, {}, [c, p]);
  }

  function mainActions(g, add, Y, lib, step) {
    if (g.flags.bmc_pending === g.round) {
      const life = g.life;
      for (const [k, m, t] of [['none', [], 'no modes'], ['1', [1], 'Treasure (1 life)'], ['2', [2], 'draw a card (2 life)'], ['12', [1, 2], 'Treasure and a card (3 life)'],
        ['123', [1, 2, 3], 'Treasure, a card and a 3/2 (6 life)'], ['23', [2, 3], 'a card and a 3/2 (5 life)']]) {
        const cost = m.reduce((s, v) => s + v, 0);
        if (cost >= life) continue;
        add('bmc:' + k, `Black Market Connections: ${t}`, 'Black Market Connections', 'trigger', (x) => { x.flags.bmc_pending = null; x.flags.bmc_done = x.round; lib.blackMarket(x, m); });
      }
      return;
    }
    if (!g.land_played) for (const n of uniq(g.hand.filter((c) => g.isLand(c)))) {
      const L = LANDS[n];
      let note = L.etb === 'tapped' ? 'enters tapped' : 'enters untapped';
      if (L.etb === 'mdfc') note = g.life > 15 ? 'enters untapped, you pay 3 life' : 'enters tapped';
      if (L.etb === 'castle') note = g.lands.some((x) => LANDS[x.n].swamp) ? 'enters untapped' : 'enters tapped';
      add('land:' + n, `Play ${n.split(' // ').pop()}${n === lib.AG ? ' (the land side)' : ''}`, n, 'land', (x) => x.playLand(n), note);
    }
    if (g.cmd_zone) { const [c, p] = g.cost(Y); if (g.canPay(c, p)) add('cmd', `Cast ${Y} from the command zone`, Y, 'cast', (x) => { x.cast(Y, { zone: 'cmd' }); }, null, [c, p]); }
    for (const n of uniq(g.hand)) {
      if (!CARDS[n] || n === 'BLANK') continue;
      if (n === lib.AG) {
        const X = g.manaSources() - 3;
        if (X >= 1 && lib.castable(g, n, X)) add('c:ag', `Cast Agadeem's Awakening with X=${X} (return creatures with different mana values ${X} or less)`, n, 'cast', (x) => { x.cast(n, { x: X }); }, null, [X, ['B', 'B', 'B']]);
        continue;
      }
      if (g.isLand(n)) continue;
      castOptions(g, add, n, lib, Y);
    }
    yawgActions(g, add, Y, lib);
    seerActions(g, add, Y);
    for (const t of groups(lib.clampTargets(g)).slice(0, 5)) if (g.canPay(1, [])) { const tu = t.uid; add(`clamp:${groupKey(t)}`, `Equip Skullclamp {1} to ${label(t)} (it dies; draw 2)`, 'Skullclamp', 'activate', (x) => { const tt = byUid(x, tu); if (tt) lib.equipClamp(x, tt); }, null, [1, []]); }
    if (g.has('Chittering Witch') && g.canPay(1, ['B'])) {
      const tg = lib.witchTargets(g);
      if (tg.length) { const best = tg.reduce((a, b) => (g.opower(b[1]) > g.opower(a[1]) ? b : a)); for (const f of groups(g.creatures().filter((p) => p.name !== Y)).slice(0, 4)) { const fu = f.uid, ti = best[0], cid = best[1].id; add(`witch:${groupKey(f)}`, `Chittering Witch {1}{B}: sacrifice ${label(f)}, opponent ${ti + 1}'s ${oc(best[1])} gets −2/−2`, 'Chittering Witch', 'activate', (x) => { const ff = byUid(x, fu), cc = x.opps[ti].cr.find((q) => q.id === cid); if (ff && cc) lib.witchActivate(x, ff, [ti, cc]); }, null, [1, ['B']]); } }
    }
    otherActivations(g, add, lib);
    if (g.lands.some((L) => L.n === 'Cabal Coffers') && g.flags.coffers !== g.round && g.pool.length >= 3 && g.pool.includes('C')) {
      const S = g.lands.filter((L) => LANDS[L.n].swamp).length;
      add('coffers', `Activate Cabal Coffers: {2} and tap it for ${S} {B}`, 'Cabal Coffers', 'activate', (x) => { x.flags.coffers = null; if (!lib.coffers(x)) { /* not enough Swamps to be worth it: do it anyway */ x.pool.splice(x.pool.indexOf('C'), 1); x.pool.splice(0, 2); for (let k = 0; k < S; k++) x.pool.push('B'); x.flags.coffers = x.round; } });
    }
    for (const q of g.mine('Liliana, Dreadhorde General')) {
      if (g.flags.lili === g.round) break;
      add('lili:plus', 'Liliana +1: create a 2/2 Zombie', q.name, 'activate', (x) => lib.liliana(x, 'plus'));
      if (q.loy >= 4) add('lili:minus', 'Liliana −4: each player sacrifices two creatures', q.name, 'activate', (x) => lib.liliana(x, 'minus'));
    }
    for (const q of g.mine('Lightning Greaves')) {
      for (const t of groups(g.creatures().filter((p) => p.uid !== q.equip)).slice(0, 5)) { const tu = t.uid; add(`greaves:${groupKey(t)}`, `Equip Lightning Greaves to ${label(t)} (shroud, haste)`, 'Lightning Greaves', 'activate', (x) => { const gq = x.mine('Lightning Greaves')[0]; if (gq) gq.equip = tu; }); }
    }
    add('main:ai', `Let the AI play the rest of this ${step === 1 ? 'main phase' : 'turn'}`, null, 'pass', (x) => { x.plan.main(x, step); if (step === 2) x.step.stage = 'end'; }, null, null, true);
    if (step === 1) add('combat', 'Go to combat', null, 'pass', (x) => {}, null, null, true);
    else add('pass', 'End turn', null, 'pass', (x) => { x.step.stage = 'end'; }, null, null, true);
  }
  function otherActivations(g, add, lib) {
    if (g.gy.includes('Reassembling Skeleton') && g.canPay(1, ['B'])) add('skel', 'Return Reassembling Skeleton {1}{B} (tapped)', 'Reassembling Skeleton', 'activate', (x) => lib.skeletonReturn(x), null, [1, ['B']]);
    if (g.has('Phyrexian Reclamation') && g.canPay(1, ['B']) && g.life > 2) {
      const cs = uniq(g.gy.filter((c) => CARDS[c] && CARDS[c].types.has('C'))).sort((a, b) => CARDS[b].val - CARDS[a].val).slice(0, 4);
      for (const c of cs) add('recl:' + c, `Phyrexian Reclamation {1}{B}, 2 life: return ${c} to your hand`, 'Phyrexian Reclamation', 'activate', (x) => lib.reclaim(x, c), null, [1, ['B']]);
    }
    for (const L of g.lands) {
      if (L.n === 'Castle Locthwain' && g.flags.castle !== g.round && g.pool.length >= 4) add('castle', `Castle Locthwain {1}{B}{B}: draw, then lose life equal to cards in hand (${g.hand.length + 1})`, L.n, 'activate', (x) => lib.castleDraw(x), null, [3, ['B']]);
      if (L.n === 'War Room' && g.flags.war !== g.round && g.pool.length >= 4) add('war', 'War Room {3}, 1 life: draw a card', L.n, 'activate', (x) => lib.warRoom(x), null, [4, []]);
    }
  }

  function legalActions(g) {
    const acts = [];
    const p = g.pending; if (!p) return acts;
    const pl = g.plan, lib = pl.lib, Y = lib.Y;
    const add = (key, lbl, card, kind, run, note, cost, ends) => acts.push({ key, label: lbl, card, kind, run, note, cost, ends: !!ends });
    if (p.kind === 'main') { mainActions(g, add, Y, lib, p.step); return acts; }
    if (p.kind === 'attack') {
      const [i, att] = lib.aiAttackers(g);
      if (i !== null && att.length) add('atk:ai', `Attack opponent ${i + 1} with ${att.map(label).join(', ')} (the AI's attack)`, null, 'attack', (x) => { const [ii, aa] = lib.aiAttackers(x); if (ii !== null) { x.myAttack(aa, ii); lib.decayedSac(x, aa); } }, null, null, true);
      add('atk:none', "Don't attack", null, 'attack', () => {}, null, null, true);
      return acts;
    }
    if (p.kind === 'block') {
      const atk = g.opps[p.who].cr.filter((c) => p.atk.includes(c.id));
      add('blk:ai', "Block the AI's way", null, 'block', (x) => { const a2 = x.opps[p.who].cr.filter((c) => p.atk.includes(c.id)); x.resolveOppAttack(p.who, a2, pl.blocks(x, a2)); }, null, null, true);
      add('blk:none', `No blocks (take ${atk.reduce((s, c) => s + Math.max(0, g.opower(c)), 0)})`, null, 'block', (x) => { const a2 = x.opps[p.who].cr.filter((c) => p.atk.includes(c.id)); x.resolveOppAttack(p.who, a2, {}); }, null, null, true);
      return acts;
    }
    if (p.kind === 'respond_removal') {
      const tgt = byUid(g, p.tgt); if (!tgt) { add('rr:let', 'Continue', null, 'respond', (x) => {}, null, null, true); return acts; }
      const isC = CARDS[tgt.name].types.has('C');
      add('rr:ai', 'Do what the AI would', null, 'respond', (x) => { const t = byUid(x, p.tgt); if (t && !lib.respondRemoval(x, t)) x.finishRemoval(t, p.who); }, null, null, true);
      add('rr:let', `Let it resolve (lose ${tgt.name})`, null, 'respond', (x) => { const t = byUid(x, p.tgt); if (t) x.finishRemoval(t, p.who); }, null, null, true);
      if (isC && tgt.name !== Y && g.has(Y) && g.life > 1) add('rr:yawg', `Sacrifice ${tgt.name} to Yawgmoth in response (1 life, draw)`, Y, 'respond', (x) => { const t = byUid(x, p.tgt); if (t) lib.sacOnce(x, t, lib.chooseTarget(x, t), 'yawg'); }, null, null, true);
      if (isC && g.has('Viscera Seer')) add('rr:seer', `Sacrifice ${tgt.name} to Viscera Seer in response`, 'Viscera Seer', 'respond', (x) => { const t = byUid(x, p.tgt); if (t) x.sac(t); }, null, null, true);
      if (isC && tgt.plus === 0 && g.hand.includes('Undying Evil') && g.pool.includes('B')) add('rr:ue', `Cast Undying Evil on ${tgt.name} (it dies, then returns)`, 'Undying Evil', 'respond', (x) => { const t = byUid(x, p.tgt); if (!t) return; CL.removeOne(x.pool, 'B'); CL.removeOne(x.hand, 'Undying Evil'); x.gy.push('Undying Evil'); CL.inc(x.casts, 'Undying Evil'); t.tkw.push('undying'); x.finishRemoval(t, p.who); }, null, null, true);
      return acts;
    }
    if (p.kind === 'respond_wipe') {
      add('rw:let', 'Let the wipe resolve', null, 'respond', (x) => x.oppWipeResolve(p.who), null, null, true);
      if (lib.outlet(g) && g.creatures().some((q) => q.name !== Y)) add('rw:sac', 'Sacrifice your creatures first (the AI order), then the wipe resolves', Y, 'respond', (x) => { lib.respondWipe(x); x.oppWipeResolve(p.who); }, null, null, true);
      return acts;
    }
    if (p.kind === 'eot') {
      yawgActions(g, add, Y, lib);
      seerActions(g, add, Y);
      instantSpells(g, add, lib, Y);
      otherActivations(g, add, lib);
      add('eot:ai', 'Do what the AI would at this end step', null, 'pass', (x) => lib.oppEndStep(x, p.who), null, null, true);
      add('eot:pass', 'Pass (your turn is next)', null, 'pass', () => {}, null, null, true);
      return acts;
    }
    return acts;
  }
  // a custom attack: {i: opponent, uids: [attackers]}; custom blocks: {cid: uid}
  function customAttack(g, i, uids) {
    const names = uids.map((u) => byUid(g, u)).filter(Boolean).map(label);
    return { key: `atk:${i}:${uids.join(',')}`, label: uids.length ? `Attack opponent ${i + 1} with ${names.join(', ')}` : "Don't attack", kind: 'attack', ends: true,
      run: (x) => { const ps = uids.map((u) => byUid(x, u)).filter((q) => q && !q.tapped); if (ps.length) { x.myAttack(ps, i); x.plan.lib.decayedSac(x, ps); } } };
  }
  function customBlocks(g, blocks) {
    const p = g.pending, parts = [];
    for (const [cid, uid] of Object.entries(blocks)) { const c = g.opps[p.who].cr.find((q) => q.id === +cid), m = byUid(g, uid); if (c && m) parts.push(`${label(m)} blocks the ${oc(c)}`); }
    return { key: 'blk:' + Object.entries(blocks).map(([a, b]) => `${a}=${b}`).sort().join(','), label: parts.length ? parts.join('; ') : 'No blocks', kind: 'block', ends: true,
      run: (x) => { const a2 = x.opps[p.who].cr.filter((c) => p.atk.includes(c.id)); x.resolveOppAttack(p.who, a2, blocks); } };
  }
  function applyAction(g, a) {
    try {
      a.run(g);
      if (a.ends && g.phase !== 'over') g.resume();
    } catch (e) { g.finish(e); }
  }
  return { legalActions, applyAction, customAttack, customBlocks, label, oc, groupKey };
})();
if (typeof module !== 'undefined') module.exports = CLH;

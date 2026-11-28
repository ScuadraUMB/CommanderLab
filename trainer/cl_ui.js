// The trainer UI for decks on the shared engine (Yawgmoth now, Beorn later). The Nekusar UI (ui.js)
// hands the page over to this one when such a deck is picked.
const CLUI = (() => {
  const { CARDS, LANDS } = CL;
  const GRADES = [
    { name: 'Best', cls: 'best' }, { name: 'Excellent', cls: 'exc' }, { name: 'Good', cls: 'good' },
    { name: 'Inaccuracy', cls: 'inac' }, { name: 'Mistake', cls: 'mist' }, { name: 'Blunder', cls: 'blun' }];
  const CUT = { goldfish: [0.08, 0.2, 0.4, 0.8, 1.6], archenemy: [1.5, 3, 6, 12, 24] };
  const TAU = { goldfish: 0.7, archenemy: 10 };
  const DECKS = { yawgmoth: { title: 'Yawgmoth', plan: 'yawgmoth' }, yawgmoth_swaps: { title: 'Yawgmoth (swap list)', plan: 'yawgmoth' } };
  const KEY = 'commander-lab-trainer';
  const tick = () => new Promise((r) => setTimeout(r, 0));
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const S = { active: false, deck: 'yawgmoth', mode: 'goldfish', analysis: true, seed: 1, g: null, keys: [], decisions: [], log: [], sel: null,
    busy: false, cache: null, hint: null, bottomLeft: 0, custom: null, flash: '' };

  // ------------------------------------------------------------ grading
  function score(mode, results) {
    const n = results.length;
    if (mode === 'goldfish') { const t = results.map((r) => (r.win ? r.turn : 17)); const m = t.reduce((a, b) => a + b, 0) / n; return { v: -m, show: m, raw: t.map((x) => -x) }; }
    const w = results.map((r) => (r.win ? 100 : 0)); const m = w.reduce((a, b) => a + b, 0) / n; return { v: m, show: m, raw: w };
  }
  function gradeOf(mode, loss) { const c = CUT[mode]; let i = 0; while (i < c.length && loss > c[i]) i++; return GRADES[i]; }
  async function analyze(g, opts, onProgress) {
    const k = opts.length, N = Math.max(60, Math.min(220, Math.round(1500 / k)));
    const res = opts.map(() => []);
    const seed0 = 7919 * (S.decisions.length + 1) + 31 * g.round + S.seed;
    let t = performance.now();
    for (let j = 0; j < N; j++) {
      const base = opts.base(seed0 + j);
      for (let a = 0; a < k; a++) res[a].push(opts.play(base.clone(false), opts[a]));
      if (performance.now() - t > 25) { onProgress((j + 1) / N); await tick(); t = performance.now(); }
    }
    const sc = res.map((r) => score(S.mode, r));
    let best = 0; for (let a = 1; a < k; a++) if (sc[a].v > sc[best].v) best = a;
    return opts.map((o, a) => {
      const diffs = sc[best].raw.map((x, j) => x - sc[a].raw[j]);
      const loss = diffs.reduce((p, q) => p + q, 0) / N;
      const sd = Math.sqrt(diffs.reduce((p, q) => p + (q - loss) ** 2, 0) / N), se = sd / Math.sqrt(N);
      const eff = Math.max(0, loss - se);
      return { label: o.label, key: o.key, show: sc[a].show, loss, se, eff, grade: gradeOf(S.mode, eff), best: a === best, n: N };
    });
  }
  const withPlay = (g, acts) => {
    acts.base = (seed) => g.rollout(seed);
    acts.play = (c, a) => { a.key === '__mull' ? null : CLH.applyAction(c, a); return c.phase === 'over' ? c.result : c.playOut(); };
    return acts;
  };
  function worstCards(g, hand, k) {
    const h = hand.slice(), out = [];
    for (let i = 0; i < k; i++) {
      const nl = h.filter((c) => g.isLand(c)).length;
      const pick = nl > 4 ? h.find((c) => g.isLand(c)) : (h.filter((c) => !g.isLand(c)).sort((a, b) => CARDS[b].mv - CARDS[a].mv)[0] || h[0]);
      out.push(pick); h.splice(h.indexOf(pick), 1);
    }
    return out;
  }
  function mullOpts(g) {
    const opts = [{ key: 'keep', label: 'Keep this hand' }, { key: 'mull', label: 'Mulligan' }];
    opts.base = (seed) => g.rollout(seed);
    opts.play = (c, o) => {
      if (o.key === 'mull') { c.lib.push(...c.hand); c.hand = []; c.rng.shuffle(c.lib); c.drawOpening(); for (const x of worstCards(c, c.hand, c.mulls)) c.bottom(x); c.mulls++; }
      return c.playOut();
    };
    return opts;
  }

  // ------------------------------------------------------------ game flow
  function addLog(msg, cls) { S.log.unshift({ msg, cls }); if (S.log.length > 120) S.log.pop(); }
  function flush(g) { if (g.events.length) { for (const e of g.events) addLog(e, 'opp'); g.events = []; } }
  const snapLife = (g) => ({ life: g.opps.map((o) => o.life), my: g.life, round: g.round });
  function lifeLine(b, g) {
    const parts = [];
    g.opps.forEach((o, i) => { const d = b.life[i] - o.life; if (d > 0) parts.push(`opponent ${i + 1} −${d}`); });
    if (g.life !== b.my) parts.push(`you ${g.life > b.my ? '+' : '−'}${Math.abs(g.life - b.my)}`);
    return parts.join(', ');
  }
  function newGame(seed, keys) {
    S.seed = seed; S.keys = []; S.decisions = []; S.log = []; S.sel = null; S.cache = null; S.hint = null; S.bottomLeft = 0; S.custom = null; S.flash = '';
    const D = CL_DECKS[S.deck];
    S.g = new CL.Game(D.main, D.cmd, { mode: S.mode }, seed, CL.PLANS[DECKS[S.deck].plan], { manual: true });
    addLog(`New game. You're in seat ${S.g.seat + 1} of 4${S.g.seat === 0 ? ', so you skip your first draw' : ''}.`);
    if (keys) for (const k of keys) replay(k);
    render();
  }
  function findAction(g, key) {
    if (/^atk:\d+:/.test(key)) { const [, i, u] = key.split(':'); return CLH.customAttack(g, +i, u ? u.split(',').map(Number) : []); }
    if (key.startsWith('blk:') && !['blk:ai', 'blk:none'].includes(key)) {
      const b = {}; for (const kv of key.slice(4).split(',').filter(Boolean)) { const [c, u] = kv.split('='); b[c] = +u; }
      return CLH.customBlocks(g, b);
    }
    return CLH.legalActions(g).find((a) => a.key === key);
  }
  function replay(k) {
    if (k === 'keep') doKeep(); else if (k === 'mull') doMull(); else if (k.startsWith('bottom:')) doBottom(k.slice(7));
    else { const a = findAction(S.g, k); if (a) doAction(a); }
  }
  // decisions with nothing real to choose run on by themselves (the end step before your turn when you have nothing to do)
  function autoSkip(g) {
    for (let k = 0; k < 50 && g.pending; k++) {
      const acts = CLH.legalActions(g), p = g.pending;
      const trivial = (p.kind === 'eot' && acts.every((a) => a.key === 'eot:ai' || a.key === 'eot:pass') && !g.has(g.plan.cmd) && !g.gy.includes('Reassembling Skeleton') && !g.hand.includes("Liliana's Standard Bearer"))
        || (p.kind === 'respond_wipe' && acts.length === 1) || (p.kind === 'respond_removal' && acts.filter((a) => a.key !== 'rr:ai').length === 1);
      if (!trivial) return;
      CLH.applyAction(g, acts.find((a) => /:ai$|:let$/.test(a.key)) || acts[0]);
    }
  }
  function doKeep() { const g = S.g; S.keys.push('keep'); g.start(); autoSkip(g); flush(g); if (g.phase === 'over') endGame(); }
  function doMull() { const g = S.g; S.keys.push('mull'); S.bottomLeft = g.humanMulligan(); addLog(S.bottomLeft ? `Mulligan ${g.mulls}: put ${S.bottomLeft} card${S.bottomLeft > 1 ? 's' : ''} on the bottom.` : 'Free mulligan: new 7.'); }
  function doBottom(c) { S.g.bottom(c); S.bottomLeft--; S.keys.push('bottom:' + c); if (!S.bottomLeft) addLog('Hand set. Keep it or mulligan again.'); }
  function doAction(a) {
    const g = S.g; S.keys.push(a.key);
    const b = snapLife(g);
    g.events = [];
    const own = [];
    const hand0 = g.hand.length;
    CLH.applyAction(g, a);
    autoSkip(g);
    if (!a.ends || a.kind === 'attack') { const ll = lifeLine(b, g); own.push(`${a.label}${ll ? ': ' + ll : ''}.`); }
    else if (a.kind !== 'pass' || a.key === 'main:ai') own.push(`${a.label}.`);
    for (const l of own) addLog(l);
    flush(g);
    S.sel = null; S.cache = null; S.hint = null; S.custom = null; S.flash = '';
    if (g.phase === 'over') endGame();
  }
  const reasonText = (r) => ({ died: 'you ran out of life', opponent_won: 'another player won', decked: 'you drew from an empty library', timeout: 'no win by turn 16' }[r] || r);
  function endGame() { const r = S.g.result; addLog(r.win ? `You won on turn ${r.turn}.` : `Game over on turn ${r.turn}: ${reasonText(r.reason)}.`, r.win ? 'win' : 'loss'); }

  async function choose(key, custom) {
    if (S.busy) return;
    const g = S.g;
    const isMull = g.phase === 'mull';
    const opts = isMull ? mullOpts(g) : withPlay(g, CLH.legalActions(g));
    if (custom && !opts.find((o) => o.key === custom.key)) opts.push(custom);
    const chosen = opts.find((o) => o.key === key);
    if (!chosen) return;
    if (S.analysis && opts.length > 1) {
      let an = S.cache;
      if (!an || an.length !== opts.length) { S.busy = true; render(); an = await analyze(g, opts, progress); S.busy = false; }
      const mine = an.find((x) => x.key === key), best = an.find((x) => x.best);
      S.decisions.push({ turn: isMull ? 0 : g.round, what: isMull ? 'Mulligan' : phaseName(g), label: chosen.label, grade: mine.grade, eff: mine.eff, show: mine.show,
        best: best.label, bestShow: best.show, n: mine.n, table: an.slice().sort((p, q) => q.best - p.best || p.loss - q.loss).slice(0, 7) });
    }
    S.cache = null; S.hint = null;
    if (isMull) { if (key === 'keep') doKeep(); else doMull(); } else doAction(chosen);
    render(); save();
  }
  async function hint() {
    if (S.busy || !S.g || S.g.phase === 'over' || S.bottomLeft) return;
    const g = S.g, opts = g.phase === 'mull' ? mullOpts(g) : withPlay(g, CLH.legalActions(g));
    if (opts.length < 2) return;
    S.busy = true; render();
    S.cache = await analyze(g, opts, progress); S.busy = false;
    S.hint = S.cache.find((x) => x.best).label; render();
  }
  function progress(f) { const p = $('prog'); if (p) p.style.width = Math.round(f * 100) + '%'; }

  // ------------------------------------------------------------ rendering
  const TYPE = { C: 'Creature', A: 'Artifact', E: 'Enchantment', I: 'Instant', S: 'Sorcery', P: 'Planeswalker', X: '' };
  const typeOf = (n) => (LANDS[n] && !CARDS[n]) ? 'Land' : (n.includes(' // ') ? 'Sorcery // Land' : [...CARDS[n].types].map((t) => TYPE[t]).join(' '));
  function cardColor(n) {
    if (LANDS[n] && !CARDS[n]) return 'land';
    const d = CARDS[n]; if (!d) return 'art';
    if (d.colors.has('B')) return 'black';
    return d.colors.size ? 'gold' : 'art';
  }
  function pips(n) {
    const d = CARDS[n]; if (!d || (LANDS[n] && !CARDS[n])) return '';
    let h = d.X ? '<i class="p p-c">X</i>' : '';
    if (d.g || !d.pips.length) h += `<i class="p p-c">${d.g}</i>`;
    for (const p of d.pips) h += `<i class="p p-${p.toLowerCase()}">${p}</i>`;
    return h;
  }
  const costPips = (s) => s.replace(/\{(\w)\}/g, (_, c) => `<i class="p p-${'UBRGW'.includes(c) ? c.toLowerCase() : 'c'}">${c}</i>`);
  const short = (n) => n.split(' // ')[0];
  function tile(n, extra = '', attrs = '', sub = '') {
    return `<button class="card ${cardColor(n)} ${extra}" ${attrs}><span class="nm">${esc(short(n))}</span><span class="cost">${pips(n)}</span><span class="ty">${sub || typeOf(n)}</span></button>`;
  }
  const ocText = (g, c) => `${g.opower(c)}/${g.otough(c)}${c.fly ? ' flying' : ''}${c.reach ? ' reach' : ''}${c.dt ? ' deathtouch' : ''}${c.tok ? ' token' : ''}`;
  function oppHtml(g) {
    return g.opps.map((o, i) => {
      const dead = o.life <= 0, w = Math.max(0, Math.min(100, o.life / 40 * 100));
      const cr = S.mode === 'goldfish' ? '' : `<div class="ocr">${o.cr.length ? o.cr.map((c) => `<span class="oc${c.tapped ? ' tapped' : ''}">${esc(ocText(g, c))}</span>`).join('') : '<span class="muted small">no creatures</span>'}</div>`;
      return `<div class="opp ${dead ? 'dead' : ''}"><div class="oh"><span>Opponent ${i + 1}</span><b>${dead ? 'out' : o.life}</b></div>
        <div class="bar"><i style="width:${w}%"></i></div><div class="om"><span>${o.hand} in hand</span><span>${o.lands} lands</span></div>${cr}</div>`;
    }).join('');
  }
  function phaseName(g) {
    const p = g.pending; if (!p) return '';
    return { main: p.step === 1 ? 'Main phase' : 'Second main phase', attack: 'Combat', block: `Blocks vs opponent ${p.who + 1}`,
      respond_removal: 'Removal response', respond_wipe: 'Wipe response', eot: `End of opponent ${p.who + 1}'s turn` }[p.kind] || p.kind;
  }
  function poolHtml(g) {
    const cnt = {}; for (const u of g.pool) cnt[u] = (cnt[u] || 0) + 1;
    const units = Object.entries(cnt).map(([c, k]) => `<span class="mu"><i class="p p-${c === 'B' ? 'b' : 'c'}">${c}</i>×${k}</span>`).join('') || '<span class="muted">none</span>';
    return `<span class="lbl">Mana left</span>${units}<span class="lbl">${g.land_played ? 'Land played' : 'Land drop open'}</span><span class="lbl muted small">mana is paid for you</span>`;
  }
  function permSub(g, p) {
    const d = CARDS[p.name]; const bits = [];
    if (d.types.has('C')) bits.push(`${g.power(p)}/${g.tough(p)}`);
    if (d.types.has('P')) bits.push(`loyalty ${p.loy}`);
    if (p.plus) bits.push(`+1/+1 ×${p.plus}`);
    if (p.minus) bits.push(`−1/−1 ×${p.minus}`);
    if (p.tkw.includes('undying')) bits.push('undying');
    const eq = g.perms.filter((q) => q.equip === p.uid).map((q) => q.name === 'Skullclamp' ? 'clamped' : 'Greaves');
    bits.push(...eq);
    if (p.tapped) bits.push('tapped');
    else if (d.types.has('C') && p.sick) bits.push('sick');
    return bits.join(' · ') || typeOf(p.name);
  }
  function boardHtml(g, acts) {
    const srcs = new Set(acts.map((a) => a.card));
    const gr = (f) => g.perms.filter(f);
    const groups = [['Creatures and planeswalkers', gr((p) => CARDS[p.name].types.has('C') || CARDS[p.name].types.has('P'))],
      ['Enchantments', gr((p) => CARDS[p.name].types.has('E'))], ['Artifacts', gr((p) => CARDS[p.name].types.has('A') && !CARDS[p.name].types.has('C'))]];
    let h = '';
    for (const [title, list] of groups) {
      if (!list.length) continue;
      const tiles = new Map();   // stack identical tokens
      for (const p of list) {
        const sub = permSub(g, p), k = p.token ? p.name + '|' + sub : 'u' + p.uid;
        if (tiles.has(k)) tiles.get(k).n++; else tiles.set(k, { p, sub, n: 1 });
      }
      h += `<div class="zone"><h4>${title}</h4><div class="row">${[...tiles.values()].map(({ p, sub, n }) => {
        const sel = S.custom ? customAttr(g, p) : '';
        return tile(p.name, (srcs.has(p.name) ? 'ok ' : '') + (S.sel === p.name ? 'on ' : '') + (p.tapped ? 'tapped ' : '') + sel, `data-sel="${esc(p.name)}" data-uid="${p.uid}"`, (n > 1 ? `×${n} · ` : '') + sub);
      }).join('')}</div></div>`;
    }
    h += `<div class="zone"><h4>Lands (${g.lands.length})</h4><div class="lands">${g.lands.map((L) => `<button class="lchip${srcs.has(L.n) ? ' ok' : ''}" data-sel="${esc(L.n)}">${esc(L.n.split(' // ').pop())}</button>`).join('') || '<span class="muted">none yet</span>'}</div></div>`;
    return h || '<p class="muted">Nothing on the battlefield.</p>';
  }
  function customAttr(g, p) {
    const c = S.custom;
    if (c.kind === 'attack') return c.uids.includes(p.uid) ? 'on ' : '';
    return Object.values(c.blocks).includes(p.uid) ? 'on ' : '';
  }
  function detailHtml(g, acts) {
    const n = S.sel;
    if (!n) return '<p class="muted">Pick a card in your hand or on the battlefield to read it and see what you can do with it.</p>';
    const text = (CL_DECKS[S.deck].text[n] || CL_DECKS[S.deck].text[short(n)] || '').split('\n');
    const mine = acts.filter((a) => a.card === n);
    const d = CARDS[n];
    const salt = d && d.salt !== null && d.role !== 'token' ? ` · salt ${d.salt.toFixed(2)}` : '';
    return `<div class="dt ${cardColor(n)}"><div class="dn"><b>${esc(n)}</b><span>${pips(n)}</span></div><div class="dty">${esc(text[0] || typeOf(n))}${salt}</div>
      <p class="otext">${costPips(esc(text.slice(1).join('\n')))}</p>
      ${mine.length ? mine.map((a) => actBtn(a, 'act')).join('') : (g.pending ? '<p class="muted">Nothing to do with this card right now.</p>' : '')}</div>`;
  }
  const actBtn = (a, cls = '') => `<button class="${cls} ${a.ends && a.kind !== 'pass' ? '' : ''}" data-clact="${esc(a.key)}">${costPips(esc(a.label))}${a.note ? `<small>${esc(a.note)}</small>` : ''}</button>`;
  function promptHtml(g) {
    const p = g.pending; if (!p) return '';
    if (p.kind === 'respond_removal') { const t = g.perms.find((q) => q.uid === p.tgt); return `Opponent ${p.who + 1} casts removal on your <b>${esc(t ? t.name : '?')}</b>. Respond?`; }
    if (p.kind === 'respond_wipe') return `Opponent ${p.who + 1} casts a board wipe. Respond before it resolves?`;
    if (p.kind === 'block') { const atk = g.opps[p.who].cr.filter((c) => p.atk.includes(c.id)); return `Opponent ${p.who + 1} attacks you with ${atk.map((c) => esc(ocText(g, c))).join(', ')}. Blocks?`; }
    if (p.kind === 'attack') return 'Declare attackers.';
    if (p.kind === 'eot') return `End of opponent ${p.who + 1}'s turn. Your turn is next: any instant-speed plays?`;
    if (p.kind === 'main' && g.flags.bmc_pending === g.round) return 'Black Market Connections triggers: choose modes.';
    return '';
  }
  function customHtml(g) {
    const c = S.custom, p = g.pending;
    if (c.kind === 'attack') {
      const L = g.living();
      return `<div class="custom"><p>Tap your creatures on the battlefield to toggle them as attackers (${c.uids.length} chosen).</p>
        <label>Attack <select id="clatk">${L.map((i) => `<option value="${i}" ${i === c.i ? 'selected' : ''}>opponent ${i + 1} (${g.opps[i].life} life, ${g.opps[i].cr.filter((x) => !x.tapped).length} untapped creatures)</option>`).join('')}</select></label>
        <div class="bar"><button class="primary" id="clgo">Attack</button><button id="clcancel">Cancel</button></div></div>`;
    }
    const atk = g.opps[p.who].cr.filter((x) => p.atk.includes(x.id));
    const mine = g.creatures().filter((q) => !q.tapped && !g.kws(q).has('cant_block'));
    return `<div class="custom"><p>Choose a blocker for each attacker.</p>${atk.map((a) => {
      const elig = mine.filter((q) => !a.fly || g.kws(q).has('flying') || g.kws(q).has('reach'));
      return `<label class="blk">${esc(ocText(g, a))} <select data-blk="${a.id}"><option value="">no block</option>${elig.map((q) => `<option value="${q.uid}" ${c.blocks[a.id] === q.uid ? 'selected' : ''}>${esc(q.name)} ${g.power(q)}/${g.tough(q)}</option>`).join('')}</select></label>`;
    }).join('')}<div class="bar"><button class="primary" id="clgo">Block</button><button id="clcancel">Cancel</button></div></div>`;
  }
  function coachHtml() {
    const d = S.decisions;
    const acc = d.length ? d.reduce((a, x) => a + 100 * Math.exp(-x.eff / TAU[S.mode]), 0) / d.length : null;
    let h = `<div class="acc"><div><span>Accuracy</span><b>${acc === null ? '—' : acc.toFixed(0)}</b></div><div class="tally">${GRADES.map((G) => { const k = d.filter((x) => x.grade.name === G.name).length; return `<span class="gr ${G.cls}${k ? '' : ' zero'}">${k}<em>${G.name}</em></span>`; }).join('')}</div></div>`;
    if (S.busy) h += `<div class="busy"><span>Playing out every option…</span><div class="pbar"><i id="prog"></i></div></div>`;
    else if (S.hint) h += `<div class="hint">Best here: <b>${costPips(esc(S.hint))}</b></div>`;
    const last = d[d.length - 1];
    if (last) {
      h += `<div class="last"><div class="lg"><span class="gr big ${last.grade.cls}">${last.grade.name}</span><span class="when">${last.turn ? 'Turn ' + last.turn + ' · ' : ''}${esc(last.what)}</span></div>
        <p>You: <b>${costPips(esc(last.label))}</b></p>
        ${last.grade.name !== 'Best' ? `<p>Best: <b>${costPips(esc(last.best))}</b></p>` : (last.label !== last.best ? `<p class="muted small">Within sampling noise of the top option (${costPips(esc(last.best))}).</p>` : '')}
        <table><thead><tr><th>Option</th><th class="r">${S.mode === 'goldfish' ? 'Avg kill turn' : 'Win chance'}</th></tr></thead><tbody>
        ${last.table.map((o) => `<tr class="${o.label === last.label ? 'me' : ''}"><td>${costPips(esc(o.label))}</td><td class="r">${S.mode === 'goldfish' ? o.show.toFixed(2) : o.show.toFixed(0) + '%'}</td></tr>`).join('')}</tbody></table>
        <p class="muted small">${last.n} playouts per option, same reshuffled futures for each.${S.mode === 'goldfish' ? ' Unfinished games count as turn 17.' : ''}</p></div>`;
    } else if (!S.busy) h += `<p class="muted">${S.analysis ? 'Every choice you make gets played out against the alternatives by the deck-simulation AI.' : 'Grading is off. Turn it on to rate your moves.'}</p>`;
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
    const g = S.g, Y = g.plan.cmd;
    const acts = g.pending ? CLH.legalActions(g) : [];
    $('opps').innerHTML = oppHtml(g);
    const [cg, cp] = g.cost(Y);
    const cmd = g.has(Y) ? 'on the battlefield' : g.cmd_zone ? `command zone, costs ${cg + cp.length}` : 'elsewhere';
    const ae = S.mode !== 'goldfish' && g.round >= 1 && g.phase !== 'mull' ? `<span>${Math.round(g.pMe() * 100)}% of the table's attention on you</span>` : '';
    $('status').innerHTML = `<b>${g.phase === 'mull' ? 'Opening hand' : 'Turn ' + g.round}</b>${g.pending ? `<span class="ph">${esc(phaseName(g))}</span>` : ''}<span>Life ${g.life}</span><span>Library ${g.lib.length}</span><span>${esc(short(Y).split(',')[0])}: ${cmd}</span>${ae}`;
    $('pool').innerHTML = g.phase === 'mull' ? '<span class="lbl">Mulligan decision</span>' : poolHtml(g);
    $('stack').hidden = true;
    $('flash').textContent = S.flash; $('flash').hidden = !S.flash;
    const pr = promptHtml(g);
    const handActs = new Set(acts.map((a) => a.card));
    $('handlbl').innerHTML = `Hand (${g.hand.length})` + (g.gy.length ? ` <button class="link" id="clgy">Graveyard (${g.gy.length})</button>` : '');
    let hh = g.phase === 'mull' && S.bottomLeft ? `<p class="ask">Choose ${S.bottomLeft} card${S.bottomLeft > 1 ? 's' : ''} to put on the bottom.</p>` : '';
    $('hand').innerHTML = hh + g.hand.slice().sort((a, b) => (g.isLand(b) - g.isLand(a)) || a.localeCompare(b)).map((n) => tile(n, (handActs.has(n) ? 'ok' : '') + (S.sel === n ? ' on' : ''), `data-sel="${esc(n)}" data-hand="1"`)).join('');
    $('detail').innerHTML = detailHtml(g, acts);
    $('board').innerHTML = boardHtml(g, acts);
    let bar = pr ? `<p class="ask">${pr}</p>` : '';
    if (g.phase === 'mull') { if (!S.bottomLeft) bar += `<button class="primary" data-clmull="keep">Keep</button><button data-clmull="mull">Mulligan${g.mulls ? ` (bottom ${g.mulls})` : ' (free)'}</button>`; }
    else if (S.custom) bar += customHtml(g);
    else if (g.pending) {
      const onBoard = new Set([...g.perms.map((p) => p.name), ...g.lands.map((L) => L.n), ...g.hand]);
      const p = g.pending;
      const showAll = p.kind !== 'main';
      for (const a of acts) {
        if (a.ends) continue;
        if (showAll || a.key === 'yloop' || !a.card || !onBoard.has(a.card) || a.kind === 'trigger') bar += actBtn(a);
      }
      if (p.kind === 'attack') bar += '<button id="clcustom">Choose attackers…</button>';
      if (p.kind === 'block') bar += '<button id="clcustom">Choose blockers…</button>';
      for (const a of acts) if (a.ends) bar += `<button class="${a.kind === 'pass' && a.key !== 'main:ai' && a.key !== 'eot:ai' ? 'primary' : ''}" data-clact="${esc(a.key)}">${costPips(esc(a.label))}</button>`;
    }
    if (g.phase !== 'over') bar += `<button class="ghost" id="clhint" ${S.busy || S.bottomLeft ? 'disabled' : ''}>Show best move</button>`;
    $('bar').innerHTML = bar;
    $('coach').innerHTML = coachHtml();
    $('log').innerHTML = S.log.map((l) => `<li class="${l.cls || ''}">${costPips(esc(l.msg))}</li>`).join('');
    $('overlay').innerHTML = g.phase === 'over' ? reviewHtml() : '';
    $('overlay').hidden = g.phase !== 'over';
    if (S.busy) document.querySelectorAll('button[data-clact],button[data-clmull],#clgo').forEach((b) => { b.disabled = true; });
  }

  // ------------------------------------------------------------ events (only while active)
  function onClick(e) {
    const b = e.target.closest('button'); if (!b) return false;
    const g = S.g;
    if (b.dataset.clact) { choose(b.dataset.clact); return true; }
    if (b.dataset.clmull) { choose(b.dataset.clmull); return true; }
    if (b.id === 'clhint') { hint(); return true; }
    if (b.id === 'clgy') { addLog('Graveyard: ' + (g.gy.join(', ') || 'empty') + '.'); render(); return true; }
    if (b.id === 'clcustom') {
      const p = g.pending;
      if (p.kind === 'attack') { const [i, att] = g.plan.lib.aiAttackers(g); S.custom = { kind: 'attack', i: i ?? g.living()[0], uids: att.map((q) => q.uid) }; }
      else S.custom = { kind: 'block', blocks: Object.assign({}, g.plan.blocks(g, g.opps[p.who].cr.filter((c) => p.atk.includes(c.id)))) };
      render(); return true;
    }
    if (b.id === 'clcancel') { S.custom = null; render(); return true; }
    if (b.id === 'clgo') {
      const c = S.custom; let a;
      if (c.kind === 'attack') { c.i = +$('clatk').value; a = CLH.customAttack(g, c.i, c.uids.slice().sort((x, y) => x - y)); }
      else { document.querySelectorAll('select[data-blk]').forEach((s) => { if (s.value) c.blocks[s.dataset.blk] = +s.value; else delete c.blocks[s.dataset.blk]; }); a = CLH.customBlocks(g, c.blocks); }
      choose(a.key, a); return true;
    }
    if (b.dataset.uid && S.custom && S.custom.kind === 'attack') {
      const u = +b.dataset.uid, p = g.perms.find((q) => q.uid === u);
      if (p && g.plan.lib.canAttack(g, p) && CARDS[p.name].types.has('C')) { const k = S.custom.uids.indexOf(u); if (k >= 0) S.custom.uids.splice(k, 1); else S.custom.uids.push(u); }
      else S.flash = `${p ? p.name : 'That'} can't attack right now.`;
      render(); return true;
    }
    if (b.dataset.sel) {
      const n = b.dataset.sel;
      if (g.phase === 'mull' && S.bottomLeft && b.dataset.hand) { S.cache = null; S.hint = null; doBottom(n); render(); save(); return true; }
      S.sel = S.sel === n ? null : n; S.flash = ''; render(); return true;
    }
    if (b.id === 'again') { newGame(Math.floor(Math.random() * 1e9)); save(); return true; }
    if (b.id === 'replay') { newGame(S.seed); save(); return true; }
    return false;
  }
  function onChange(e) {
    if (e.target.dataset && e.target.dataset.blk !== undefined && S.custom) { const v = e.target.value; if (v) S.custom.blocks[e.target.dataset.blk] = +v; else delete S.custom.blocks[e.target.dataset.blk]; return true; }
    return false;
  }

  // ------------------------------------------------------------ persistence and hand-over
  function snap() { return { deck: S.deck, mode: S.mode, analysis: S.analysis, seed: S.seed, keys: S.keys, decisions: S.decisions }; }
  function save() { try { localStorage.setItem(KEY, JSON.stringify(snap())); } catch (e) {} }
  function load() { try { return JSON.parse(localStorage.getItem(KEY) || 'null'); } catch (e) { return null; } }
  function chrome() {
    document.querySelector('header h1').innerHTML = `${esc(DECKS[S.deck].title)} <span>Trainer</span>`;
    document.title = `${DECKS[S.deck].title} Trainer`;
    for (const id of ['auto', 'hold']) { const el = $(id); if (el) el.closest('label').style.display = 'none'; }
    const help = $('helpdeck'); if (help) help.innerHTML = HELP;
  }
  const HELP = `<p>Mana is handled for you: your lands and rocks fill a pool at the start of your turn and every cast or activation pays from it. You choose what to cast, which creature to sacrifice to Yawgmoth and where its −1/−1 counter goes, attacks, blocks, and responses to removal and wipes. "Run Yawgmoth's loop" hands the sacrificing to the AI until it stops being worth it.</p>
    <p>Opponents are abstract: a life total, a hand size, lands, and creatures with power, toughness and keywords. In archenemy mode they aim removal, wipes and attacks at you based on the salt of what you've cast.</p>`;
  function activate(deck, data) {
    S.active = true; S.deck = deck;
    const d = data && data.keys && data.deck === deck ? data : null;
    S.mode = $('mode').value === 'archenemy' ? 'archenemy' : 'goldfish'; S.analysis = $('ana').checked;
    chrome();
    if (d) { S.mode = d.mode; $('mode').value = d.mode; S.analysis = d.analysis !== false; $('ana').checked = S.analysis; const dec = d.decisions || []; newGame(d.seed, d.keys); S.decisions = dec; render(); }
    else newGame(Math.floor(Math.random() * 1e9));
    save();
  }
  function settings() { S.mode = $('mode').value; S.analysis = $('ana').checked; }
  return { S, DECKS, activate, onClick, onChange, newGame: (seed) => { settings(); newGame(seed ?? Math.floor(Math.random() * 1e9)); save(); },
    setAnalysis: (v) => { S.analysis = v; render(); save(); }, load, save, snap, render, esc: (s) => s };
})();
if (typeof module !== 'undefined') module.exports = CLUI;

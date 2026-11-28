// Yawgmoth, Thran Physician: card definitions and AI, ported from decks/yawgmoth/cards.py and plan.py.
(() => {
  const { CARDS, LANDS, card, land, PLANS, removeOne, inc, defaultBlocks, newOC } = CL;
  const Y = 'Yawgmoth, Thran Physician';
  const B = ['B'];
  const MIK = 'Mikaeus, the Unhallowed', PIT = 'Treacherous Pit-Dweller';

  // ---------------------------------------------------------------- cards
  card(Y, '2BB', 'C', { pt: [2, 4], sub: ['Human', 'Cleric'], threat: 10, role: 'commander', val: 10, key: true });
  const ba = (g, q, ev) => { g.drainTarget(1, q.name); g.gain(1); };
  card('Blood Artist', '1B', 'C', { pt: [0, 1], sub: ['Vampire'], threat: 5, role: 'payoff', val: 5, dies: ba });
  card('Falkenrath Noble', '3B', 'C', { pt: [2, 2], kw: ['flying'], sub: ['Vampire'], threat: 5, role: 'payoff', val: 5, dies: ba });
  card('Zulaport Cutthroat', '1B', 'C', { pt: [1, 1], sub: ['Human'], threat: 5, role: 'payoff', val: 5,
    dies: (g, q, ev) => { if (ev.mine) g.gain(g.drainEach(1, q.name)); } });
  card('Vindictive Vampire', '3B', 'C', { pt: [2, 3], sub: ['Vampire'], threat: 5, role: 'payoff', val: 5,
    dies: (g, q, ev) => { if (ev.mine && ev.perm !== q && ev.perm.uid !== q.uid) { g.drainEach(1, q.name); g.gain(1); } } });
  card('Bastion of Remembrance', '2B', 'E', { threat: 4, role: 'payoff', val: 4,
    etb: (g) => g.token('Human Soldier Token'), dies: (g, q, ev) => { if (ev.mine) g.gain(g.drainEach(1, q.name)); } });
  card('Human Soldier Token', '0', 'C', { pt: [1, 1], sub: ['Human'], colors: ['W'], role: 'token', val: 0.2 });
  const isCre = (n) => CARDS[n] && CARDS[n].types.has('C');
  card('Syr Konrad, the Grim', '3BB', 'C', { pt: [5, 4], sub: ['Human', 'Knight'], threat: 5, role: 'payoff', val: 5,
    dies: (g, q, ev) => { if (!ev.perm || ev.perm.uid !== q.uid) g.drainEach(1, q.name); },
    on_discard: (g, q, cards) => { for (const c of cards) if (isCre(c)) g.drainEach(1, q.name); },
    on_left_gy: (g, q, name) => { if (isCre(name)) g.drainEach(1, q.name); } });
  card('Kokusho, the Evening Star', '4BB', 'C', { pt: [5, 5], kw: ['flying'], sub: ['Dragon', 'Spirit'], threat: 6, role: 'payoff', val: 6,
    dies: (g, q, ev) => { if (ev.perm && ev.perm.uid === q.uid) g.gain(g.drainEach(5, q.name)); } });
  const devotion = (g) => g.perms.filter((q) => !q.token).reduce((s, q) => s + CARDS[q.name].pips.filter((x) => x === 'B').length, 0);
  card('Gray Merchant of Asphodel', '3BB', 'C', { pt: [2, 4], sub: ['Zombie'], threat: 4, role: 'payoff', val: 4,
    etb: (g, p) => { const t = g.drainEach(devotion(g), p.name); g.gain(t); g.L(`Gray Merchant drained ${t} in all.`); } });
  card('The Meathook Massacre', 'XBB', 'E', { threat: 7, role: 'payoff', val: 6, legendary: true,
    etb: (g) => { const x = g.flags.x_meathook || 0; delete g.flags.x_meathook;
      if (x) { for (const q of g.creatures()) { q.tp -= x; q.tt -= x; } for (const [, c] of g.oppCreatures()) { c.tp -= x; c.tt -= x; } g.sba(); } },
    dies: (g, q, ev) => { if (ev.mine) g.drainEach(1, q.name); else g.gain(1); } });
  card('Massacre Wurm', '3BBB', 'C', { pt: [6, 5], sub: ['Phyrexian', 'Wurm'], threat: 7, role: 'payoff', val: 6,
    etb: (g) => { for (const [, c] of g.oppCreatures()) { c.tp -= 2; c.tt -= 2; } g.sba(); },
    dies: (g, q, ev) => { if (!ev.mine) g.drain(ev.opp, 2, q.name); } });
  card('Ayara, First of Locthwain', 'BBB', 'C', { pt: [2, 3], sub: ['Elf', 'Noble'], threat: 5, role: 'payoff', val: 5,
    on_enter: (g, q, np) => { if (CARDS[np.name].types.has('C') && CARDS[np.name].colors.has('B')) g.gain(g.drainEach(1, q.name)); } });
  card('Viscera Seer', 'B', 'C', { pt: [1, 1], sub: ['Vampire', 'Wizard'], threat: 3, role: 'outlet', val: 3 });
  const pact = (g, q, ev) => { if (ev.mine) for (const i of g.living()) g.oppSacrifice(i, 1); };
  card('Grave Pact', '1BBB', 'E', { threat: 8, role: 'engine', val: 6, dies: pact, key: true });
  card('Dictate of Erebos', '3BB', 'E', { kw: ['flash'], threat: 8, role: 'engine', val: 6, dies: pact, key: true });
  card('Midnight Reaper', '2B', 'C', { pt: [3, 2], sub: ['Zombie', 'Knight'], threat: 4, role: 'draw', val: 4,
    dies: (g, q, ev) => { if (ev.mine && !ev.token) { g.loseLife(1); g.draw(1); } } });
  card('Pitiless Plunderer', '3B', 'C', { pt: [1, 4], sub: ['Human', 'Pirate'], threat: 4, role: 'ramp', val: 4,
    dies: (g, q, ev) => { if (ev.mine && ev.perm.uid !== q.uid) g.token('Treasure'); } });
  card('Pawn of Ulamog', '1BB', 'C', { pt: [2, 1], sub: ['Vampire', 'Shaman'], threat: 3, role: 'fodder', val: 2,
    dies: (g, q, ev) => { if (ev.mine && !ev.token) g.token('Eldrazi Spawn'); } });
  card('Carrier Thrall', '1B', 'C', { pt: [2, 1], sub: ['Vampire'], threat: 1, role: 'fodder', val: 1.2,
    dies: (g, q, ev) => { if (ev.perm && ev.perm.uid === q.uid) g.token('Eldrazi Scion'); } });
  card('Skullclamp', '1', 'A', { colors: [], threat: 6, role: 'draw', val: 6, buff: (g, q, p) => (q.equip === p.uid ? [1, -1] : [0, 0]),
    dies: (g, q, ev) => { if (ev.equipped && ev.equipped.includes('Skullclamp') && q.name === 'Skullclamp') g.draw(2); } });
  card('Liliana, Dreadhorde General', '4BB', 'P', { loyalty: 6, threat: 8, role: 'draw', val: 7, key: true,
    dies: (g, q, ev) => { if (ev.mine) g.draw(1); } });
  card('Gix, Yawgmoth Praetor', '1BBB', 'C', { pt: [3, 3], sub: ['Human', 'Cleric'], threat: 6, role: 'draw', val: 5,
    on_combat_damage: (g) => { if (g.life > 10) { g.loseLife(1); g.draw(1); } } });
  card('Black Market Connections', '2B', 'E', { threat: 4, role: 'draw', val: 5 });
  card('Phyrexian Arena', '1BB', 'E', { threat: 4, role: 'draw', val: 5, on_upkeep: (g) => { g.draw(1); g.loseLife(1); } });
  card("Liliana's Standard Bearer", '2B', 'C', { pt: [3, 1], kw: ['flash'], sub: ['Human', 'Knight'], threat: 2, role: 'draw', val: 2,
    etb: (g) => g.draw(g.died_mine_turn) });
  card('Deathgreeter', 'B', 'C', { pt: [1, 1], sub: ['Human', 'Shaman'], threat: 2, role: 'payoff', val: 2,
    dies: (g, q, ev) => { if (!ev.perm || ev.perm.uid !== q.uid) g.gain(1); } });
  card('Crypt Ghast', '3B', 'C', { pt: [2, 2], sub: ['Spirit'], threat: 5, role: 'ramp', val: 4,
    on_cast: (g) => { if (g.my_active && g.pool.includes('B') && g.pool.length > 2) { removeOne(g.pool, 'B'); g.gain(g.drainEach(1, 'Crypt Ghast (extort)')); } } });
  card('Kalitas, Traitor of Ghet', '2BB', 'C', { pt: [3, 4], kw: ['lifelink'], sub: ['Vampire', 'Warrior'], threat: 6, role: 'engine', val: 5 });
  card('Nest of Scarabs', '2B', 'E', { threat: 5, role: 'engine', val: 4, on_counters: (g, q, n) => g.token('Insect Token', n) });
  card('Insect Token', '0', 'C', { pt: [1, 1], sub: ['Insect'], colors: B, role: 'token', val: 0.15 });
  card('Blight Mound', '2B', 'C', { pt: [2, 1], sub: ['Pest'], threat: 3, role: 'fodder', val: 3,
    dies: (g, q, ev) => { if (ev.mine && !ev.token) g.token('Pest Token'); } });
  card('Pest Token', '0', 'C', { pt: [1, 1], sub: ['Pest'], colors: ['B', 'G'], role: 'token', val: 0.15,
    dies: (g, q, ev) => { if (ev.perm && ev.perm.uid === q.uid) g.gain(1); } });
  card('Chittering Witch', '3B', 'C', { pt: [2, 2], sub: ['Human', 'Warlock'], threat: 2, role: 'fodder', val: 2.5,
    etb: (g) => g.token('Rat Token', g.living().length) });
  card('Rat Token', '0', 'C', { pt: [1, 1], sub: ['Rat'], colors: B, role: 'token', val: 0.2 });
  card('Ophiomancer', '2B', 'C', { pt: [2, 2], sub: ['Human', 'Shaman'], threat: 3, role: 'fodder', val: 3,
    on_any_upkeep: (g) => { if (!g.has('Snake Token')) g.token('Snake Token'); } });
  card('Snake Token', '0', 'C', { pt: [1, 1], kw: ['deathtouch'], sub: ['Snake'], colors: B, role: 'token', val: 0.25 });
  card('Bitterblossom', '1B', 'E', { threat: 4, role: 'fodder', val: 4, on_upkeep: (g) => { g.loseLife(1); g.token('Faerie Token'); } });
  card('Faerie Token', '0', 'C', { pt: [1, 1], kw: ['flying'], sub: ['Faerie', 'Rogue'], colors: B, role: 'token', val: 0.3 });
  card('Shapeshifter Token', '0', 'C', { pt: [3, 2], sub: ['Shapeshifter', 'Vampire', 'Zombie', 'Human', 'Rat'], colors: [], role: 'token', val: 0.6 });
  card('Butcher Ghoul', '1B', 'C', { pt: [1, 1], kw: ['undying'], sub: ['Zombie'], threat: 2, role: 'fodder', val: 2 });
  card('Evernight Shade', '3B', 'C', { pt: [1, 1], kw: ['undying'], sub: ['Shade'], threat: 2, role: 'fodder', val: 2 });
  card("Geralf's Messenger", 'BBB', 'C', { pt: [3, 2], kw: ['undying', 'etb_tapped'], sub: ['Zombie'], threat: 4, role: 'fodder', val: 3,
    etb: (g, p) => { const L = g.living(); if (L.length) g.drain(L.reduce((a, b) => (g.opps[b].life < g.opps[a].life ? b : a)), 2, p.name); } });
  card('Nether Traitor', 'BB', 'C', { pt: [1, 1], kw: ['haste', 'shadow'], sub: ['Spirit'], threat: 2, role: 'fodder', val: 1.5,
    gy_creature_to_gy: (g, name, perm) => { if (perm.name === name || !g.gy.includes(name)) return;
      if (g.pool.includes('B') && (g.my_active || g.pool.length >= 1)) { removeOne(g.pool, 'B'); g.fromGy(name); } } });
  card('Bloodghast', 'BB', 'C', { pt: [2, 1], kw: ['cant_block'], sub: ['Vampire', 'Spirit'], threat: 2, role: 'fodder', val: 1.5,
    gy_landfall: (g, name) => { if (g.gy.includes(name)) g.fromGy(name); } });
  card('Reassembling Skeleton', '1B', 'C', { pt: [1, 1], sub: ['Skeleton', 'Warrior'], threat: 1, role: 'fodder', val: 1.2 });
  card('Phyrexian Reclamation', 'B', 'E', { threat: 3, role: 'recursion', val: 3 });

  function bestOpp(g, filt) {
    const cs = g.oppCreatures().filter(([, c]) => !filt || filt(c));
    if (!cs.length) return null;
    const v = ([, c]) => g.opower(c) + 2 * c.fly + g.otough(c) * 0.3;
    return cs.reduce((a, b) => (v(b) > v(a) ? b : a));
  }
  const destroyBest = (g, filt) => { const t = bestOpp(g, filt); if (t) { g.oppKill(t[0], [t[1]]); return true; } return false; };
  card('Ravenous Chupacabra', '2BB', 'C', { pt: [2, 2], sub: ['Horror'], threat: 2, role: 'removal', val: 2, etb: (g) => destroyBest(g) });
  card('Shriekmaw', '4B', 'C', { pt: [3, 2], kw: ['fear'], sub: ['Elemental'], threat: 2, role: 'removal', val: 2,
    etb: (g, p) => { destroyBest(g, (c) => (c.p + c.t) % 5 !== 0); if (g.flags.evoke) { delete g.flags.evoke; g.sac(p); } } });
  card('Maha, Its Feathers Night', '3BB', 'C', { pt: [6, 5], kw: ['flying', 'trample'], sub: ['Elemental', 'Bird'], threat: 7, role: 'payoff', val: 6,
    etb: (g) => { g.flags.maha = true; }, dies: (g, q, ev) => { if (ev.perm && ev.perm.uid === q.uid) { g.flags.maha = false; g.sba(); } } });
  card('Dauthi Voidwalker', 'BB', 'C', { pt: [3, 2], kw: ['shadow'], sub: ['Dauthi', 'Minion'], threat: 4, role: 'beater', val: 3 });
  const destroySpell = (life) => (g) => { const t = bestOpp(g); if (t) { if (life) g.loseLife(life); g.oppKill(t[0], [t[1]]); } };
  card('Infernal Grasp', '1B', 'I', { role: 'removal', val: 2, spell: destroySpell(2) });
  card('Bitter Triumph', 'B', 'I', { role: 'removal', val: 2, spell: destroySpell(3) });
  card('Feed the Swarm', '1B', 'S', { role: 'removal', val: 2, spell: destroySpell(3) });
  card('Deadly Rollick', '3B', 'I', { role: 'removal', val: 2, spell: (g) => { const t = bestOpp(g); if (t) removeOne(g.opps[t[0]].cr, t[1]); } });
  card('Tragic Slip', 'B', 'I', { role: 'removal', val: 1.5,
    spell: (g) => { const t = bestOpp(g); if (t) { const n = g.died_mine_turn ? 13 : 1; t[1].tt -= n; t[1].tp -= n; g.sba(); } } });
  card('Damnation', '2BB', 'S', { role: 'wipe', val: 2, spell: (g) => g.wipeAll() });
  card('Toxic Deluge', '2B', 'S', { role: 'wipe', val: 2,
    spell: (g, o) => { const x = o.life || 0; g.loseLife(x); for (const q of g.creatures()) { q.tp -= x; q.tt -= x; } for (const [, c] of g.oppCreatures()) { c.tp -= x; c.tt -= x; } g.sba(); } });
  card("Night's Whisper", '1B', 'S', { role: 'draw', val: 2, spell: (g) => { g.draw(2); g.loseLife(2); } });
  card('Village Rites', 'B', 'I', { role: 'draw', val: 2, spell: (g, o) => { const p = g.perms.find((q) => q.uid === o.sac); if (p) { g.sac(p); g.draw(2); } } });
  card('Undying Evil', 'B', 'I', { role: 'protect', val: 2, spell: (g, o) => { const p = g.perms.find((q) => q.uid === o.target); if (p && !p.tkw.includes('undying')) p.tkw.push('undying'); } });
  function bestGyCreature(g, maxMv = 99) {
    const cs = [...new Set(g.gy)].sort().filter((c) => isCre(c) && CARDS[c].mv <= maxMv && c !== PIT);
    if (!cs.length) return null;
    const v = (c) => CARDS[c].val + (CARDS[c].etb ? 1.5 : 0);
    return cs.reduce((a, b) => (v(b) > v(a) ? b : a));
  }
  const reanimate = (g) => { const b = bestGyCreature(g); if (b) g.fromGy(b); };
  card('Animate Dead', '1B', 'S', { role: 'recursion', val: 3, spell: reanimate });
  card('Necromancy', '2B', 'S', { role: 'recursion', val: 3, spell: reanimate });
  const AG = "Agadeem's Awakening // Agadeem, the Undercrypt";
  card(AG, 'XBBB', 'S', { role: 'recursion', val: 3,
    spell: (g, o) => { const x = o.x || 0, taken = new Set();
      const cs = [...new Set(g.gy)].filter((c) => isCre(c) && CARDS[c].mv <= x && c !== PIT).sort((a, b) => CARDS[b].val - CARDS[a].val || (a < b ? -1 : 1));
      for (const c of cs) if (!taken.has(CARDS[c].mv)) { taken.add(CARDS[c].mv); g.fromGy(c); } } });
  card('Dark Ritual', 'B', 'I', { role: 'ritual', val: 1 });
  card('Sol Ring', '1', 'A', { colors: [], threat: 2, role: 'rock', val: 3, mana: 'CC' });
  card('Arcane Signet', '2', 'A', { colors: [], threat: 1, role: 'rock', val: 2, mana: 'B' });
  card('Fellwar Stone', '2', 'A', { colors: [], threat: 1, role: 'rock', val: 2, mana: 'B' });
  card('Mind Stone', '2', 'A', { colors: [], threat: 1, role: 'rock', val: 2, mana: 'C' });
  card('Charcoal Diamond', '2', 'A', { kw: ['etb_tapped'], colors: [], threat: 1, role: 'rock', val: 2, mana: 'B' });
  card('Jet Medallion', '2', 'A', { colors: [], threat: 1, role: 'rock', val: 2, reduce: (g, q, d) => (d.colors.has('B') && d.g > 0 ? 1 : 0) });
  card('Lightning Greaves', '2', 'A', { colors: [], threat: 1, role: 'equip', val: 2 });

  // candidates bought 28 Nov (see experiments/yawgmoth/swaps.py)
  const nonHumanOther = (g, q, p) => p.uid !== q.uid && CARDS[p.name].types.has('C') && !g.isType(p, 'Human');
  card(MIK, '3BB', 'C', { pt: [5, 5], sub: ['Zombie', 'Cleric'], threat: 8, role: 'engine', val: 6, key: true,
    buff: (g, q, p) => (nonHumanOther(g, q, p) ? [1, 1] : [0, 0]), grant: (g, q, p) => (nonHumanOther(g, q, p) ? ['undying'] : []) });
  card('Endrek Sahr, Master Breeder', '4B', 'C', { pt: [2, 2], sub: ['Human', 'Wizard'], threat: 5, role: 'fodder', val: 3,
    on_cast: (g, q, name) => { const d = CARDS[name]; if (d && d.types.has('C') && g.perms.includes(q)) {
      g.token('Thrull Token', d.mv); if (g.mine('Thrull Token').length >= 7 && g.perms.includes(q)) { g.sac(q); g.L('Endrek Sahr was sacrificed (seven Thrulls).'); } } } });
  card('Thrull Token', '0', 'C', { pt: [1, 1], sub: ['Thrull'], colors: B, role: 'token', val: 0.15 });
  card('Jadar, Ghoulcaller of Nephalia', '1B', 'C', { pt: [1, 1], sub: ['Human', 'Wizard'], threat: 3, role: 'fodder', val: 3,
    on_my_end: (g) => { if (!g.has('Decayed Zombie Token')) g.token('Decayed Zombie Token'); } });
  card('Decayed Zombie Token', '0', 'C', { pt: [2, 2], kw: ['cant_block', 'decayed'], sub: ['Zombie'], colors: B, role: 'token', val: 0.15 });
  card('Myr Moonvessel', '1', 'AC', { pt: [1, 1], sub: ['Myr'], colors: [], threat: 1, role: 'fodder', val: 1.5,
    dies: (g, q, ev) => { if (ev.perm && ev.perm.uid === q.uid) g.pool.push('C'); } });
  card('Sightless Ghoul', '3B', 'C', { pt: [2, 2], kw: ['undying', 'cant_block'], sub: ['Zombie', 'Soldier'], threat: 2, role: 'fodder', val: 2 });
  card(PIT, 'BB', 'C', { pt: [4, 3], kw: ['undying'], sub: ['Demon'], threat: 3, role: 'beater', val: 2.5,
    etb: (g, p) => { if (!g.flags.from_gy || !g.living().length) return;
      if (g.plan.pit_response && g.plan.pit_response(g, p)) return;   // sacrificed in response to the trigger
      const i = g.living().reduce((a, b) => { const ka = [g.opps[a].cr.length, -g.opps[a].life], kb = [g.opps[b].cr.length, -g.opps[b].life]; return kb[0] < ka[0] || (kb[0] === ka[0] && kb[1] < ka[1]) ? b : a; });
      const c = newOC(g.power(p), g.tough(p), {}); c.id = ++g.ocid; c.sick = false; g.leave(p); g.opps[i].cr.push(c);
      g.L(`Treacherous Pit-Dweller went to opponent ${i + 1}.`); } });
  card('Diabolic Tutor', '2BB', 'S', { role: 'tutor', val: 4,
    spell: (g, o) => { const pick = o.pick || (g.plan.tutor_pick ? g.plan.tutor_pick(g) : null);
      if (pick && g.lib.includes(pick)) { removeOne(g.lib, pick); g.hand.push(pick); g.rng.shuffle(g.lib); g.L(`Diabolic Tutor found ${pick}.`); } } });
  land('Swamp', 'B', 'u', true); land('Takenuma, Abandoned Mire', 'B'); land('Castle Locthwain', 'B', 'castle');
  land('Bojuka Bog', 'B', 'tapped'); land('Blast Zone', 'C'); land('War Room', 'C'); land('Cabal Coffers', 'C', 'u', false, { prio: -2 });
  land(AG, 'B', 'mdfc', false, { prio: -3 });
  const REAL = { 'Sol Ring': 1.5939, 'Arcane Signet': 0.4, 'Fellwar Stone': 0.0, 'Dark Ritual': 0.6474, Damnation: 0.6577, 'Toxic Deluge': 0.813,
    'Feed the Swarm': 0.186, 'Infernal Grasp': 0.1981, 'Lightning Greaves': 0.5296 };
  const EST_HIGH = new Set(['Grave Pact', 'Dictate of Erebos', 'Maha, Its Feathers Night']);
  for (const [n, d] of Object.entries(CARDS)) {
    if (d.role === 'token' || n === 'BLANK') continue;
    if (n in REAL) d.salt = REAL[n];
    else if (d.salt === null) d.salt = EST_HIGH.has(n) ? 1.8 : (n === Y ? 1.5 : 0.5);
  }

  // ---------------------------------------------------------------- AI
  const TOKEN_FV = { 'Eldrazi Spawn': 0.1, 'Eldrazi Scion': 0.12, 'Pest Token': 0.12, 'Insect Token': 0.12, 'Rat Token': 0.18,
    'Human Soldier Token': 0.18, 'Snake Token': 0.22, 'Faerie Token': 0.3, 'Zombie Token': 0.35, 'Shapeshifter Token': 0.6,
    'Thrull Token': 0.15, 'Decayed Zombie Token': 0.12 };
  const FV_FIXED = { 'Myr Moonvessel': 0.3 };
  const RECUR_FV = { 'Reassembling Skeleton': 0.3, Bloodghast: 0.35, 'Nether Traitor': 0.25, 'Carrier Thrall': 0.45 };
  const DRAIN_EACH = ['Zulaport Cutthroat', 'Bastion of Remembrance', 'Vindictive Vampire', 'The Meathook Massacre', 'Syr Konrad, the Grim'];
  const DRAIN_ONE = ['Blood Artist', 'Falkenrath Noble'];
  const UNDYING = ['Butcher Ghoul', 'Evernight Shade', "Geralf's Messenger", 'Sightless Ghoul'];
  const minBy = (arr, f) => arr.reduce((a, b) => (f(b) < f(a) ? b : a));
  const maxBy = (arr, f) => arr.reduce((a, b) => (f(b) > f(a) ? b : a));

  function fodderValue(g, p) {
    if (p.name === Y) return 99;
    if (p.token) { let v = TOKEN_FV[p.name] ?? 0.3; if (p.name === 'Snake Token' && g.has('Ophiomancer')) v = 0.1; return v; }
    if (p.name in FV_FIXED) return FV_FIXED[p.name];
    if (p.name === PIT && !outlet(g)) return 2.5;
    if (g.hasUndying(p)) return p.name === "Geralf's Messenger" ? 0.05 : 0.1;
    if (p.name in RECUR_FV) return RECUR_FV[p.name];
    return CARDS[p.name].val;
  }
  const isProtected = (g) => new Set(g.perms.filter((q) => q.name === 'Lightning Greaves' && q.equip).map((q) => q.equip));
  function drainPerDeath(g, p, mine = true) {
    const k = g.living().length; let v = 0;
    for (const q of g.perms) {
      const n = q.name;
      if (mine && DRAIN_EACH.includes(n) && !((n === 'Vindictive Vampire' || n === 'Syr Konrad, the Grim') && p && q.uid === p.uid)) v += k;
      if (DRAIN_ONE.includes(n)) v += 1;
      if (!mine && n === 'Massacre Wurm') v += 2;
      if (!mine && n === 'Syr Konrad, the Grim') v += k;
    }
    if (mine && p) {
      if (p.name === 'Kokusho, the Evening Star') v += 5 * k;
      if (g.hasUndying(p) && !p.token) {
        if (p.name === "Geralf's Messenger") v += 2;
        if (g.has('Ayara, First of Locthwain') && CARDS[p.name].colors.has('B')) v += k;
      }
    }
    return v;
  }
  function lifePerDeath(g, p) {
    const k = g.living().length; let v = 0;
    for (const q of g.perms) {
      const n = q.name;
      if (n === 'Zulaport Cutthroat' || n === 'Bastion of Remembrance') v += k;
      else if (['Blood Artist', 'Falkenrath Noble', 'Vindictive Vampire', 'Deathgreeter'].includes(n)) v += 1;
      else if (n === 'Midnight Reaper' && p && !p.token) v -= 1;
    }
    if (p && p.name === 'Pest Token') v += 1;
    return v;
  }
  const totalOppLife = (g) => g.living().reduce((s, i) => s + Math.max(0, g.opps[i].life), 0);
  const outlet = (g) => (g.has(Y) ? 'yawg' : (g.has('Viscera Seer') ? 'seer' : null));
  function chooseFodder(g) {
    const cands = g.creatures().filter((p) => p.name !== Y);
    if (!cands.length) return null;
    return cands.reduce((a, b) => { const fa = fodderValue(g, a), fb = fodderValue(g, b); return fb < fa || (fb === fa && b.uid < a.uid) ? b : a; });
  }
  function chooseTarget(g, fod) {
    const mine = g.creatures().filter((p) => p !== fod && p.name !== Y);
    for (const p of mine) if (p.plus > 0 && g.kws(p).has('undying') && !p.token) return ['me', p];
    const killable = g.oppCreatures().filter(([, c]) => g.otough(c) - c.dmg <= 1);
    const ov = ([, c]) => g.opower(c) + 2 * c.fly;
    if (killable.length) return ['opp', maxBy(killable, ov)];
    if (drainPerDeath(g, null) > 0) for (const p of mine) if (p.plus === 0 && g.kws(p).has('undying') && g.tough(p) === 1 && !p.token) return ['me', p];
    const opp = g.oppCreatures();
    if (opp.length) return ['opp', maxBy(opp, ov)];
    if (g.has('Nest of Scarabs')) {
      const sturdy = mine.filter((p) => g.tough(p) >= 3 && !DRAIN_EACH.includes(p.name) && !DRAIN_ONE.includes(p.name));
      if (sturdy.length) return ['me', maxBy(sturdy, (p) => g.tough(p))];
    }
    return null;
  }
  function isFree(g, fod, tgt) {
    if (fod.token && g.has('Nest of Scarabs') && tgt) return true;
    const und = g.hasUndying(fod) && !fod.token;
    return !!(und && tgt && tgt[0] === 'me' && tgt[1].plus > 0);
  }
  function lethalAvailable(g) {
    if (!outlet(g)) return false;
    const fods = g.creatures().filter((p) => p.name !== Y);
    if (!fods.length) return false;
    const per = fods.map((p) => drainPerDeath(g, p));
    const fod = chooseFodder(g), tgt = chooseTarget(g, fod);
    if (outlet(g) === 'yawg' && isFree(g, fod, tgt) && drainPerDeath(g, fod) > 0) {
      const net = -1 + lifePerDeath(g, fod);
      const iters = Math.min(g.lib.length - 5, net < 0 ? Math.floor((g.life - 2) / Math.max(1, -net)) : 999);
      if (iters * drainPerDeath(g, fod) >= totalOppLife(g)) return true;
    }
    return per.reduce((a, b) => a + b, 0) >= totalOppLife(g) + 3;
  }
  function pitResponse(g, p) {
    const how = outlet(g);
    if (!how || g.life <= 1) return false;
    const depth = g.flags.pit_depth || 0; g.flags.pit_depth = depth + 1;
    try {
      if (how === 'yawg' && g.life > 3 && depth < 30 && g.lib.length > 6) {
        const others = g.creatures().filter((q) => q.uid !== p.uid && q.name !== Y);
        if (others.length) { const f = others.reduce((a, b) => { const fa = fodderValue(g, a), fb = fodderValue(g, b); return fb < fa || (fb === fa && b.uid < a.uid) ? b : a; });
          if (fodderValue(g, f) <= 0.6) sacOnce(g, f, ['me', p], 'yawg'); }
      }
      if (g.perms.includes(p)) { if (how === 'yawg' && g.lib.length > 2) sacOnce(g, p, chooseTarget(g, p), 'yawg'); else g.sac(p); }
      g.L('You sacrificed Treacherous Pit-Dweller in response to its trigger.');
    } finally { g.flags.pit_depth = depth; }
    return true;
  }
  function sacOnce(g, fod, tgt, how) {
    if (how === 'yawg') g.loseLife(1);
    g.sac(fod);
    if (how === 'yawg') {
      if (tgt) {
        if (tgt[0] === 'me') { if (g.perms.includes(tgt[1])) g.addMinus(tgt[1], 1); }
        else { const [i, c] = tgt[1]; if (g.opps[i].cr.includes(c)) g.addMinusOpp(i, c, 1); }
      }
      g.draw(1);
    }
  }
  function yawgLoop(g, mode = 'main', cap = 400) {
    let did = false;
    const lethal = mode === 'lethal' || lethalAvailable(g);
    for (let k = 0; k < cap; k++) {
      let how = outlet(g);
      if (!how || !g.living().length) break;
      const fod = chooseFodder(g);
      if (!fod) break;
      let tgt = how === 'yawg' ? chooseTarget(g, fod) : null;
      if (how === 'yawg') {
        const floor = lethal ? 2 : 8;
        if (g.life - 1 + lifePerDeath(g, fod) < floor || g.life <= floor) {
          if (g.has('Viscera Seer') && (lethal || mode === 'respond')) { how = 'seer'; tgt = null; } else break;
        }
        const perIter = 1 + g.mine('Liliana, Dreadhorde General').length + (g.has('Midnight Reaper') && !fod.token ? 1 : 0);
        if (g.lib.length <= 3 + perIter + (lethal ? 0 : 9)) {
          if (g.has('Viscera Seer') && lethal) { how = 'seer'; tgt = null; } else break;
        }
      }
      const free = how === 'yawg' && isFree(g, fod, tgt);
      let drain = drainPerDeath(g, fod);
      const fv = fodderValue(g, fod);
      let gain, cost;
      if (how === 'yawg') {
        const cardV = g.lib.length < 12 ? 0 : (g.hand.length <= 5 ? 1.0 : 0.35);
        let killV = 0;
        if (tgt && tgt[0] === 'opp') { const c = tgt[1][1]; if (g.otough(c) - c.dmg <= 1) { killV = 0.6 + 0.3 * g.opower(c) + (c.fly ? 0.5 : 0); drain += drainPerDeath(g, null, false); } }
        gain = 0.3 * drain + cardV + killV; cost = (free ? 0.05 : fv) + 0.12;
      } else { gain = 0.3 * drain; cost = fv + 0.05; }
      if (g.has('Grave Pact') || g.has('Dictate of Erebos')) gain += 0.4 * g.living().filter((i) => g.opps[i].cr.length).length;
      if (lethal) gain += 10 * drain;
      if (mode === 'respond') gain += 5;
      if (mode === 'eot') cost += 0.2;
      if (gain <= cost) break;
      sacOnce(g, fod, tgt, how); did = true;
    }
    return did;
  }
  const oppThreatTarget = (g) => { const t = bestOpp(g); return t ? g.opower(t[1]) + (t[1].fly ? 2 : 0) : 0; };
  const myBoardValue = (g) => g.creatures().filter((p) => !p.token && fodderValue(g, p) > 0.5).reduce((s, p) => s + CARDS[p.name].val, 0);
  const oppPower = (g) => g.oppCreatures().reduce((s, [, c]) => s + Math.max(0, g.opower(c)), 0);
  const hasFodder = (g) => g.creatures().some((p) => p.name !== Y);
  const loops = (g, n, mik) => { const d = CARDS[n]; if ([Y, MIK].includes(n) || !d.types.has('C')) return false;
    return d.kw.has('undying') || (mik && !d.sub.has('Human') && !d.kw.has('changeling')); };
  function comboBonus(g, n) {
    const mik = g.has(MIK) || n === MIK;
    const relevant = [...UNDYING, 'Pawn of Ulamog', MIK, ...DRAIN_EACH, ...DRAIN_ONE].includes(n) || (mik && loops(g, n, true));
    if (!relevant || !(g.has(Y) || g.cmd_zone)) return 0;
    let und = g.creatures().filter((p) => !p.token && loops(g, p.name, mik)).length;
    let pawn = g.has('Pawn of Ulamog');
    let drain = [...DRAIN_EACH, ...DRAIN_ONE].some((d) => g.has(d));
    if (n === 'Pawn of Ulamog') pawn = true; else if ([...DRAIN_EACH, ...DRAIN_ONE].includes(n)) drain = true;
    if (n !== MIK && loops(g, n, mik)) und++;
    const loop = und >= 2 || (pawn && und >= 1);
    if (loop && drain) return g.has(Y) ? 6 : 3;
    if (n === MIK) return g.has(Y) ? 2.5 : 1.2;
    if (UNDYING.includes(n) || n === 'Pawn of Ulamog') return g.has(Y) ? 1.5 : 0.8;
    return 0;
  }
  function tutorScores(g) {
    const out = [];
    for (const n of [...new Set(g.lib)].sort()) {
      if (!CARDS[n] || n === 'BLANK' || g.isLand(n)) continue;
      const d = CARDS[n];
      if (['removal', 'wipe'].includes(d.role) || ['Diabolic Tutor', 'Dark Ritual', 'Undying Evil'].includes(n)) continue;
      out.push([score(g, n) + comboBonus(g, n) * 0.5 - 0.2 * Math.max(0, d.mv - 4), n]);
    }
    return out.sort((a, b) => b[0] - a[0] || (a[1] < b[1] ? -1 : 1));
  }
  const tutorPick = (g) => { const t = tutorScores(g); return t.length ? t[0][1] : null; };
  function score(g, n) {
    const d = CARDS[n], r = d.role;
    let base = d.val - 0.15 * d.mv;
    if (r === 'rock') return 10 - d.mv;
    if (r === 'removal' && !d.types.has('C')) return oppThreatTarget(g) >= 4 ? 5.5 : -1;
    if (r === 'removal') { const thr = oppThreatTarget(g); if (n === 'Shriekmaw') return thr >= 3 ? 5 : -1; return base + (thr >= 3 ? 2.5 : 0); }
    if (r === 'wipe') { if (oppPower(g) >= 14 && myBoardValue(g) <= 8) return 6; if (g.life <= 15 && oppPower(g) >= 8) return 6; return -1; }
    if (n === 'Diabolic Tutor') return g.lib.length > 15 ? 4.5 : -1;
    if (n === "Night's Whisper") return g.hand.length <= 5 && g.life > 10 ? 4 : -1;
    if (n === 'Village Rites') { const f = chooseFodder(g); return f && fodderValue(g, f) <= 0.5 && g.hand.length <= 5 ? 4 : -1; }
    if (n === 'Animate Dead' || n === 'Necromancy') { const b = bestGyCreature(g); return b && CARDS[b].val >= 3 ? 5.5 : -1; }
    if (['Undying Evil', 'Tragic Slip', 'Dark Ritual'].includes(n)) return -1;
    if (n === "Liliana's Standard Bearer") return g.died_mine_turn >= 2 ? 4 : (g.hand.length <= 1 ? 0.5 : -1);
    if (r === 'payoff') base += hasFodder(g) || g.has(Y) ? 1 : 0;
    base += comboBonus(g, n);
    if (n === 'Skullclamp') base += 1.5;
    if (n === 'Grave Pact' || n === 'Dictate of Erebos') {
      const fod = g.creatures().filter((p) => p.name !== Y && fodderValue(g, p) <= 1.5).length;
      if (!(outlet(g) && fod >= 2)) return 1.5;
    }
    if (n === 'Gray Merchant of Asphodel') base += 0.25 * devotion(g);
    if (n === 'Massacre Wurm') base += 0.5 * g.oppCreatures().filter(([, c]) => g.otough(c) <= 2).length;
    if (r === 'equip') return g.has(Y) ? 3 : 0.5;
    return base;
  }
  const castable = (g, n, x = 0, alt) => { const [gc, pips] = g.cost(n, alt); return g.canPay(gc + x, pips); };
  function tryRitual(g, n) {
    if (!g.hand.includes('Dark Ritual') || !g.pool.includes('B')) return false;
    const [gc, pips] = g.cost(n);
    if (g.canPay(gc, pips)) return false;
    const keep = g.pool; const trial = keep.slice(); removeOne(trial, 'B'); trial.push('B', 'B', 'B');
    g.pool = trial; const ok = g.canPay(gc, pips); g.pool = keep;
    if (ok) { g.cast('Dark Ritual'); g.pool.push('B', 'B', 'B'); return true; }
    return false;
  }
  function meathookX(g) {
    const avail = g.manaSources() - 2; let best = 0, bv = 0;
    for (let x = 0; x <= Math.max(0, avail); x++) {
      const kill = g.oppCreatures().filter(([, c]) => g.otough(c) <= x).reduce((s, [, c]) => s + 1 + 0.3 * g.opower(c), 0);
      const lose = g.creatures().filter((p) => g.tough(p) <= x).reduce((s, p) => s + fodderValue(g, p), 0);
      const v = kill - lose - 0.05 * x;
      if (v > bv) { best = x; bv = v; }
    }
    return best;
  }
  function castBest(g) {
    const cands = [];
    for (const n of [...new Set(g.hand)].sort()) {
      if (!CARDS[n] || n === 'BLANK') continue;
      if (g.isLand(n) && n !== AG) continue;
      const d = CARDS[n];
      if (['C', 'A', 'E', 'P'].some((t) => d.types.has(t)) && d.legendary && g.has(n)) continue;
      if (d.types.has('P') && g.has(n)) continue;
      cands.push([score(g, n), n]);
    }
    if (g.cmd_zone) cands.push([9.5, g.cmd]);
    cands.sort((a, b) => b[0] - a[0] || (a[1] < b[1] ? 1 : -1));
    for (const [s, n] of cands) {
      if (s <= 0) break;
      if (n === g.cmd) { if (castable(g, n) && g.cast(n, { zone: 'cmd' })) return true; continue; }
      if (n === AG) continue;
      if (n === 'The Meathook Massacre') { const x = meathookX(g); if (castable(g, n, x)) { g.flags.x_meathook = x; return g.cast(n, { x }); } continue; }
      if (n === 'Toxic Deluge') {
        const ts = g.oppCreatures().map(([, c]) => g.otough(c)).sort((a, b) => a - b);
        const x = Math.min(ts.length ? ts[ts.length - 1] : 0, Math.max(0, g.life - 15));
        if (x > 0 && castable(g, n)) return g.cast(n, { life: x });
        continue;
      }
      if (n === 'Village Rites') { const f = chooseFodder(g); if (castable(g, n)) return g.cast(n, { sac: f ? f.uid : null }); continue; }
      if (n === 'Shriekmaw' && !castable(g, n) && castable(g, n, 0, [1, ['B']])) { g.flags.evoke = true; return g.cast(n, { alt: [1, ['B']] }); }
      if (n === 'Deadly Rollick' && g.has(Y)) return g.cast(n, { alt: [0, []] });
      if (castable(g, n)) return g.cast(n);
      if (tryRitual(g, n)) return true;
    }
    if (g.hand.includes(AG)) {
      const x = g.manaSources() - 3;
      const cs = new Set(g.gy.filter((c) => isCre(c) && CARDS[c].mv <= x).map((c) => CARDS[c].mv));
      if (x >= 2 && cs.size >= 2 && castable(g, AG, x)) return g.cast(AG, { x });
    }
    return false;
  }
  function coffers(g) {
    if (g.flags.coffers === g.round || !g.lands.some((L) => L.n === 'Cabal Coffers')) return false;
    const S = g.lands.filter((L) => LANDS[L.n].swamp).length;
    if (S < 4 || g.pool.length < 3 || !g.pool.includes('C')) return false;
    removeOne(g.pool, 'C');
    for (let k = 0; k < 2; k++) removeOne(g.pool, g.pool.includes('C') ? 'C' : g.pool[0]);
    for (let k = 0; k < S; k++) g.pool.push('B');
    g.flags.coffers = g.round; inc(g.casts, 'Cabal Coffers (activation)');
    return true;
  }
  function blackMarket(g, modes) {
    if (!g.has('Black Market Connections')) return;
    if (!modes) modes = g.life >= 30 ? [1, 2, 3] : g.life >= 20 ? [1, 2] : g.life >= 12 ? [2] : [];
    if (modes.includes(1)) { g.loseLife(1); g.token('Treasure'); }
    if (modes.includes(2)) { g.loseLife(2); g.draw(1); }
    if (modes.includes(3)) { g.loseLife(3); g.token('Shapeshifter Token'); }
  }
  function liliana(g, choice) {
    for (const q of g.mine('Liliana, Dreadhorde General')) {
      if (g.flags.lili === g.round) return;
      g.flags.lili = g.round;
      const minus = choice ? choice === 'minus' : (q.loy >= 5 && oppPower(g) >= 10);
      if (minus && q.loy >= 4) {
        q.loy -= 4;
        const fods = g.creatures().filter((p) => p.name !== Y).sort((a, b) => fodderValue(g, a) - fodderValue(g, b)).slice(0, 2);
        g.kill(fods, 'sac');
        for (const i of g.living()) g.oppSacrifice(i, 2);
      } else { q.loy += 1; g.token('Zombie Token'); }
    }
  }
  function greaves(g) {
    for (const q of g.mine('Lightning Greaves')) {
      const cs = g.creatures();
      if (!cs.length) { q.equip = null; return; }
      q.equip = cs.reduce((a, b) => { const ka = [a.name === Y ? 1 : 0, g.threat(a)], kb = [b.name === Y ? 1 : 0, g.threat(b)]; return kb[0] > ka[0] || (kb[0] === ka[0] && kb[1] > ka[1]) ? b : a; }).uid;
    }
  }
  function clampTargets(g) {
    const clamp = g.mine('Skullclamp')[0]; if (!clamp) return [];
    return g.creatures().filter((p) => g.tough(p) === 1 && p.uid !== clamp.equip);
  }
  function equipClamp(g, p) {
    const clamp = g.mine('Skullclamp')[0];
    if (!clamp || !g.canPay(1, [])) return false;
    g.pay(1, []); clamp.equip = p.uid; inc(g.casts, 'Skullclamp (equip)'); g.sba(); return true;
  }
  function skullclamp(g) {
    if (!g.has('Skullclamp')) return false;
    let did = false;
    for (let k = 0; k < 20; k++) {
      if (!g.canPay(1, [])) break;
      const cs = clampTargets(g).filter((p) => fodderValue(g, p) <= 0.6);
      if (!cs.length || g.lib.length < 15) break;
      equipClamp(g, minBy(cs, (p) => fodderValue(g, p))); did = true;
    }
    return did;
  }
  function witchTargets(g) { return g.oppCreatures().filter(([, c]) => g.otough(c) - c.dmg <= 2 && g.opower(c) >= 2); }
  function witchActivate(g, f, tgt) {
    if (!g.canPay(1, ['B'])) return false;
    g.pay(1, ['B']); g.sac(f); const c = tgt[1]; c.tt -= 2; c.tp -= 2; g.sba(); inc(g.casts, 'Chittering Witch (activation)'); return true;
  }
  function witch(g) {
    if (!g.has('Chittering Witch')) return false;
    const tg = witchTargets(g), f = chooseFodder(g);
    if (tg.length && f && fodderValue(g, f) <= 0.5 && g.canPay(1, ['B'])) return witchActivate(g, f, maxBy(tg, ([, c]) => g.opower(c)));
    return false;
  }
  function skeletonReturn(g) { if (g.gy.includes('Reassembling Skeleton') && g.canPay(1, ['B'])) { g.pay(1, ['B']); g.fromGy('Reassembling Skeleton', true); inc(g.casts, 'Skeleton (return)'); return true; } return false; }
  function reclaim(g, b) {
    if (!b || !g.has('Phyrexian Reclamation') || !g.canPay(1, ['B'])) return false;
    g.pay(1, ['B']); g.loseLife(2); removeOne(g.gy, b); g.hand.push(b); g.emit('left_gy', b); inc(g.casts, 'Reclamation (return)'); return true;
  }
  function castleDraw(g) { g.flags.castle = g.round; g.pay(3, ['B']); g.draw(1); g.loseLife(g.hand.length); inc(g.casts, 'Castle Locthwain (draw)'); }
  function warRoom(g) { g.flags.war = g.round; g.pay(4, []); g.loseLife(1); g.draw(1); inc(g.casts, 'War Room (draw)'); }
  function spareMana(g) {
    skeletonReturn(g);
    if (g.has('Phyrexian Reclamation') && g.life > 14 && g.hand.length <= 3) { const b = bestGyCreature(g); if (b && CARDS[b].val >= 3) reclaim(g, b); }
    for (const L of g.lands) {
      if (L.n === 'Castle Locthwain' && g.flags.castle !== g.round && g.hand.length <= 1 && g.life > 12 && g.pool.length >= 4) castleDraw(g);
      if (L.n === 'War Room' && g.flags.war !== g.round && g.pool.length >= 4 && g.life > 10) warRoom(g);
    }
  }
  function main(g, phase) {
    if (phase === 1) {
      if (!g.land_played) g.playLand();
      coffers(g);
      if (!g.flags.bmc_done || g.flags.bmc_done !== g.round) blackMarket(g);
      g.flags.bmc_done = g.round;
      liliana(g);
    }
    for (let k = 0; k < 40; k++) {
      greaves(g);
      if (lethalAvailable(g)) yawgLoop(g, 'lethal');
      if (castBest(g)) continue;
      if (skullclamp(g)) continue;
      if (witch(g)) continue;
      if (yawgLoop(g, 'main')) continue;
      break;
    }
    if (phase === 2) { spareMana(g); greaves(g); }
  }
  function canAttack(g, p) {
    const L = g.living();
    const haste = g.kws(p).has('haste') || isProtected(g).has(p.uid) || (p.name === 'Bloodghast' && L.some((j) => g.opps[j].life <= 10));
    return !p.tapped && !(p.sick && !haste) && g.power(p) > 0;
  }
  function aiAttackers(g) {
    const L = g.living(); if (!L.length) return [null, []];
    const i = L.reduce((a, b) => (g.opps[b].life < g.opps[a].life ? b : a));
    const blockers = g.opps[i].cr.filter((c) => !c.tapped);
    const att = [];
    for (const p of g.creatures()) {
      if (p.name === Y || !canAttack(g, p)) continue;
      let elig = blockers.filter((c) => g.evasiveVs(p, c));
      if (g.kws(p).has('menace') && elig.length < 2) elig = [];
      const killers = elig.filter((c) => g.opower(c) >= g.tough(p) || c.dt);
      const fv = fodderValue(g, p);
      if (!elig.length) att.push(p);
      else if (g.life <= 12) continue;
      else if (!killers.length) att.push(p);
      else if (fv <= 0.4) att.push(p);
    }
    return [i, att];
  }
  const decayedSac = (g, att) => { for (const p of att) if (CARDS[p.name].kw.has('decayed') && g.perms.includes(p)) g.sac(p); };
  function combat(g) { const [i, att] = aiAttackers(g); if (i !== null) { g.myAttack(att, i); decayedSac(g, att); } }
  function respondRemoval(g, tgt) {
    if (CARDS[tgt.name].types.has('C') && tgt.name !== Y && outlet(g)) {
      const how = outlet(g);
      if (how === 'yawg' && g.life > 3) sacOnce(g, tgt, chooseTarget(g, tgt), 'yawg'); else g.sac(tgt);
      inc(g.saves, 'sacrificed in response'); g.L(`You sacrificed ${tgt.name} in response.`);
      return true;
    }
    if (tgt.plus === 0 && g.hand.includes('Undying Evil') && g.pool.includes('B') && CARDS[tgt.name].types.has('C') && CARDS[tgt.name].val >= 4) {
      removeOne(g.pool, 'B'); removeOne(g.hand, 'Undying Evil'); g.gy.push('Undying Evil'); inc(g.casts, 'Undying Evil');
      tgt.tkw.push('undying'); inc(g.saves, 'Undying Evil'); g.L(`You cast Undying Evil on ${tgt.name}.`);
    }
    return false;
  }
  function respondWipe(g) {
    if (!outlet(g)) return;
    for (let k = 0; k < 60; k++) {
      const cs = g.creatures().filter((p) => p.name !== Y && !g.kws(p).has('indestructible'));
      if (!cs.length || !outlet(g)) break;
      const p = cs.reduce((a, b) => { const ka = [CARDS[a.name].role === 'payoff' ? 1 : 0, fodderValue(g, a)], kb = [CARDS[b.name].role === 'payoff' ? 1 : 0, fodderValue(g, b)]; return kb[0] < ka[0] || (kb[0] === ka[0] && kb[1] < ka[1]) ? b : a; });
      if (outlet(g) === 'yawg' && g.life > 4) sacOnce(g, p, chooseTarget(g, p), 'yawg'); else g.sac(p);
    }
  }
  function oppEndStep(g, i) {
    if (g.oppSeat(i) !== (g.seat + 3) % 4) {
      if (g.has('Ophiomancer') && g.has('Snake Token') && g.has(Y) && g.hand.length <= 5) yawgLoop(g, 'eot', 1);
      return;
    }
    if (g.hand.includes("Liliana's Standard Bearer") && g.died_mine_turn >= 2 && castable(g, "Liliana's Standard Bearer")) g.cast("Liliana's Standard Bearer");
    skeletonReturn(g);
    if (g.has(Y)) yawgLoop(g, 'eot');
  }

  PLANS.yawgmoth = {
    name: 'yawgmoth', cmd: Y,
    start_main_human: (g) => { if (g.has('Black Market Connections') && g.flags.bmc_done !== g.round) g.flags.bmc_pending = g.round; }, fodder_value: fodderValue, protected: isProtected, main, combat, respond_removal: respondRemoval,
    respond_wipe: respondWipe, opp_end_step: oppEndStep, blocks: (g, atk) => defaultBlocks(g, atk),
    tutor_pick: tutorPick, pit_response: pitResponse,
    attack_options: (g) => g.creatures().some((p) => p.name !== Y && canAttack(g, p)),
    // used by the human controls
    lib: { Y, AG, outlet, chooseFodder, chooseTarget, sacOnce, yawgLoop, fodderValue, castable, meathookX, bestGyCreature, coffers,
      blackMarket, liliana, clampTargets, equipClamp, witchTargets, witchActivate, skeletonReturn, reclaim, castleDraw, warRoom,
      aiAttackers, canAttack, decayedSac, tutorScores, MIK, respondRemoval, respondWipe, oppEndStep, bestOpp, score, devotion },
  };
})();

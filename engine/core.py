"""Commander Lab shared engine.

One rules core for every deck: zones, mana, turns, triggers, counters, tokens,
combat against abstract opponent boards, and the pod/interaction model.

Cards are registered with `card(...)`: data (cost, types, P/T, keywords, salt,
threat) plus optional hook functions. A deck supplies its card definitions and
a plan (the AI). Anything in a decklist with no definition is played as a blank
and listed by `unmodeled()`.

Opponents are abstract players at 40 life: hand size, lands, and a list of
creatures with power, toughness and a few keywords. They do not fight each
other; that is folded into an attrition rate on their creatures.
"""
import random, copy, re
from collections import Counter, defaultdict

# --------------------------------------------------------------------- registry
CARDS = {}
LANDS = {}


def parse_cost(s):
    num = ''.join(ch for ch in s if ch.isdigit())
    pips = [ch for ch in s if ch.isalpha() and ch != 'X']
    return (int(num) if num else 0), pips


def card(name, cost, types, pt=None, kw=(), sub=(), colors=None, salt=None,
         threat=0, role='other', val=1.0, **extra):
    g, pips = parse_cost(cost)
    if colors is None:
        colors = set(p for p in pips if p in 'WUBRG')
    d = dict(name=name, cost=cost, g=g, pips=pips, mv=g + len(pips), types=set(types),
             pt=pt, kw=set(kw), sub=set(sub), colors=set(colors), salt=salt,
             threat=threat, role=role, val=val, X='X' in cost)
    d.update(extra)
    CARDS[name] = d
    return d


def land(name, prod='B', etb='u', swamp=False, **extra):
    LANDS[name] = dict(name=name, prod=prod, etb=etb, swamp=swamp, **extra)


card('BLANK', '0', 'X', role='blank', val=0)


def load_deck(path):
    """Archidekt/Moxfield text export: '1 Name' or '1x Name' or '1 Name (SET) 123'.
    Sections start with '// NAME' or a bare section word."""
    sections = defaultdict(list)
    sec = 'MAINBOARD'
    for line in open(path):
        line = line.strip()
        if not line:
            continue
        if line.startswith('//'):
            sec = line[2:].strip().upper()
            continue
        if line.upper() in ('COMMANDER', 'MAINBOARD', 'MAYBEBOARD', 'SIDEBOARD'):
            sec = line.upper()
            continue
        m = re.match(r'(\d+)x?\s+(.+?)(\s+\(.*)?$', line)
        n, name = int(m.group(1)), m.group(2).strip()
        sections[sec] += [name] * n
    cmd = sections['COMMANDER'][0]
    return cmd, sections['MAINBOARD'], sections


def unmodeled(names):
    return sorted({n for n in names if n not in CARDS and n not in LANDS})


# ------------------------------------------------------------------- params
BASE = dict(
    mode='goldfish', max_rounds=16, cmd_policy='asap',
    p_removal=0.30, p_wipe=0.04, p_counter=0.06, salt_rate=0.65, hazard_start=6,
    # opponent boards
    p_creature=0.5,       # chance each opponent spell is a creature (calibrated: experiments/calibrate_opponents.py)
    attrition=0.08,       # per opponent turn, chance each opponent creature dies elsewhere
    opp_attack=0.75,      # chance an able opponent creature joins an attack on you
    block_skill=1.0,      # 1 = blockers follow the heuristic; 0 = never block
)


class Lose(Exception):
    pass


class Win(Exception):
    pass


# ------------------------------------------------------------------- objects
class Perm:
    __slots__ = ('uid', 'name', 'tapped', 'sick', 'plus', 'minus', 'token', 'dmg',
                 'tp', 'tt', 'tkw', 'equip', 'loy', 'dt_hit', 'entered', 'xsub', 'pkw', 'data')

    def __init__(self, uid, name, token=False):
        self.uid, self.name, self.token = uid, name, token
        self.tapped = False; self.sick = True
        self.plus = 0; self.minus = 0; self.dmg = 0
        self.tp = 0; self.tt = 0; self.tkw = set()
        self.equip = None; self.loy = 0; self.dt_hit = False; self.entered = 0
        self.xsub = set(); self.pkw = set(); self.data = {}

    @property
    def d(self):
        return CARDS[self.name]

    def __repr__(self):
        return f'<{self.name}#{self.uid}>'


class OC:
    """An opponent creature."""
    __slots__ = ('p', 't', 'fly', 'reach', 'dt', 'tok', 'minus', 'dmg', 'tp', 'tt',
                 'sick', 'tapped', 'dt_hit')

    def __init__(self, p, t, fly=False, reach=False, dt=False, tok=False):
        self.p, self.t, self.fly, self.reach, self.dt, self.tok = p, t, fly, reach, dt, tok
        self.minus = 0; self.dmg = 0; self.tp = 0; self.tt = 0
        self.sick = True; self.tapped = False; self.dt_hit = False

    def __repr__(self):
        return f'<OC {self.p}/{self.t}{" fly" if self.fly else ""}>'


class Opp:
    def __init__(self):
        self.life = 40; self.hand = 7; self.lands = 0; self.cr = []
        self.lost_turn = 0; self.alive = True


# ------------------------------------------------------------------- game
class Game:
    def __init__(self, deck, commander, P, seed, plan):
        self.P = P; self.mode = P['mode']; self.plan = plan
        self.rng = random.Random(seed)
        self.eval = False
        self.cmd = commander
        self.lib = list(deck); self.rng.shuffle(self.lib)
        self.hand, self.gy, self.exile = [], [], []
        self.lands = []         # dicts n, tapped
        self.perms = []
        self.uid = 0
        self.life = 40
        self.opps = [Opp() for _ in range(3)]
        self.round = 0; self.seat = self.rng.randrange(4)
        self.my_active = False
        self.pool = []          # mana units: 'B','C' (and other colors) ; persists as open mana
        self.cmd_casts = 0; self.cmd_zone = True
        self.A = 0.0
        self.dmg = defaultdict(float)
        self.seen = {}; self.casts = Counter(); self.removed = Counter(); self.saves = Counter()
        self.cmd_first = None
        self.died_mine_turn = 0
        self.log = None
        self.flags = {}
        self.mulligan()

    # ---------------------------------------------------------- utilities
    def L(self, *a):
        if self.log is not None and not self.eval:
            self.log.append(f'R{self.round} ' + ' '.join(str(x) for x in a))

    def clone(self):
        log, self.log = self.log, None
        g = copy.deepcopy(self, {id(self.plan): self.plan, id(self.P): self.P})
        self.log = log
        g.eval = True
        return g

    def mulligan(self):
        for attempt in range(3):
            self.hand = [self.lib.pop() for _ in range(7)]
            nl = sum(1 for c in self.hand if self.is_land(c))
            if 2 <= nl <= 5 or attempt == 2:
                break
            self.lib += self.hand; self.hand = []
            self.rng.shuffle(self.lib)
        if attempt == 2:
            worst = max(self.hand, key=lambda c: -1 if self.is_land(c) else CARDS.get(c, CARDS['BLANK'])['mv'])
            self.hand.remove(worst); self.lib.insert(0, worst)
        self.opening = list(self.hand)
        for c in self.hand:
            self.seen.setdefault(c, 0)

    def is_land(self, n):
        return n in LANDS

    def living(self):
        return [i for i in range(3) if self.opps[i].life > 0]

    def mine(self, name):
        return [p for p in self.perms if p.name == name]

    def has(self, name):
        return any(p.name == name for p in self.perms)

    def creatures(self):
        return [p for p in self.perms if 'C' in p.d['types'] or p.data.get('creature')]

    def is_creature(self, p):
        return 'C' in p.d['types'] or p.data.get('creature', False)

    def new_uid(self):
        self.uid += 1
        return self.uid

    # ---------------------------------------------------------- P/T
    def kws(self, p):
        k = p.d['kw'] | p.tkw | p.pkw
        for q in self.perms:          # keywords granted by other permanents (Mikaeus: undying)
            h = CARDS[q.name].get('grant')
            if h:
                k = k | h(self, q, p)
        return k

    def has_undying(self, p, kw=None):
        return 'undying' in (kw if kw is not None else self.kws(p)) and p.plus == 0

    def is_type(self, p, t):
        d = p.d
        return t in d['sub'] or t in p.xsub or 'changeling' in d['kw']

    def count_type(self, t):
        return sum(1 for p in self.creatures() if self.is_type(p, t))

    def base_pt(self, p):
        d = p.d
        f = d.get('pt_fn')
        if f:
            return f(self, p)
        return d['pt'] if d['pt'] else (0, 0)

    def power(self, p):
        base = self.base_pt(p)[0]
        v = base + p.plus - p.minus + p.tp
        for q in self.perms:
            h = CARDS[q.name].get('buff')
            if h:
                v += h(self, q, p)[0]
        return v

    def tough(self, p):
        base = self.base_pt(p)[1]
        v = base + p.plus - p.minus + p.tt
        for q in self.perms:
            h = CARDS[q.name].get('buff')
            if h:
                v += h(self, q, p)[1]
        return v

    def opower(self, c):
        return c.p - c.minus + c.tp

    def otough(self, c):
        base = 1 if self.flags.get('maha') else c.t
        return base - c.minus + c.tt

    # ---------------------------------------------------------- life
    def drain(self, i, n, src):
        """Opponent i loses n life (damage or life loss)."""
        o = self.opps[i]
        if n <= 0 or o.life <= 0:
            return
        d = min(n, o.life)
        o.life -= n; o.lost_turn += n
        self.dmg[src] += d
        if o.life <= 0:
            self.opp_dead(i)

    def drain_each(self, n, src):
        tot = 0
        for i in self.living():
            before = self.opps[i].life
            self.drain(i, n, src)
            tot += before - max(0, self.opps[i].life)
        return tot

    def drain_target(self, n, src):
        """'Target player loses n': the living opponent closest to death."""
        L = self.living()
        if L:
            i = min(L, key=lambda j: self.opps[j].life)
            self.drain(i, n, src)

    def opp_dead(self, i):
        o = self.opps[i]
        o.cr = []
        if all(x.life <= 0 for x in self.opps):
            raise Win()

    def gain(self, n):
        self.life += n

    def lose_life(self, n, why='life'):
        if n <= 0:
            return
        self.life -= n
        if self.life <= 0 and not self.eval:
            raise Lose('died')

    # ---------------------------------------------------------- drawing
    def draw(self, n=1):
        for _ in range(n):
            if not self.lib:
                if self.eval:
                    return
                raise Lose('decked')
            c = self.lib.pop()
            self.hand.append(c)
            self.seen.setdefault(c, self.round)
            self.emit('drew')

    # ---------------------------------------------------------- events
    def emit(self, ev, *a):
        for p in list(self.perms):
            if p not in self.perms:
                continue
            h = CARDS[p.name].get('on_' + ev)
            if h:
                h(self, p, *a)

    # ---------------------------------------------------------- zones: mine
    def enter(self, name, token=False, tapped=False, plus=0, minus=0):
        p = Perm(self.new_uid(), name, token)
        p.tapped = tapped or ('etb_tapped' in CARDS[name]['kw'])
        p.plus, p.minus = plus, minus
        p.entered = self.round
        d = CARDS[name]
        if 'C' in d['types']:
            for q in self.perms:
                h = CARDS[q.name].get('enter_plus')
                if h:
                    p.plus += h(self, q, p)
        if 'P' in d['types']:
            p.loy = d.get('loyalty', 3)
        self.perms.append(p)
        self.annihilate(p)
        self.L('enter', name, '(token)' if token else '')
        h = d.get('etb')
        if h:
            h(self, p)
        if p in self.perms:
            self.emit('enter', p)
        self.sba()
        return p

    def token(self, name, n=1, tapped=False):
        out = []
        for _ in range(n):
            out.append(self.enter(name, token=True, tapped=tapped))
        return out

    def annihilate(self, p):
        k = min(p.plus, p.minus)
        p.plus -= k; p.minus -= k

    def add_minus(self, p, n=1, src=None):
        """Put n -1/-1 counters on one of my permanents."""
        p.minus += n
        self.annihilate(p)
        self.emit('counters', n)
        self.sba()

    def add_minus_opp(self, i, c, n=1):
        c.minus += n
        self.emit('counters', n)
        self.sba()

    def leave(self, p):
        if p in self.perms:
            self.perms.remove(p)
        for q in self.perms:
            if q.equip == p.uid:
                q.equip = None

    def kill(self, plist, how='destroy'):
        """Simultaneous death of my permanents (destroy / sacrifice / SBA)."""
        plist = [p for p in plist if p in self.perms]
        if not plist:
            return
        board_before = list(self.perms)
        equipped = {p.uid: [q.name for q in board_before if q.equip == p.uid] for p in plist}
        lki = {p.uid: (self.power(p), self.tough(p)) for p in plist}
        lkw = {p.uid: self.kws(p) for p in plist}     # last-known keywords (granted undying)
        for p in plist:
            self.leave(p)
        returners = []
        for p in plist:
            d = p.d
            isc = 'C' in d['types']
            self.L('dies' if isc else 'gone', p.name, f'({how})')
            if isc:
                self.died_mine_turn += 1
                ev = dict(mine=True, token=p.token, black='B' in d['colors'], name=p.name,
                          perm=p, sub=d['sub'], equipped=equipped[p.uid], lki=lki[p.uid])
                for q in board_before:
                    h = CARDS[q.name].get('dies')
                    if h and (q in self.perms or q in plist):
                        h(self, q, ev)
            if p.token:
                continue
            und_now = self.has_undying(p, lkw[p.uid])
            if p.name == self.cmd and not und_now:
                self.cmd_zone = True
                continue
            # to graveyard
            self.gy.append(p.name)
            if isc:
                self.gy_event('creature_to_gy', p)
                und = self.has_undying(p, lkw[p.uid])
                per = 'persist' in lkw[p.uid] and p.minus == 0
                if und or per:
                    returners.append((p.name, und))
        for p in plist:   # tokens also hit the graveyard briefly (Nether Traitor)
            if p.token and 'C' in p.d['types']:
                self.gy_event('creature_to_gy', p)
        for name, und in returners:
            if name in self.gy:
                self.gy.remove(name)
                self.emit('left_gy', name)
                self.flags['from_gy'] = True
                self.enter(name, plus=1 if und else 0, minus=0 if und else 1)
                self.flags['from_gy'] = False
        self.sba()

    def sac(self, p):
        self.kill([p], 'sac')

    def destroy(self, p):
        if 'indestructible' in self.kws(p):
            return
        self.kill([p], 'destroy')

    def gy_event(self, ev, *a):
        """Triggers of cards in my graveyard (Nether Traitor, Bloodghast)."""
        for name in sorted(set(self.gy)):
            h = CARDS.get(name, {}).get('gy_' + ev)
            if h:
                h(self, name, *a)

    def from_gy(self, name, tapped=False):
        """Return a card from my graveyard to the battlefield."""
        if name not in self.gy:
            return None
        self.gy.remove(name)
        self.emit('left_gy', name)
        self.flags['from_gy'] = True
        try:
            return self.enter(name, tapped=tapped)
        finally:
            self.flags['from_gy'] = False

    # ---------------------------------------------------------- zones: opponents
    def opp_kill(self, i, clist):
        o = self.opps[i]
        clist = [c for c in clist if c in o.cr]
        if not clist:
            return
        for c in clist:
            o.cr.remove(c)
        for c in clist:
            if self.has('Kalitas, Traitor of Ghet') and not c.tok:
                self.token('Zombie Token')
                self.dmg['Kalitas (exiled)'] += 0
                continue
            ev = dict(mine=False, token=c.tok, black=False, name='opp', opp=i, perm=None, sub=set())
            for q in list(self.perms):
                h = CARDS[q.name].get('dies')
                if h:
                    h(self, q, ev)
        self.sba()

    def opp_sacrifice(self, i, n=1):
        o = self.opps[i]
        if not o.cr or o.life <= 0:
            return
        cs = sorted(o.cr, key=lambda c: self.opower(c) + self.otough(c))[:n]
        self.opp_kill(i, cs)

    def opp_creatures(self):
        return [(i, c) for i in self.living() for c in self.opps[i].cr]

    # ---------------------------------------------------------- SBA
    def sba(self):
        for _ in range(50):
            dead = [p for p in self.perms if 'C' in p.d['types'] and
                    (self.tough(p) <= 0 or (p.dmg > 0 and (p.dmg >= self.tough(p) or p.dt_hit)
                     and 'indestructible' not in self.kws(p)))]
            pw = [p for p in self.perms if 'P' in p.d['types'] and p.loy <= 0]
            odead = []
            for i in self.living():
                for c in self.opps[i].cr:
                    if self.otough(c) <= 0 or (c.dmg > 0 and (c.dmg >= self.otough(c) or c.dt_hit)):
                        odead.append((i, c))
            if not dead and not odead and not pw:
                return
            if dead:
                self.kill(dead, 'sba')
            if pw:
                self.kill(pw, 'sba')
            by = defaultdict(list)
            for i, c in odead:
                by[i].append(c)
            for i, cs in by.items():
                self.opp_kill(i, cs)

    # ---------------------------------------------------------- mana
    def land_prod(self, L):
        d = LANDS[L['n']]
        return d['prod']

    def untap_mana(self):
        self.pool = []
        for L in self.lands:
            L['tapped'] = False
            u = self.land_prod(L)
            self.pool.append(u)
            if LANDS[L['n']]['swamp'] and self.has('Crypt Ghast'):
                self.pool.append('B')
        for p in self.perms:
            p.tapped = False
            d = p.d
            if 'C' in d['types'] and p.sick:
                continue
            f = d.get('mana_fn')
            m = f(self, p) if f else d.get('mana')
            if m:
                self.pool += list(m)
                if 'C' in d['types']:
                    p.tapped = True

    def cost(self, name, alt=None):
        d = CARDS[name]
        g, pips = alt if alt else (d['g'], list(d['pips']))
        if name == self.cmd and not alt:
            g += 2 * self.cmd_casts
        for q in self.perms:
            h = CARDS[q.name].get('reduce')
            if h:
                g = max(0, g - h(self, q, d))
        return g, pips

    def mana_sources(self):
        """Units available: pool + sacrificable treasure/spawn."""
        tre = [p for p in self.perms if p.name == 'Treasure']
        spawn = [p for p in self.perms if p.name in ('Eldrazi Spawn', 'Eldrazi Scion')]
        return len(self.pool) + len(tre) + len(spawn)

    def solve(self, g, pips, reserve=0, use_tokens=True):
        """Return (pool units used, treasures, spawns) or None."""
        pool = list(self.pool)
        tre = [p for p in self.perms if p.name == 'Treasure'] if use_tokens else []
        spawn = [p for p in self.perms if p.name in ('Eldrazi Spawn', 'Eldrazi Scion')] if use_tokens else []
        used, ut, us = [], [], []
        for pip in pips:
            if pip in pool:
                pool.remove(pip); used.append(pip)
            elif tre:
                ut.append(tre.pop())
            else:
                return None
        need = g
        pool.sort(key=lambda u: u != 'C')
        while need > 0 and len(pool) > reserve:
            used.append(pool.pop(0)); need -= 1
        while need > 0 and spawn:
            us.append(spawn.pop()); need -= 1
        while need > 0 and tre:
            ut.append(tre.pop()); need -= 1
        if need > 0:
            return None
        return used, ut, us

    def can_pay(self, g, pips, reserve=0):
        return self.solve(g, pips, reserve) is not None

    def pay(self, g, pips, reserve=0):
        r = self.solve(g, pips, reserve)
        if r is None:
            return False
        used, ut, us = r
        for u in used:
            self.pool.remove(u)
        for t in ut:
            self.kill([t], 'sac')
        for s in us:
            self.kill([s], 'sac')
        return True

    # ---------------------------------------------------------- casting
    def key_spell(self, name):
        d = CARDS[name]
        return name == self.cmd or d['threat'] >= 5 or d.get('key')

    def opp_counters(self, name):
        if self.eval or self.mode == 'goldfish' or self.round < 3 or not self.key_spell(name):
            return False
        m = self.aggro_mult()
        for i in self.living():
            if self.rng.random() < self.P['p_counter'] * m:
                if CARDS[name].get('uncounterable'):
                    return False
                if hasattr(self.plan, 'stop_counter') and self.plan.stop_counter(self, name):
                    return False
                self.L('COUNTERED', name)
                return True
        return False

    def cast(self, name, zone='hand', alt=None, reserve=0, x=0, **kw):
        g, pips = self.cost(name, alt)
        g += x
        if not self.pay(g, pips, reserve):
            return False
        if zone == 'hand':
            self.hand.remove(name)
        elif zone == 'cmd':
            self.cmd_zone = False
        elif zone == 'lib':
            self.lib.remove(name)
        elif zone == 'exile':
            self.exile.remove(name)
        self.casts[name] += 1
        d = CARDS[name]
        self.A += d['salt'] if d['salt'] is not None else 0.5
        self.L('cast', name, f'X={x}' if x else '')
        self.emit('cast', name)
        if zone == 'cmd':
            self.cmd_casts += 1
        if self.opp_counters(name):
            if zone == 'cmd':
                self.cmd_zone = True
            else:
                self.gy.append(name)
            return True
        self.resolve(name, x=x, **kw)
        return True

    def resolve(self, name, x=0, **kw):
        d = CARDS[name]
        if name == self.cmd and self.cmd_first is None:
            self.cmd_first = self.round
        if d['types'] & set('CAEP'):
            self.enter(name)
            return
        h = d.get('spell')
        if h:
            h(self, x=x, **kw)
        if name not in self.exile and not d.get('no_gy'):
            self.gy.append(name)

    def play_land(self):
        lands = [c for c in self.hand if self.is_land(c)]
        if not lands:
            return False
        def score(n):
            d = LANDS[n]
            s = 0
            if d['etb'] == 'u':
                s += 3
            if d['prod'] == 'B':
                s += 1
            return s + d.get('prio', 0)
        n = max(lands, key=score)
        self.hand.remove(n)
        d = LANDS[n]
        tapped = d['etb'] == 'tapped'
        if d['etb'] == 'castle':
            tapped = not any(LANDS[x['n']]['swamp'] for x in self.lands)
        if d['etb'] == 'castle_forest':
            tapped = not any(x['n'] == 'Forest' for x in self.lands)
        if d.get('hideaway'):
            k = d['hideaway']
            top = [self.lib.pop() for _ in range(min(k, len(self.lib)))]
            if top:
                best = max(top, key=lambda c: (c in CARDS and not self.is_land(c),
                                               CARDS[c]['val'] if c in CARDS else 0, c))
                top.remove(best)
                self.flags['mosswort'] = best
                for c in top:
                    self.lib.insert(0, c)
        if d['etb'] == 'mdfc':
            if self.life > 15:
                self.lose_life(3)
            else:
                tapped = True
        self.lands.append(dict(n=n, tapped=tapped))
        self.L('land', n, 'tapped' if tapped else '')
        if not tapped:
            self.pool.append(d['prod'])
            if d['swamp'] and self.has('Crypt Ghast'):
                self.pool.append('B')
        self.emit('landfall')
        self.gy_event('landfall')
        return True

    def put_land(self, n, tapped=True):
        """A land enters from an effect (search, return from graveyard)."""
        self.lands.append(dict(n=n, tapped=tapped))
        if not tapped:
            self.pool.append(LANDS[n]['prod'])
        self.emit('landfall')
        self.gy_event('landfall')

    def fetch_basic(self, tapped=True, basic='Forest'):
        if basic in self.lib:
            self.lib.remove(basic)
            self.rng.shuffle(self.lib)
            self.put_land(basic, tapped)
            return True
        return False

    def mill(self, n):
        out = []
        for _ in range(n):
            if self.lib:
                out.append(self.lib.pop())
        self.gy += out
        if out:
            self.emit('discard', out)
        return out

    # ---------------------------------------------------------- archenemy
    def p_me(self):
        k = len(self.living())
        if k == 0:
            return 0
        if self.mode == 'flat':
            return 1.0 / k
        S = self.P['salt_rate'] * self.round + 0.5
        return self.A / (self.A + (k - 1) * S) if self.A > 0 else 0.05

    def aggro_mult(self):
        return self.p_me() * len(self.living())

    # ---------------------------------------------------------- combat
    def evasive_vs(self, p, c):
        """Can opponent creature c block my creature p?"""
        k = self.kws(p)
        if 'shadow' in k or 'unblockable' in k:
            return False
        if 'flying' in k and not (c.fly or c.reach):
            return False
        return True

    def my_attack(self, attackers, i):
        """Resolve an attack by `attackers` (my perms) on opponent i."""
        o = self.opps[i]
        if not attackers or o.life <= 0:
            return
        for p in attackers:
            if 'vigilance' not in self.kws(p):
                p.tapped = True
        self.emit('attack', attackers, i)
        blockers = [c for c in o.cr if not c.tapped]
        att = sorted(attackers, key=lambda p: -self.power(p))
        incoming = sum(max(0, self.power(p)) for p in att)
        blocks = {}
        used = set()
        skill = self.P['block_skill']
        for p in att:
            if self.rng.random() > skill:
                continue
            pw, tg = self.power(p), self.tough(p)
            elig = [c for c in blockers if id(c) not in used and self.evasive_vs(p, c)]
            if 'menace' in self.kws(p) and len(elig) < 2:
                elig = []
            if not elig:
                continue
            kills = [c for c in elig if (self.opower(c) >= tg or c.dt)]
            safe = [c for c in kills if self.otough(c) > pw and not ('deathtouch' in self.kws(p) and pw > 0)]
            choice = None
            if safe:
                choice = min(safe, key=lambda c: self.opower(c) + self.otough(c))
            elif incoming >= o.life or (incoming >= 0.5 * o.life and pw >= 3):
                choice = min(elig, key=lambda c: self.opower(c) + self.otough(c))
            elif kills:
                trade = min(kills, key=lambda c: self.opower(c) + self.otough(c))
                if self.opower(trade) + self.otough(trade) <= pw + tg and self.rng.random() < 0.5:
                    choice = trade
            if choice is not None:
                used.add(id(choice)); blocks[p.uid] = choice
                incoming -= max(0, pw)
        for p in att:
            pw = max(0, self.power(p))
            c = blocks.get(p.uid)
            dt = 'deathtouch' in self.kws(p)
            if c is None:
                self.drain(i, pw, p.name)
                if pw > 0:
                    self.emit('combat_damage', p, i)
                    if 'trash_draw' in p.tkw:
                        self.draw(2)
                continue
            if self.flags.get('ruxa') and 'vanilla' in p.d['kw']:
                self.drain(i, pw, p.name)
                if pw > 0:
                    self.emit('combat_damage', p, i)
                p.dmg += max(0, self.opower(c))
                if c.dt and self.opower(c) > 0:
                    p.dt_hit = True
                continue
            need = 1 if dt else max(0, self.otough(c) - c.dmg)
            c.dmg += min(pw, need) if 'trample' in self.kws(p) else pw
            if dt and pw > 0:
                c.dt_hit = True
            if 'trample' in self.kws(p) and pw > need:
                self.drain(i, pw - need, p.name)
                self.emit('combat_damage', p, i)
            p.dmg += max(0, self.opower(c))
            if c.dt and self.opower(c) > 0:
                p.dt_hit = True
            self.L('blocked', p.name, 'by', c)
        self.sba()

    def opp_attack(self, i):
        """Opponent i attacks you with some of its creatures; you block."""
        o = self.opps[i]
        atk = [c for c in o.cr if not c.sick and self.opower(c) > 0
               and self.rng.random() < self.P['opp_attack']]
        if not atk:
            return
        for c in atk:
            c.tapped = True
        self.emit('opp_combat')
        blocks = self.plan.blocks(self, atk) if hasattr(self.plan, 'blocks') else default_blocks(self, atk)
        dmg = 0
        for c in atk:
            p = blocks.get(id(c))
            cp = max(0, self.opower(c))
            if p is None or p not in self.perms:
                dmg += cp
                continue
            p.dmg += cp
            if c.dt and cp > 0:
                p.dt_hit = True
            mp = max(0, self.power(p))
            c.dmg += mp
            if 'deathtouch' in self.kws(p) and mp > 0:
                c.dt_hit = True
        if dmg:
            red = self.plan.prevent(self, dmg) if hasattr(self.plan, 'prevent') else dmg
            self.L('takes', red, 'combat from opp', i)
            self.lose_life(red)
        self.sba()

    # ---------------------------------------------------------- opponents
    def new_opp_creature(self, i):
        o = self.opps[i]
        r = self.rng
        if r.random() < 0.15:
            for _ in range(2):
                o.cr.append(OC(1, 1, fly=r.random() < 0.3, tok=True))
            return
        top = max(2, min(8, o.lands))
        mv = r.randint(2, top)
        p = max(1, mv + r.choice((-1, 0, 0, 1)))
        t = max(1, mv + r.choice((-1, 0, 0, 1)))
        fly = r.random() < 0.2
        if fly:
            p = max(1, p - 1); t = max(1, t - 1)
        o.cr.append(OC(p, t, fly=fly, reach=r.random() < 0.05, dt=r.random() < 0.05))

    def removal_on_me(self):
        r = self.rng.random()
        kind = 'C' if r < 0.55 else ('AE' if r < 0.70 else 'any')
        prot = self.plan.protected(self) if hasattr(self.plan, 'protected') else set()
        cands = []
        for p in self.perms:
            d = p.d
            if p.uid in prot or p.token or 'L' in d['types'] or self.kws(p) & {'hexproof', 'shroud'}:
                continue
            if kind == 'C' and 'C' not in d['types']:
                continue
            if kind == 'AE' and not (d['types'] & set('AE')):
                continue
            cands.append(p)
        if not cands:
            return
        tgt = max(cands, key=lambda p: self.threat(p))
        if self.threat(tgt) < 2:
            return
        if hasattr(self.plan, 'respond_removal') and self.plan.respond_removal(self, tgt):
            return
        if tgt in self.perms:
            self.removed[tgt.name] += 1
            self.L('REMOVED', tgt.name)
            self.kill([tgt], 'destroy')

    def threat(self, p):
        h = p.d.get('threat_fn')
        return h(self, p) if h else p.d['threat']

    def opp_wipe(self):
        self.L('WIPE')
        if hasattr(self.plan, 'respond_wipe'):
            self.plan.respond_wipe(self)
        for p in self.creatures():
            if not p.token and 'indestructible' not in self.kws(p):
                self.removed[p.name] += 1
        self.wipe_all()

    def wipe_all(self):
        mine = [p for p in self.perms if 'C' in p.d['types'] and 'indestructible' not in self.kws(p)]
        board = {i: list(self.opps[i].cr) for i in self.living()}
        # simultaneous: remove opponent creatures quietly first, then mine with triggers,
        # then opponent deaths with triggers
        for i in board:
            self.opps[i].cr = []
        self.kill(mine, 'destroy')
        for i, cs in board.items():
            self.opps[i].cr = cs
            self.opp_kill(i, cs)

    def opp_turn(self, i):
        o = self.opps[i]
        if o.life <= 0:
            return
        o.lost_turn = 0
        self.died_mine_turn = 0
        for c in o.cr:
            c.sick = False; c.tapped = False
        self.emit('any_upkeep')
        o.lands = min(12, o.lands + (1 if self.rng.random() < 0.85 else 0))
        n = 0 if (self.round == 1 and self.opp_seat(i) == 0) else 1
        o.hand += n
        # land drop: from a full hand usually; from a near-empty one only if the draw was a land
        if o.hand > 0 and self.rng.random() < (0.85 if o.hand >= 4 else 0.4):
            o.hand -= 1
        h = o.hand
        spells = min(h, 1 + (h >= 5) + (h >= 8), max(1, o.lands // 2))
        for _ in range(spells):
            o.hand -= 1
            if self.round >= 2 and self.rng.random() < self.P['p_creature']:
                self.new_opp_creature(i)
        if self.mode != 'goldfish' and self.round >= 2:
            pme = self.p_me()
            if self.rng.random() < self.P['p_removal'] and self.rng.random() < pme:
                self.removal_on_me()
            if self.round >= 4 and self.rng.random() < self.P['p_wipe'] * (0.5 + 0.5 * self.aggro_mult()):
                self.opp_wipe()
            if self.round >= 3 and self.rng.random() < pme:
                self.opp_attack(i)
        # the rest of the table trades with this player's board
        keep = [c for c in o.cr if self.rng.random() >= self.P['attrition']]
        if self.mode == 'goldfish':
            keep = []
        o.cr = keep
        for c in o.cr:
            c.dmg = 0; c.dt_hit = False; c.tp = 0; c.tt = 0
        for p in self.perms:
            p.dmg = 0; p.dt_hit = False
        if hasattr(self.plan, 'opp_end_step'):
            self.plan.opp_end_step(self, i)
        if o.hand > 7:
            o.hand = 7

    def opp_seat(self, i):
        seats = [s for s in range(4) if s != self.seat]
        return seats[i]

    def hazard(self):
        if self.mode == 'goldfish' or self.round < self.P['hazard_start']:
            return
        k = len(self.living())
        p = min(0.35, 0.05 + 0.03 * (self.round - self.P['hazard_start'])) * k / 3
        hb = self.P.get('hazard_board')
        if hb:
            # sensitivity option: the chance another player wins scales with the creature power
            # opponents have on board (hb = typical power per opponent mid-game)
            pw = sum(max(0, self.opower(c)) for i in self.living() for c in self.opps[i].cr)
            p *= 0.5 + 0.5 * min(2.0, pw / (hb * max(1, k)))
        if self.rng.random() < p:
            if hasattr(self.plan, 'stop_hazard') and self.plan.stop_hazard(self):
                return
            raise Lose('opponent_won')

    # ---------------------------------------------------------- my turn
    def end_of_turn_cleanup(self):
        for p in self.perms:
            p.tp = 0; p.tt = 0; p.tkw = set(); p.dmg = 0; p.dt_hit = False
        for i in self.living():
            for c in self.opps[i].cr:
                c.tp = 0; c.tt = 0; c.dmg = 0; c.dt_hit = False
        self.sba()

    def my_turn(self):
        self.my_active = True
        self.died_mine_turn = 0
        for o in self.opps:
            o.lost_turn = 0
        for p in self.perms:
            p.sick = False
        self.untap_mana()
        self.emit('upkeep')
        self.emit('any_upkeep')
        n = 0 if (self.round == 1 and self.seat == 0) else 1
        self.draw(n)
        self.emit('draw_step')
        self.plan.main(self, 1)
        self.plan.combat(self)
        self.plan.main(self, 2)
        self.emit('my_end')
        self.end_of_turn_cleanup()
        ex = len(self.hand) - 7
        if ex > 0:
            self.hand.sort(key=lambda c: (not self.is_land(c), CARDS[c]['val'] if c in CARDS else 0))
            disc = self.hand[:ex]; self.hand = self.hand[ex:]
            self.gy += disc
            self.emit('discard', disc)
        self.my_active = False

    def play(self):
        result = dict(win=False, turn=None, reason='timeout')
        try:
            for r in range(1, self.P['max_rounds'] + 1):
                self.round = r
                for s in range(4):
                    if s == self.seat:
                        self.my_turn()
                    else:
                        self.opp_turn([x for x in range(4) if x != self.seat].index(s))
                self.hazard()
        except Win:
            result = dict(win=True, turn=self.round, reason='win')
        except Lose as e:
            result = dict(win=False, turn=self.round, reason=str(e))
        result.update(opening=self.opening, cmd_first=self.cmd_first, cmd_casts=self.cmd_casts,
                      dmg=dict(self.dmg), seen=self.seen, casts=dict(self.casts),
                      removed=dict(self.removed), saves=dict(self.saves), A=self.A,
                      life=self.life, seat=self.seat,
                      opp_life=[o.life for o in self.opps], flags=dict(self.flags))
        return result


def default_blocks(g, attackers):
    """Block to stay alive: free kills first, then fodder chumps, then anything if lethal."""
    mine = [p for p in g.creatures() if not p.tapped and 'cant_block' not in g.kws(p)]
    blocks, used = {}, set()
    total = sum(max(0, g.opower(c)) for c in attackers)
    for c in sorted(attackers, key=lambda c: -g.opower(c)):
        elig = [p for p in mine if p.uid not in used and (not c.fly or 'flying' in g.kws(p) or 'reach' in g.kws(p))]
        if not elig:
            continue
        cp, ct = g.opower(c), g.otough(c)
        good = [p for p in elig if (g.power(p) >= ct or 'deathtouch' in g.kws(p)) and
                (g.tough(p) > cp and not c.dt)]
        fod = [p for p in elig if g.plan.fodder_value(g, p) <= 0.5]
        pick = None
        if good:
            pick = min(good, key=lambda p: g.plan.fodder_value(g, p))
        elif fod and (cp >= 3 or g.life <= 20):
            pick = min(fod, key=lambda p: g.plan.fodder_value(g, p))
        elif total >= g.life:
            pick = min(elig, key=lambda p: g.plan.fodder_value(g, p))
        if pick is not None:
            used.add(pick.uid); blocks[id(c)] = pick
            total -= cp
    return blocks


# shared tokens
card('Treasure', '0', 'A', role='token', val=0.3, colors=set())
card('Zombie Token', '0', 'C', pt=(2, 2), sub={'Zombie'}, colors={'B'}, role='token', val=0.4)
card('Eldrazi Spawn', '0', 'C', pt=(0, 1), sub={'Eldrazi'}, colors=set(), role='token', val=0.15)
card('Eldrazi Scion', '0', 'C', pt=(1, 1), sub={'Eldrazi'}, colors=set(), role='token', val=0.2)


def run(deck, cmd, P, seeds, plan):
    return [Game(deck, cmd, P, s, plan).play() for s in seeds]

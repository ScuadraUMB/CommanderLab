"""Nekusar, the Mindrazer — Monte Carlo game simulator.

4-player pod (you + 3 opponents at 40 life). Opponents are abstract: hand size,
lands, board power. Your deck is played card-by-card by a greedy heuristic AI.

Interaction modes:
  goldfish   - opponents never interact, never attack, never win.
  flat       - opponents interact at base rates; each picks its target uniformly.
  archenemy  - same base rates, but the chance each opponent aims at you scales
               with your Archenemy Score (cumulative EDHREC salt of every card you
               have cast) versus the table's salt baseline.
"""
import random, re, math
from collections import defaultdict, Counter

# --------------------------------------------------------------------------- data
def parse_cost(s):
    num = ''.join(ch for ch in s if ch.isdigit())
    pips = []
    for ch in s:
        if ch.isdigit():
            continue
        pips.append('BR' if ch == 'H' else ch)  # H = {B/R} hybrid
    return (int(num) if num else 0), pips

CARDS = {}
def card(name, cost, t, salt, threat=0, role='blank', **kw):
    g, pips = parse_cost(cost)
    d = dict(name=name, g=g, pips=pips, t=t, salt=salt, threat=threat, role=role,
             red=any('R' in p for p in pips), blue=any('U' in p for p in pips))
    d.update(kw)
    CARDS[name] = d

NEK = 'Nekusar, the Mindrazer'
# t: C creature, A artifact, E enchantment, I instant, S sorcery, P planeswalker
card(NEK, '2UBR', 'C', 1.60, 10, 'commander', wiz=True)
# fast mana
card('Sol Ring', '1', 'A', 1.25, 2, 'rock', mana=['C', 'C'])
card('Arcane Signet', '2', 'A', 0.30, 1, 'rock', mana=['UBR'])
card('Fellwar Stone', '2', 'A', 0.20, 1, 'rock', mana=['UBR'])
card('Thought Vessel', '2', 'A', 0.30, 1, 'rock', mana=['C'], nomax=True)
card('Dimir Signet', '2', 'A', 0.20, 1, 'rock', mana=['UB'])
card('Izzet Signet', '2', 'A', 0.20, 1, 'rock', mana=['UR'])
card('Rakdos Signet', '2', 'A', 0.20, 1, 'rock', mana=['BR'])
card('Talisman of Creativity', '2', 'A', 0.20, 1, 'rock', mana=['UR'])
card('Talisman of Dominance', '2', 'A', 0.20, 1, 'rock', mana=['UB'])
card('Talisman of Indulgence', '2', 'A', 0.20, 1, 'rock', mana=['BR'])
card('Dark Ritual', 'B', 'I', 0.50, 0, 'ritual')
# counters
card('Arcane Denial', '1U', 'I', 1.20, 0, 'counter')
card('Counterspell', 'UU', 'I', 1.30, 0, 'counter')
card('Negate', '1U', 'I', 0.90, 0, 'counter')
card('Drown in the Loch', 'UB', 'I', 1.30, 0, 'counter')
# removal (instant unless noted)
card('Bedevil', 'BBR', 'I', 0.30, 0, 'removal')
card('Chaos Warp', '2R', 'I', 0.90, 0, 'removal')
card('Terminate', 'BR', 'I', 0.30, 0, 'removal')
card('Infernal Grasp', '1B', 'I', 0.40, 0, 'removal')
card('Feed the Swarm', '1B', 'S', 0.30, 0, 'removal')
card('Cyclonic Rift', '1U', 'I', 2.35, 0, 'rift')
card('Damnation', '2BB', 'S', 1.25, 0, 'wipe')
card('Toxic Deluge', '2B', 'S', 1.35, 0, 'wipe')
card('Blasphemous Act', '8R', 'S', 1.00, 0, 'wipe', act=True)
# wheels
card('Windfall', '2U', 'S', 1.20, 0, 'wheel', wk='greatest')
card('Whispering Madness', '2UB', 'S', 0.90, 0, 'wheel', wk='greatest')
card('Dark Deal', '2B', 'S', 0.70, 0, 'wheel', wk='minus1')
card('Winds of Change', 'R', 'S', 0.70, 0, 'wheel', wk='shuffle_same')
card('Reforge the Soul', '3RR', 'S', 1.10, 0, 'wheel', wk='discard7', miracle=(1, ['R']))
card('Echo of Eons', '4UU', 'S', 1.40, 0, 'wheel', wk='shuffle7', fb=(2, ['U']))
card('Time Spiral', '4UU', 'S', 1.55, 0, 'wheel', wk='timespiral')
card('Wheel and Deal', '3U', 'I', 0.80, 0, 'wheel', wk='wnd')
card("Khorvath's Fury", '4R', 'S', 0.50, 0, 'wheel', wk='khorvath')
card('Incendiary Command', '3RR', 'S', 0.60, 0, 'wheel', wk='incendiary')
# copies
card('Twincast', 'UU', 'I', 0.40, 0, 'copy')
card('Galvanic Iteration', 'UR', 'I', 0.40, 0, 'galvanic', fb=(1, ['U', 'R']))
# engines / permanents
card('Underworld Dreams', 'BBB', 'E', 1.10, 6, 'engine')
card('Spiteful Visions', '2HH', 'E', 1.00, 6, 'engine')
card('Megrim', '2B', 'E', 1.00, 4, 'engine')
card("Liliana's Caress", '1B', 'E', 0.60, 3, 'engine')
card('Phyrexian Tyranny', 'UBR', 'E', 1.30, 5, 'engine')
card('Fevered Visions', '1UR', 'E', 0.70, 3, 'engine')
card('Waste Not', '1B', 'E', 0.60, 3, 'engine')
card('Bloodchief Ascension', 'B', 'E', 0.60, 2, 'engine')
card('Forced Fruition', '4U', 'E', 1.55, 8, 'engine')
card('Propaganda', '2U', 'E', 1.45, 2, 'engine')
card('Sigil of Sleep', 'U', 'E', 0.30, 0, 'removal_weak')
card("Teferi's Puzzle Box", '4', 'A', 1.00, 6, 'engine')
card('Psychosis Crawler', '5', 'C', 0.60, 6, 'engine')
card('Scrawling Crawler', '3', 'C', 1.00, 4, 'engine')
card('Sheoldred, the Apocalypse', '2BB', 'C', 2.28, 8, 'engine')
card('Fate Unraveler', '3B', 'C', 0.60, 4, 'engine')
card('Razorkin Needlehead', 'RR', 'C', 0.60, 4, 'engine')
card('Kederekt Parasite', 'B', 'C', 0.50, 3, 'engine')
card('Stormfist Crusader', 'BR', 'C', 0.70, 3, 'engine')
card('Ghyrson Starn, Kelermorph', '1UR', 'C', 1.20, 7, 'engine', ward=True)
card('Harmonic Prodigy', '1R', 'C', 0.80, 5, 'engine', wiz=True)
card('Kuja, Genome Sorcerer', '2BR', 'C', 0.40, 5, 'engine', wiz=True)
card('Kess, Dissident Mage', '1UBR', 'C', 0.70, 5, 'engine', wiz=True)
card("Jace's Archivist", '1UU', 'C', 0.90, 6, 'engine', wiz=True)
card('Magus of the Wheel', '2R', 'C', 1.00, 5, 'engine', wiz=True)
card('Nightscape Familiar', '1B', 'C', 0.30, 2, 'engine')
card('Lightning Greaves', '2', 'A', 0.60, 1, 'equip')
card('Swiftfoot Boots', '2', 'A', 0.40, 1, 'equip')
# sideboard
card('Ob Nixilis, the Hate-Twisted', '3B', 'P', 1.00, 7, 'engine')
card('Library of Leng', '1', 'A', 0.30, 0, 'engine', nomax=True)
card('The Locust God', '4UR', 'C', 0.60, 6, 'engine')
card('Whirlpool Warrior', '2U', 'C', 0.40, 3, 'engine')
card('BLANK', '0', 'X', 0.0, 0, 'blank')
# Underworld Breach: until end of turn, each nonland card in your graveyard has escape (its mana cost
# plus exile three other cards from your graveyard). Sacrifice it at the beginning of the end step.
# Escaped instants and sorceries go back to the graveyard, so a wheel can be recast while fuel lasts.
card('Underworld Breach', '1R', 'E', 1.60, 6, 'breach', gc=True)
# candidate adds
card('Wheel of Fortune', '2R', 'S', 1.2816, 0, 'wheel', wk='discard7')
card('Timetwister', '2U', 'S', 1.5771, 0, 'wheel', wk='shuffle7')
card("Day's Undoing", '2U', 'S', 0.3158, 0, 'wheel', wk='daysundo')
card('Burning Inquiry', 'R', 'S', 0.7841, 0, 'wheel', wk='inquiry')
card('Vision Skeins', '1U', 'I', 0.0444, 0, 'wheel', wk='skeins')
card('Kami of the Crescent Moon', 'UU', 'C', 0.2634, 4, 'engine')
card('Bloodletter of Aclazotz', '1BBB', 'C', 1.2295, 7, 'engine')
card('Deflecting Swat', '2R', 'I', 1.7264, 0, 'protect')
card('Mind Stone', '2', 'A', 0.0, 1, 'rock', mana=['C'])
card('Molten Psyche', '1RR', 'S', 0.40625, 0, 'wheel', wk='psyche')
card('Orcish Bowmasters', '1B', 'C', 2.09, 6, 'engine', gc=True)

# lands: colors, etb rule, land types (I/S/M)
LANDS = {
    'Blackcleave Cliffs': ('BR', 'fast', ''), 'Blood Crypt': ('BR', 'shock', 'SM'),
    'Bloodstained Mire': ('BR', 'fetch', 'SM'), 'Bojuka Bog': ('B', 'tapped', ''),
    'Choked Estuary': ('UB', 'reveal:IS', ''), 'Command Tower': ('UBR', 'u', ''),
    'Darkslick Shores': ('UB', 'fast', ''), 'Dragonskull Summit': ('BR', 'check:SM', ''),
    'Drowned Catacomb': ('UB', 'check:IS', ''), 'Exotic Orchard': ('UBR', 'u', ''),
    'Fiery Islet': ('UR', 'u', ''), 'Frostboil Snarl': ('UR', 'reveal:IM', ''),
    'Hidden Lair': ('UB', 'lair', ''), 'Island': ('U', 'u', 'I'),
    'Luxury Suite': ('BR', 'u', ''), 'Mikokoro, Center of the Sea': ('C', 'u', ''),
    'Morphic Pool': ('UB', 'u', ''), 'Mountain': ('R', 'u', 'M'),
    'Polluted Delta': ('UB', 'fetch', 'IS'), 'Scalding Tarn': ('UR', 'fetch', 'IM'),
    'Scorched Geyser': ('UR', 'basics2', 'IM'), 'Shivan Reef': ('UR', 'u', ''),
    'Smoldering Marsh': ('BR', 'basics2', 'SM'), 'Spirebluff Canal': ('UR', 'fast', ''),
    'Steam Vents': ('UR', 'shock', 'IM'), 'Sulfur Falls': ('UR', 'check:IM', ''),
    'Sulfurous Springs': ('BR', 'u', ''), 'Sunken Hollow': ('UB', 'basics2', 'IS'),
    'Swamp': ('B', 'u', 'S'), 'Training Center': ('UR', 'u', ''),
    'Underground River': ('UB', 'u', ''), 'Watery Grave': ('UB', 'shock', 'IS'),
    'Wastes': ('C', 'u', ''),
}
REAL_SALT = {'Nekusar, the Mindrazer': 1.4233, 'Arcane Denial': 0.4638, 'Arcane Signet': 0.4, 'Bedevil': 0.1616, 'Blasphemous Act': 0.6681, 'Bloodchief Ascension': 1.0494, 'Chaos Warp': 0.3564, 'Counterspell': 0.9565, 'Cyclonic Rift': 2.35, 'Damnation': 0.6577, 'Dark Deal': 0.7192, 'Dark Ritual': 0.6474, 'Dimir Signet': 0.0, 'Drown in the Loch': 0.301, 'Echo of Eons': 0.7641, 'Fate Unraveler': 0.5632, 'Feed the Swarm': 0.186, 'Fellwar Stone': 0.0, 'Fevered Visions': 0.2222, 'Forced Fruition': 0.9254, 'Galvanic Iteration': 0.3838, 'Ghyrson Starn, Kelermorph': 1.0612, 'Harmonic Prodigy': 0.5248, 'Infernal Grasp': 0.1981, 'Izzet Signet': 0.3529, "Jace's Archivist": 0.6497, 'Kederekt Parasite': 0.3967, 'Kess, Dissident Mage': 0.4444, "Khorvath's Fury": 0.625, 'Kuja, Genome Sorcerer': 0.6772, 'Lightning Greaves': 0.5296, "Liliana's Caress": 0.5867, 'Magus of the Wheel': 0.5263, 'Megrim': 0.4925, 'Negate': 0.4211, 'Nightscape Familiar': 0.1193, 'Phyrexian Tyranny': 1.1053, 'Propaganda': 1.2705, 'Psychosis Crawler': 0.589, 'Rakdos Signet': 0.0, 'Razorkin Needlehead': 0.6333, 'Reforge the Soul': 0.48, 'Scrawling Crawler': 0.7038, 'Sheoldred, the Apocalypse': 2.28, 'Sigil of Sleep': 0.7407, 'Sol Ring': 1.5939, 'Spiteful Visions': 0.5806, 'Stormfist Crusader': 0.1681, 'Swiftfoot Boots': 0.3733, 'Talisman of Creativity': 0.0, 'Talisman of Dominance': 0.0, 'Talisman of Indulgence': 0.0, "Teferi's Puzzle Box": 1.3355, 'Terminate': 0.201, 'Thought Vessel': 0.0, 'Time Spiral': 1.0603, 'Toxic Deluge': 0.813, 'Twincast': 0.375, 'Underworld Dreams': 0.6604, 'Waste Not': 0.8628, 'Wheel and Deal': 0.8824, 'Whispering Madness': 0.4681, 'Windfall': 0.8863, 'Winds of Change': 0.8444, 'Incendiary Command': 0.125, 'Library of Leng': 0.5094, 'Ob Nixilis, the Hate-Twisted': 0.3902, 'The Locust God': 0.5648, 'Whirlpool Warrior': 0.5882}
for _n, _v in REAL_SALT.items():
    CARDS[_n]['salt'] = _v

BASICS = {'Island', 'Swamp', 'Mountain', 'Wastes'}
WIZ_CARDS = {n for n, d in CARDS.items() if d.get('wiz')}

def load_deck(path):
    main, side, cmd = [], [], None
    sec = None
    for line in open(path):
        line = line.strip()
        if not line:
            continue
        if line.startswith('//'):
            sec = line[2:].strip().upper()
            continue
        m = re.match(r'(\d+)\s+(.+?)(?:\s+\(|\s*$)', line)
        n, name = int(m.group(1)), m.group(2)
        if sec == 'COMMANDER':
            cmd = name
            sec = None
        elif sec == 'SIDEBOARD':
            side += [name] * n
        else:
            main += [name] * n
    for c in main + side:
        assert c in CARDS or c in LANDS, c
    return cmd, main, side

# ------------------------------------------------------------------ parameters
BASE = dict(
    mode='goldfish', nek_policy='asap', wheel_min=9, hold_up=True, max_rounds=16,
    p_removal=0.30,   # per opponent turn: opponent casts a removal spell
    p_wipe=0.04,      # per opponent turn (from round 4): board wipe
    p_counter=0.06,   # per opponent, per key spell you cast (from round 3)
    salt_rate=0.65,   # salt the average opponent puts on the table per round
    hazard_start=6,   # round from which another player may win
)

class Lose(Exception):
    pass

class Win(Exception):
    pass

# ----------------------------------------------------------------------- game
class Game:
    def __init__(self, deck, P, seed):
        self.P = P
        self.mode = P['mode']
        self.rng = random.Random(seed)
        self.eval = False
        self.lib = list(deck)
        self.rng.shuffle(self.lib)
        self.hand, self.gy = [], []
        self.lands = []          # dicts: n, tapped_now, entered_round
        self.perms = []          # dicts: n, sick
        self.tokens = 0          # Kuja wizard tokens
        self.trance = False
        self.locusts = 0
        self.nek_casts = 0
        self.life = 40
        self.opp_life = [40, 40, 40]
        self.opp_hand = [7, 7, 7]
        self.opp_lands = [0, 0, 0]
        self.opp_power = [0, 0, 0]
        self.lost_turn = [0, 0, 0]
        self.round = 0
        self.seat = self.rng.randrange(4)
        self.my_active = False
        self.pool = []
        self.land_units_total = 0
        self.A = 0.0
        self.bloodchief = 0
        self.first_draw_done = True
        self.miracle_ready = False
        self.kess_used = False
        self.open_mana = 0
        self.dmg = defaultdict(float)
        self.seen = {}
        self.casts = Counter()
        self.nek_first = None
        self.land_played = False
        self.mulligan()

    # ---------------------------------------------------------- utilities
    def clone(self):
        g = Game.__new__(Game)
        g.__dict__.update(self.__dict__)
        if not hasattr(self, 'drawn_turn'):
            self.drawn_turn = [0, 0, 0]
        for k in ('lib', 'hand', 'gy', 'pool', 'opp_life', 'opp_hand', 'opp_lands',
                  'opp_power', 'lost_turn', 'drawn_turn'):
            setattr(g, k, list(getattr(self, k)))
        g.lands = [dict(x) for x in self.lands]
        g.perms = [dict(x) for x in self.perms]
        g.dmg = defaultdict(float, self.dmg)
        g.seen = dict(self.seen)
        g.casts = Counter(self.casts)
        g.rng = random.Random()
        g.rng.setstate(self.rng.getstate())
        g.eval = True
        return g

    def mulligan(self):
        if self.P.get('no_mull'):
            self.hand = [self.lib.pop() for _ in range(7)]
            self.opening = list(self.hand)
            for c in self.hand:
                self.seen.setdefault(c, 0)
            return
        for attempt in range(3):
            self.hand = [self.lib.pop() for _ in range(7)]
            nl = sum(1 for c in self.hand if c in LANDS)
            if 2 <= nl <= 5 or attempt == 2:
                break
            self.lib += self.hand
            self.rng.shuffle(self.lib)
        # first mulligan is free in Commander; second costs a card
        if attempt == 2:
            worst = max(self.hand, key=lambda c: -1 if c in LANDS else CARDS[c]['g'] + len(CARDS[c]['pips']))
            self.hand.remove(worst)
            self.lib.insert(0, worst)
        for c in self.hand:
            self.seen.setdefault(c, 0)

    def has(self, n):
        for p in self.perms:
            if p['n'] == n:
                return True
        return False

    def living(self):
        return [i for i in range(3) if self.opp_life[i] > 0]

    def check_win(self):
        if all(l <= 0 for l in self.opp_life):
            raise Win()

    def hit(self, i, amt, src):
        if amt <= 0 or self.opp_life[i] <= 0:
            return
        extra = amt if (self.my_active and self.has('Bloodletter of Aclazotz')) else 0
        d = min(amt, self.opp_life[i])
        d2 = min(amt + extra, self.opp_life[i]) - d
        self.opp_life[i] -= amt + extra
        self.lost_turn[i] += amt + extra
        self.dmg[src] += d
        if d2:
            self.dmg['Bloodletter of Aclazotz'] += d2
        if self.opp_life[i] <= 0:
            self.check_win()

    def lose_life(self, amt):
        self.life -= amt
        if self.life <= 0 and not self.eval:
            raise Lose('died')

    def wizard_count(self):
        return sum(1 for p in self.perms if p['n'] in WIZ_CARDS) + self.tokens

    def red_perm(self):
        return any(CARDS[p['n']]['red'] for p in self.perms)

    def ping(self, i, src, wizard=False):
        """A 1-damage trigger; Trance Kuja doubles wizards; Ghyrson adds 2 on exactly-1."""
        d = 2 if (wizard and self.trance) else 1
        self.hit(i, d, src)
        if d == 1 and self.has('Ghyrson Starn, Kelermorph'):
            self.hit(i, 2, 'Ghyrson Starn, Kelermorph')

    def per_draw_est(self, i):
        """Expected life an opponent loses per card drawn right now."""
        gh = self.has('Ghyrson Starn, Kelermorph')
        one = 3 if gh else 1
        v = 0
        if self.has(NEK):
            trig = 2 if self.has('Harmonic Prodigy') else 1
            v += trig * (2 if self.trance else one)
        for n in ('Underworld Dreams', 'Spiteful Visions', 'Fate Unraveler', 'Razorkin Needlehead'):
            if self.has(n):
                v += one
        if self.has('Kederekt Parasite') and self.red_perm():
            v += one
        if self.has('Sheoldred, the Apocalypse'):
            v += 2
        if self.has('Scrawling Crawler'):
            v += 1
        if self.has('Ob Nixilis, the Hate-Twisted'):
            v += 2
        if self.has('Phyrexian Tyranny'):
            v += 1.5
        return v

    # ---------------------------------------------------------- drawing
    def opp_draw(self, i, n, pay_cap=0, exempt=0):
        if n <= 0 or self.opp_life[i] <= 0:
            return
        self.opp_hand[i] += n
        if not hasattr(self, 'drawn_turn'):
            self.drawn_turn = [0, 0, 0]
        self.drawn_turn[i] += n
        nek = self.has(NEK)
        trig = 2 if self.has('Harmonic Prodigy') else 1
        pingers = [s for s in ('Underworld Dreams', 'Spiteful Visions', 'Fate Unraveler',
                               'Razorkin Needlehead') if self.has(s)]
        if self.has('Kederekt Parasite') and self.red_perm():
            pingers.append('Kederekt Parasite')
        sheol = self.has('Sheoldred, the Apocalypse')
        scrawl = self.has('Scrawling Crawler')
        ob = self.has('Ob Nixilis, the Hate-Twisted')
        tyr = self.has('Phyrexian Tyranny')
        bow = self.has('Orcish Bowmasters')
        if not (nek or pingers or sheol or scrawl or ob or tyr or bow):
            return
        for k in range(n):
            if self.opp_life[i] <= 0:
                return
            if nek:
                for _t in range(trig):
                    self.ping(i, NEK, wizard=True)
            for s in pingers:
                self.ping(i, s)
            if bow and k >= exempt:
                self.ping(i, 'Orcish Bowmasters')
            if sheol:
                self.hit(i, 2, 'Sheoldred, the Apocalypse')
            if scrawl:
                self.hit(i, 1, 'Scrawling Crawler')
            if ob:
                self.hit(i, 2, 'Ob Nixilis, the Hate-Twisted')
            if tyr:
                if pay_cap > 0:
                    pay_cap -= 1
                else:
                    self.hit(i, 2, 'Phyrexian Tyranny')

    def draw_me(self, n):
        for _ in range(n):
            if not self.lib:
                if self.eval:
                    return
                raise Lose('decked')
            c = self.lib.pop()
            self.hand.append(c)
            if c not in self.seen:
                self.seen[c] = self.round
            if self.my_active and not self.first_draw_done:
                self.first_draw_done = True
                if c == 'Reforge the Soul':
                    self.miracle_ready = True
            if self.has('Psychosis Crawler'):
                for i in self.living():
                    self.ping(i, 'Psychosis Crawler')
            if self.has('Spiteful Visions'):
                self.lose_life(1)
            if self.has('Sheoldred, the Apocalypse'):
                self.life += 2
            if self.has('Phyrexian Tyranny'):
                if self.my_active and self.life <= 8 and len(self.pool) >= 2:
                    self.pool = self.pool[2:]
                else:
                    self.lose_life(2)
            if self.has('The Locust God'):
                self.locusts += 1

    def opp_discard(self, i, n):
        if n <= 0 or self.opp_life[i] <= 0:
            return
        self.opp_hand[i] -= n
        meg = self.has('Megrim'); car = self.has("Liliana's Caress")
        blood = self.bloodchief >= 3 and self.has('Bloodchief Ascension')
        waste = self.has('Waste Not')
        for _ in range(n):
            if self.opp_life[i] <= 0:
                return
            if meg:
                self.hit(i, 2, 'Megrim')
            if car:
                self.hit(i, 2, "Liliana's Caress")
            if blood:
                self.hit(i, 2, 'Bloodchief Ascension'); self.life += 2
            if waste:
                r = self.rng.random()
                if r < 0.38:
                    if self.my_active:
                        self.pool += [('B', 'X'), ('B', 'X')]
                elif r >= 0.68:
                    self.dmg['Waste Not (cards)'] += 0
                    self.draw_me(1)

    def opp_to_gy(self, i, n):
        if self.bloodchief >= 3 and self.has('Bloodchief Ascension'):
            for _ in range(n):
                self.hit(i, 2, 'Bloodchief Ascension'); self.life += 2

    # ---------------------------------------------------------- mana
    def land_colors(self, L):
        cols = LANDS[L['n']][0]
        if L['n'] == 'Hidden Lair':
            if not (any(x['n'] in BASICS for x in self.lands) or L['entered'] == self.round):
                return 'C'
        return cols

    def cost_of(self, name, alt=None):
        d = CARDS[name]
        g, pips = alt if alt else (d['g'], d['pips'])
        if name == NEK and not alt:
            g += 2 * self.nek_casts
        if d.get('act') and not alt:
            g = max(0, 8 - self.creature_count())
        if self.has('Nightscape Familiar') and (d['red'] or d['blue']) and d['t'] in 'CAEISP':
            g = max(0, g - 1)
        return g, pips

    def creature_count(self):
        mine = sum(1 for p in self.perms if CARDS[p['n']]['t'] == 'C') + self.tokens
        return mine + sum(p // 2 for p in self.opp_power)

    @staticmethod
    def solve(pool, g, pips, reserve=0):
        avail = list(pool)
        for pip in sorted(pips, key=lambda p: sum(1 for u in avail if any(c in u[0] for c in p))):
            cands = [u for u in avail if u[0] != 'C' and any(c in u[0] for c in pip)]
            if not cands:
                return None
            best = min(cands, key=lambda u: len(u[0]))
            avail.remove(best)
        if len(avail) - reserve < g:
            return None
        avail.sort(key=lambda u: (u[0] != 'C', len(u[0])))
        return avail[g:]

    def can_pay(self, g, pips, reserve=0):
        return self.solve(self.pool, g, pips, reserve) is not None

    def pay(self, g, pips, reserve=0):
        r = self.solve(self.pool, g, pips, reserve)
        if r is None:
            return False
        self.pool = r
        return True

    def kess_ok(self, n):
        return (self.my_active and not self.kess_used and n in self.gy
                and self.has('Kess, Dissident Mage'))

    def breach_on(self):
        return self.my_active and self.has('Underworld Breach')

    def breach_fuel(self, n):
        return len(self.gy) - 1 >= 3 if n in self.gy else len(self.gy) >= 3

    def breach_exile(self, n):
        """Exile three other cards from the graveyard: lands and dead cards first, wheels and Dark Ritual last."""
        def keep(c):
            d = CARDS.get(c)
            if c in LANDS or d is None:
                return 0
            if d['role'] in ('wheel', 'ritual', 'galvanic'):
                return 3 + d['g'] * 0.01
            return 1 + d['salt'] * 0.1
        for c in sorted(self.gy, key=keep)[:3]:
            self.gy.remove(c)
        self.casts['Breach exile (cards)'] += 3

    def kess_take(self, n):
        self.gy.remove(n)
        self.kess_used = True
        self.casts['Kess flashback: ' + n] += 1

    def ritual_help(self, g, pips, reserve=0):
        """Pay using Dark Ritual if needed. Returns True if payment succeeded."""
        if self.pay(g, pips, reserve):
            return True
        if 'Dark Ritual' in self.hand:
            trial = self.solve(self.pool, 0, ['B'])
            if trial is not None:
                trial = trial + [('B', 'X')] * 3
                if self.solve(trial, g, pips, reserve) is not None:
                    self.hand.remove('Dark Ritual')
                    self.gy.append('Dark Ritual')
                    self.casts['Dark Ritual'] += 1
                    self.A += CARDS['Dark Ritual']['salt']
                    self.on_noncreature_cast()
                    self.pool = trial
                    return self.pay(g, pips, reserve)
        while self.breach_on() and 'Dark Ritual' in self.gy and len(self.gy) - 1 >= 3 + getattr(self, 'breach_need', 0):
            trial = self.solve(self.pool, 0, ['B'])
            if trial is None:
                break
            trial = trial + [('B', 'X')] * 3
            self.gy.remove('Dark Ritual'); self.breach_exile('Dark Ritual'); self.gy.append('Dark Ritual')
            self.casts['Dark Ritual (escaped)'] += 1
            self.A += CARDS['Dark Ritual']['salt']
            self.on_noncreature_cast()
            self.pool = trial
            if self.pay(g, pips, reserve):
                return True
        if self.kess_ok('Dark Ritual'):
            trial = self.solve(self.pool, 0, ['B'])
            if trial is not None:
                trial = trial + [('B', 'X')] * 3
                if self.solve(trial, g, pips, reserve) is not None:
                    self.kess_take('Dark Ritual')
                    self.casts['Dark Ritual'] += 1
                    self.A += CARDS['Dark Ritual']['salt']
                    self.on_noncreature_cast()
                    self.pool = trial
                    return self.pay(g, pips, reserve)
        return False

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

    # ---------------------------------------------------------- threats
    def threat(self, n):
        d = CARDS[n]
        t = d['threat']
        if n == 'Harmonic Prodigy' and not self.has(NEK):
            t = 2
        if n == 'Kederekt Parasite' and not self.red_perm():
            t = 1
        if n == 'Bloodchief Ascension' and self.bloodchief >= 3:
            t = 6
        if n == 'Kuja, Genome Sorcerer' and self.trance:
            t = 8
        return t

    def protected(self):
        neq = sum(1 for p in self.perms if CARDS[p['n']]['role'] == 'equip')
        if not neq:
            return set()
        cr = sorted((p['n'] for p in self.perms if CARDS[p['n']]['t'] == 'C'),
                    key=lambda n: -self.threat(n))
        return set(cr[:neq])

    def haste(self):
        return any(CARDS[p['n']]['role'] == 'equip' for p in self.perms)

    def remove_perm(self, n, to_cmd=False):
        for k, p in enumerate(self.perms):
            if p['n'] == n:
                del self.perms[k]
                break
        if n == NEK:
            return  # command zone
        if n == 'Kuja, Genome Sorcerer':
            self.trance = False
        self.gy.append(n)

    def wipe_creatures(self):
        for p in list(self.perms):
            if CARDS[p['n']]['t'] == 'C':
                self.remove_perm(p['n'])
        self.tokens = 0
        self.trance = False
        self.locusts = 0

    # ---------------------------------------------------------- casting
    def key_spell(self, n):
        d = CARDS[n]
        return d['role'] in ('commander', 'wheel') or d['threat'] >= 5

    def held(self, roles):
        return [c for c in self.hand if c in CARDS and CARDS[c]['role'] in roles]

    def reserve(self):
        if not self.P['hold_up'] or self.mode == 'goldfish':
            return 0
        if not (self.has(NEK) or sum(self.threat(p['n']) for p in self.perms) >= 12):
            return 0
        hc = self.held(('counter',))
        if not hc:
            return 0
        return min(CARDS[c]['g'] + len(CARDS[c]['pips']) for c in hc)

    def on_noncreature_cast(self):
        if self.tokens:
            trig = 2 if self.has('Harmonic Prodigy') else 1
            for i in self.living():
                for _ in range(self.tokens * trig):
                    self.ping(i, 'Kuja, Genome Sorcerer', wizard=True)

    def opp_counters(self, n):
        """Do opponents counter this spell? (not during AI look-ahead)."""
        if self.eval or self.mode == 'goldfish' or self.round < 3 or not self.key_spell(n):
            return False
        m = self.aggro_mult()
        for i in self.living():
            if self.rng.random() < self.P['p_counter'] * m:
                # counter-war: we fight back with our own counter if we can
                for c in self.held(('counter',)):
                    if self.pay(CARDS[c]['g'], CARDS[c]['pips']):
                        self.hand.remove(c); self.gy.append(c); self.casts[c] += 1
                        self.A += CARDS[c]['salt']
                        return False
                for c in [x for x in set(self.gy) if x in CARDS and CARDS[x]['role'] == 'counter']:
                    if self.kess_ok(c) and self.pay(CARDS[c]['g'], CARDS[c]['pips']):
                        self.kess_take(c); self.casts[c] += 1
                        self.A += CARDS[c]['salt']
                        return False
                return True
        return False

    def cast(self, n, zone='hand', alt=None, reserve=0):
        g, pips = self.cost_of(n, alt)
        if not self.ritual_help(g, pips, reserve):
            return False
        if zone == 'hand':
            self.hand.remove(n)
        elif zone == 'gy':
            self.gy.remove(n)
        self.casts[n] += 1
        self.A += CARDS[n]['salt']
        d = CARDS[n]
        if d['t'] != 'C':
            self.on_noncreature_cast()
        if self.opp_counters(n):
            if n == NEK:
                self.nek_casts += 1
            elif zone != 'gy':
                self.gy.append(n)
            return True
        self.resolve(n, zone)
        return True

    def resolve(self, n, zone):
        d = CARDS[n]
        r = d['role']
        if n == NEK:
            self.nek_casts += 1
            if self.nek_first is None:
                self.nek_first = self.round
        if d['t'] in 'CAEP':
            self.perms.append(dict(n=n, sick=True))
            if n == 'Orcish Bowmasters':
                L = self.living()
                if L:
                    self.ping(min(L, key=lambda j: self.opp_life[j]), 'Orcish Bowmasters')
            if r == 'rock':
                self.pool += [(m, 'A') for m in d['mana']]
            if n == 'Whirlpool Warrior':
                self.do_wheel('me_shuffle')
            return
        exile = zone == 'gy'
        if r == 'wheel':
            if d['wk'] in ('shuffle7', 'timespiral'):
                self.do_wheel(d['wk'])
                if n == 'Time Spiral':
                    self.untap_lands(6)
                    exile = True
            else:
                self.do_wheel(d['wk'])
        elif r == 'removal':
            self.kill_opp_threat()
        elif r == 'wipe':
            if n == 'Toxic Deluge':
                self.lose_life(4)
            self.opp_power = [0, 0, 0]
            self.wipe_creatures()
        elif r == 'rift_overload':
            pass
        if not exile:
            self.gy.append(n)

    def untap_lands(self, k):
        used = self.land_units_total - sum(1 for u in self.pool if u[1] == 'L')
        cols = [self.land_colors(L) for L in self.lands]
        cols.sort(key=len, reverse=True)
        self.pool += [(c, 'L') for c in cols[:min(k, used)]]

    def kill_opp_threat(self):
        L = self.living()
        if L:
            i = max(L, key=lambda j: self.opp_power[j])
            self.opp_power[i] = max(0, self.opp_power[i] - 4)

    # ---------------------------------------------------------- wheels
    def do_wheel(self, kind):
        L = self.living()
        if kind in ('greatest', 'minus1', 'discard7', 'incendiary'):
            my_n = len(self.hand)
            self.gy += self.hand
            self.hand = []
            ns = {i: self.opp_hand[i] for i in L}
            for i in L:
                self.opp_discard(i, ns[i])
            if kind == 'greatest':
                N = max([my_n] + list(ns.values()))
                self.draw_me(N)
                for i in L:
                    self.opp_draw(i, N, 1 if self.opp_lands[i] >= 4 else 0)
            elif kind == 'minus1':
                self.draw_me(max(0, my_n - 1))
                for i in L:
                    self.opp_draw(i, max(0, ns[i] - 1), 1 if self.opp_lands[i] >= 4 else 0)
            elif kind == 'discard7':
                self.draw_me(7)
                for i in L:
                    self.opp_draw(i, 7, 1 if self.opp_lands[i] >= 4 else 0)
            else:  # incendiary: discard, draw that many; + 4 dmg to lowest opponent
                self.draw_me(my_n)
                for i in L:
                    self.opp_draw(i, ns[i], 1 if self.opp_lands[i] >= 4 else 0)
                L2 = self.living()
                if L2:
                    self.hit(min(L2, key=lambda j: self.opp_life[j]), 4, 'Incendiary Command')
        elif kind in ('shuffle_same', 'me_shuffle'):
            my_n = len(self.hand)
            self.lib += self.hand; self.hand = []
            self.rng.shuffle(self.lib)
            self.draw_me(my_n)
            if kind == 'shuffle_same':
                for i in L:
                    h = self.opp_hand[i]; self.opp_hand[i] = 0
                    self.opp_draw(i, h, 1 if self.opp_lands[i] >= 4 else 0)
        elif kind in ('shuffle7', 'timespiral'):
            self.lib += self.hand + self.gy
            self.hand, self.gy = [], []
            self.rng.shuffle(self.lib)
            self.draw_me(7)
            for i in L:
                self.opp_hand[i] = 0
                self.opp_draw(i, 7, 1 if self.opp_lands[i] >= 4 else 0)
        elif kind == 'psyche':
            metal = sum(1 for p in self.perms if CARDS[p['n']]['t'] == 'A') >= 3
            my_n = len(self.hand)
            self.lib += self.hand; self.hand = []
            self.rng.shuffle(self.lib)
            self.draw_me(my_n)
            for i in L:
                h = self.opp_hand[i]; self.opp_hand[i] = 0
                self.opp_draw(i, h, 1 if self.opp_lands[i] >= 4 else 0)
                if metal:
                    self.hit(i, self.drawn_turn[i], 'Molten Psyche')
        elif kind == 'daysundo':
            self.do_wheel('shuffle7')
            self.turn_over = True
        elif kind == 'inquiry':
            self.draw_me(3)
            for _ in range(min(3, len(self.hand))):
                self.gy.append(self.hand.pop(self.rng.randrange(len(self.hand))))
            for i in L:
                self.opp_draw(i, 3, 1 if self.opp_lands[i] >= 4 else 0)
                self.opp_discard(i, min(3, self.opp_hand[i]))
        elif kind == 'skeins':
            self.draw_me(2)
            for i in L:
                self.opp_draw(i, 2, 1 if self.opp_lands[i] >= 4 else 0)
        elif kind == 'wnd':
            for i in L:
                self.opp_discard(i, self.opp_hand[i])
                self.opp_draw(i, 7, 1 if self.opp_lands[i] >= 4 else 0)
            self.draw_me(1)
        elif kind == 'khorvath':
            my_n = len(self.hand)
            self.gy += self.hand; self.hand = []
            self.draw_me(my_n + 1)
            disc_val = 2 * (self.has('Megrim') + self.has("Liliana's Caress") +
                            (self.bloodchief >= 3 and self.has('Bloodchief Ascension')))
            for i in L:
                h = self.opp_hand[i]
                friend = (h + 1) * self.per_draw_est(i) + h * disc_val
                if friend > h:
                    self.opp_discard(i, h)
                    self.opp_draw(i, h + 1, 1 if self.opp_lands[i] >= 4 else 0)
                else:
                    self.hit(i, h, "Khorvath's Fury")

    def rift_overload(self):
        for i in self.living():
            self.opp_hand[i] += 2 + self.opp_power[i] // 2
            self.opp_power[i] = 0

    # action builders: each returns a function f(game)->bool
    def wheel_actions(self):
        acts = []
        res = 0
        base = []
        for c in sorted(set(self.hand)):
            if c in CARDS and CARDS[c]['role'] == 'wheel':
                base.append(('hand', c))
        if 'Echo of Eons' in self.gy:
            base.append(('fb', 'Echo of Eons'))
        if self.has('Kess, Dissident Mage') and not self.kess_used:
            for c in sorted(set(self.gy)):
                if c in CARDS and CARDS[c]['role'] == 'wheel' and c != 'Echo of Eons':
                    base.append(('kess', c))
        if self.breach_on() or ('Underworld Breach' in self.hand and self.my_active):
            z = 'breach' if self.breach_on() else 'breach_cast'
            for c in sorted(set(self.gy)):
                if c in CARDS and CARDS[c]['role'] == 'wheel' and self.breach_fuel(c):
                    base.append((z, c))
        for n in ("Jace's Archivist", 'Magus of the Wheel'):
            for p in self.perms:
                if p['n'] == n and (not p['sick'] or self.haste()):
                    base.append(('act', n))
                    break
        if not base:
            return []
        extras = [()]
        if 'Twincast' in self.hand:
            extras.append(('twincast',))
        if 'Galvanic Iteration' in self.hand:
            extras.append(('galvanic_hand',))
        if 'Galvanic Iteration' in self.gy:
            extras.append(('galvanic_fb',))
        if 'Cyclonic Rift' in self.hand:
            extras.append(('rift',))
        for b in base:
            for e in extras:
                if e and b[0] == 'act':
                    if e[0] != 'rift':
                        continue
                acts.append((b, e))
        return acts

    def run_action(self, act, reserve=0):
        (zone, n), extra = act
        ex = extra[0] if extra else None
        if ex == 'rift':
            if not self.ritual_help(6, ['U'], reserve):
                return False
            self.hand.remove('Cyclonic Rift'); self.gy.append('Cyclonic Rift')
            self.casts['Cyclonic Rift'] += 1; self.A += CARDS['Cyclonic Rift']['salt']
            self.on_noncreature_cast()
            self.rift_overload()
        copies = 0
        if ex in ('galvanic_hand', 'galvanic_fb'):
            z = 'hand' if ex == 'galvanic_hand' else 'gy'
            alt = None if z == 'hand' else CARDS['Galvanic Iteration']['fb']
            g, p = self.cost_of('Galvanic Iteration', alt)
            if not self.ritual_help(g, p, reserve):
                return False
            (self.hand if z == 'hand' else self.gy).remove('Galvanic Iteration')
            if z == 'hand':
                self.gy.append('Galvanic Iteration')
            self.casts['Galvanic Iteration'] += 1; self.A += CARDS['Galvanic Iteration']['salt']
            self.on_noncreature_cast()
            copies = 1
        if zone == 'act':
            if n == "Jace's Archivist":
                if not self.pay(0, ['U'], reserve):
                    return False
                if not self.has(n):
                    return False
                self.do_wheel('greatest')
            else:
                if not self.pay(1, ['R'], reserve):
                    return False
                self.remove_perm('Magus of the Wheel')
                self.do_wheel('discard7')
            self.casts[n + ' (activation)'] += 1
            return True
        d = CARDS[n]
        if zone == 'breach_cast':
            bg, bp = self.cost_of('Underworld Breach')
            g0, p0 = self.cost_of(n)
            if self.solve(self.pool, bg + g0, bp + p0, reserve) is None and 'Dark Ritual' not in self.hand \
                    and 'Dark Ritual' not in self.gy:
                return False
            if not self.cast('Underworld Breach', reserve=reserve):
                return False
            if not self.has('Underworld Breach'):
                return True          # countered
            zone = 'breach'
        if zone == 'breach':
            if n not in self.gy or not self.breach_fuel(n):
                return False
            g, p = self.cost_of(n)
            self.gy.remove(n)              # on the stack; keep three cards back for its escape cost
            self.breach_need = 3
            try:
                paid = self.ritual_help(g, p, reserve)
            finally:
                self.breach_need = 0
            if not paid or len(self.gy) < 3:
                self.gy.append(n)
                return False
            g, p = 0, []
        elif zone == 'hand':
            g, p = self.cost_of(n)
        elif zone == 'fb':
            g, p = self.cost_of(n, d['fb'])
        else:  # kess flashback pays normal cost
            g, p = self.cost_of(n)
        tw = 0
        if ex == 'twincast':
            tg, tp = self.cost_of('Twincast')
            if self.solve(self.pool, g + tg, p + tp, reserve) is None and 'Dark Ritual' not in self.hand:
                return False
        if not self.ritual_help(g, p, reserve):
            return False
        if zone == 'hand':
            self.hand.remove(n)
        elif zone == 'breach':
            self.breach_exile(n)
            self.casts['Escaped: ' + n] += 1
        else:
            self.gy.remove(n)
            if zone == 'kess':
                self.kess_used = True
                self.casts['Kess flashback: ' + n] += 1
        self.casts[n] += 1
        self.A += d['salt']
        self.on_noncreature_cast()
        if ex == 'twincast' and 'Twincast' in self.hand:
            tg, tp = self.cost_of('Twincast')
            if self.ritual_help(tg, tp, reserve):
                self.hand.remove('Twincast'); self.gy.append('Twincast')
                self.casts['Twincast'] += 1; self.A += CARDS['Twincast']['salt']
                self.on_noncreature_cast()
                copies += 1
        if self.opp_counters(n):
            if zone in ('hand', 'breach'):
                self.gy.append(n)
            return True
        for _ in range(copies):
            self.do_wheel(d['wk'] if d['wk'] != 'timespiral' else 'shuffle7')
        self.resolve(n, 'gy' if zone in ('fb', 'kess') else 'hand_done')
        return True

    def evaluate(self, act, reserve=0):
        c = self.clone()
        before = sum(max(0, l) for l in self.opp_life)
        h0 = len(self.hand)
        try:
            ok = c.run_action(act, reserve)
        except Win:
            return dict(ok=True, lethal=True, dmg=before, gain=0, mana=len(self.pool) - len(c.pool))
        except Lose:
            return dict(ok=False)
        if not ok:
            return dict(ok=False)
        after = sum(max(0, l) for l in c.opp_life)
        return dict(ok=True, lethal=False, dmg=before - after, gain=len(c.hand) - h0,
                    mana=len(self.pool) - len(c.pool), selfdmg=self.life - c.life)

    # ---------------------------------------------------------- turn pieces
    def land_untapped(self, n):
        cols, rule, _ = LANDS[n]
        others = len(self.lands)
        types = ''.join(LANDS[L['n']][2] for L in self.lands)
        nb = sum(1 for L in self.lands if L['n'] in BASICS)
        if rule in ('u', 'lair'):
            return True
        if rule == 'tapped':
            return False
        if rule == 'fast':
            return others <= 2
        if rule.startswith('check:'):
            return any(t in types for t in rule[6:])
        if rule.startswith('reveal:'):
            want = rule[7:]
            return any(c in LANDS and c != n and any(t in LANDS[c][2] for t in want) for c in self.hand)
        if rule == 'basics2':
            return nb >= 2
        if rule in ('shock', 'fetch'):
            return True
        return True

    def play_land(self):
        lands = [c for c in self.hand if c in LANDS]
        if not lands:
            return
        need = False
        size = len(self.pool)
        for c in self.hand:
            if c in CARDS and CARDS[c]['role'] not in ('counter', 'removal', 'blank'):
                g, p = self.cost_of(c)
                if g + len(p) == size + 1:
                    need = True
        def score(n):
            un = self.land_untapped(n)
            cols = LANDS[n][0]
            missing = sum(1 for col in 'UBR' if not any(col in u[0] for u in self.pool))
            s = (len(cols) if cols != 'C' else 0) + 2 * sum(1 for col in 'UBR' if col in cols and not any(col in u[0] for u in self.pool))
            if un:
                s += 10 if need else 0
            else:
                s += 0 if need else 5
            if n == 'Mikokoro, Center of the Sea':
                s -= 1
            return s
        n = max(lands, key=score)
        self.hand.remove(n)
        un = self.land_untapped(n)
        rule = LANDS[n][1]
        if rule == 'shock':
            if self.round <= 8:
                self.lose_life(2)
            else:
                un = False
        if rule == 'fetch':
            self.lose_life(1)
        L = dict(n=n, entered=self.round)
        self.lands.append(L)
        if un:
            self.pool.append((self.land_colors(L), 'L'))
            self.land_units_total += 1

    def nek_ok(self, reserve):
        pol = self.P['nek_policy']
        g, p = self.cost_of(NEK)
        if pol == 'asap' or self.round >= 7:
            return True
        if pol == 'protected':
            if self.haste() or self.has('Ghyrson Starn, Kelermorph'):
                return True
            eq = [c for c in self.hand if c in ('Lightning Greaves', 'Swiftfoot Boots')]
            if eq and self.solve(self.pool, g + 2, p) is not None:
                return True
            for c in self.held(('counter',)):
                d = CARDS[c]
                if self.solve(self.pool, g + d['g'], p + d['pips']) is not None:
                    return True
            return self.mode == 'goldfish' and False
        if pol == 'wheel_in_hand':
            return any(c in CARDS and CARDS[c]['role'] == 'wheel' for c in self.hand) or \
                any(p_['n'] in ("Jace's Archivist", 'Magus of the Wheel') for p_ in self.perms)
        if pol == 'same_turn':
            for c in self.hand:
                if c in CARDS and CARDS[c]['role'] == 'wheel':
                    d = CARDS[c]
                    if self.solve(self.pool, g + d['g'], p + d['pips']) is not None:
                        return True
            return False
        if pol == 'turn5':
            return self.round >= 5
        return True

    def engine_prio(self, n):
        d = CARDS[n]
        t = self.threat(n)
        if n == 'Propaganda':
            t = 3 if self.mode != 'goldfish' else 0.5
        if n == 'Waste Not' and self.P.get('waste_prio'):
            t = self.P['waste_prio']
        if n == 'Nightscape Familiar':
            t = 3.5
        if n == 'Harmonic Prodigy':
            t = 6 if (self.has(NEK) or self.has('Kuja, Genome Sorcerer')) else 2
        if n == 'Forced Fruition':
            t = 8 if self.per_draw_est(0) >= 2 else 3
        selfhurt = ("Teferi's Puzzle Box", 'Phyrexian Tyranny', 'Spiteful Visions')
        if n in selfhurt:
            if self.life <= 12:
                return -1
            if n == "Teferi's Puzzle Box" and (self.has('Phyrexian Tyranny') or self.has('Spiteful Visions')):
                t = 1
            if n != "Teferi's Puzzle Box" and self.has("Teferi's Puzzle Box"):
                t = min(t, 2)
        return t - 0.3 * (d['g'] + len(d['pips']))

    def main_phase(self):
        self.play_land()
        for _ in range(40):
            if getattr(self, 'turn_over', False):
                break
            res = self.reserve()
            did = False
            # 1. mana rocks
            rocks = sorted([c for c in self.hand if c in CARDS and CARDS[c]['role'] == 'rock'],
                           key=lambda c: (c != 'Sol Ring', CARDS[c]['g']))
            for c in rocks:
                g, p = self.cost_of(c)
                if not self.can_pay(g, p):
                    continue
                # don't let a rock stop Nekusar this turn
                if NEK_castable(self) and c != 'Sol Ring':
                    gn, pn = self.cost_of(NEK)
                    sim = self.solve(self.pool, g, p)
                    sim = sim + [(m, 'A') for m in CARDS[c]['mana']]
                    if self.solve(sim, gn, pn) is None:
                        continue
                self.cast(c)
                did = True
                break
            if did:
                continue
            # 2. commander
            if not self.has(NEK) and self.nek_ok(res):
                g, p = self.cost_of(NEK)
                if self.can_pay(g, p) or ('Dark Ritual' in self.hand):
                    if self.cast(NEK, zone='cmd'):
                        continue
            # 3. equipment once there is something worth protecting
            if any(CARDS[p_['n']]['t'] == 'C' and self.threat(p_['n']) >= 5 for p_ in self.perms) or \
                    any(c in CARDS and CARDS[c]['role'] in ('engine',) and CARDS[c]['t'] == 'C' and CARDS[c]['threat'] >= 6 for c in self.hand):
                eqs = [c for c in self.hand if c in CARDS and CARDS[c]['role'] == 'equip']
                if eqs and sum(1 for p_ in self.perms if CARDS[p_['n']]['role'] == 'equip') < 2:
                    c = eqs[0]
                    g, p = self.cost_of(c)
                    if self.can_pay(g, p, res):
                        self.cast(c, reserve=res)
                        continue
            # 4. engines, best first
            engines = sorted({c for c in self.hand if c in CARDS and CARDS[c]['role'] == 'engine'},
                             key=lambda c: -self.engine_prio(c))
            for c in engines:
                if self.has(c):
                    continue
                if self.engine_prio(c) <= 0:
                    continue
                g, p = self.cost_of(c)
                if self.can_pay(g, p, res):
                    self.cast(c, reserve=res)
                    did = True
                    break
            if did:
                continue
            # 5. wheels (lethal or worth it)
            if self.try_wheels(res):
                continue
            # 6. interaction toward opponents
            if self.mode != 'goldfish':
                if self.use_removal(res):
                    continue
            break
        self.end_main(self.reserve())

    def try_wheels(self, res):
        acts = self.wheel_actions()
        if not acts:
            return False
        best, bestv, lethal = None, -1e9, None
        for a in acts:
            r = self.evaluate(a, 0)
            if not r['ok']:
                continue
            if r['lethal']:
                if lethal is None or r['mana'] < lethal[1]:
                    lethal = (a, r['mana'])
                continue
            # respect the counter reserve for non-lethal plays
            r2 = r if res == 0 else self.evaluate(a, res)
            if not r2['ok']:
                continue
            v = r['dmg'] + 0.4 * r['gain'] - 0.15 * r['mana'] - 0.5 * max(0, r.get('selfdmg', 0) - 6)
            if a[1]:  # combo pieces must add real damage
                plain = self.evaluate((a[0], ()), res)
                if plain['ok'] and r['dmg'] - plain['dmg'] < 6:
                    continue
            if v > bestv:
                best, bestv, bestr = a, v, r
        if lethal:
            self.run_action(lethal[0], 0)
            return True
        if best is None:
            return False
        castable_other = sum(1 for c in self.hand if c in CARDS and CARDS[c]['role'] in ('engine', 'rock', 'commander')
                             and self.can_pay(*self.cost_of(c)))
        if bestr['dmg'] >= self.P['wheel_min'] or (castable_other == 0 and len(self.hand) <= 2 and bestr['gain'] >= 3):
            if self.life - bestr.get('selfdmg', 0) <= 3:
                return False
            return self.run_action(best, res)
        return False

    def use_removal(self, res):
        L = self.living()
        if not L:
            return False
        pw = sum(self.opp_power[i] for i in L)
        mx = max(self.opp_power[i] for i in L)
        # board wipe when the table is big and our own board is small
        mine = sum(self.threat(p['n']) for p in self.perms if CARDS[p['n']]['t'] == 'C')
        if pw >= 18 or (self.life <= 15 and pw >= 10):
            if mine <= 6 or self.life <= 12:
                for c in self.held(('wipe',)):
                    g, p = self.cost_of(c)
                    if self.can_pay(g, p, res):
                        return self.cast(c, reserve=res)
        if mx >= 7 or (self.life <= 20 and mx >= 4):
            for c in [x for x in set(self.gy) if x in CARDS and CARDS[x]['role'] == 'removal']:
                g, p = self.cost_of(c)
                if self.kess_ok(c) and self.can_pay(g, p, res) and not self.held(('removal',)):
                    self.pay(g, p, res)
                    self.kess_take(c); self.casts[c] += 1; self.A += CARDS[c]['salt']
                    self.on_noncreature_cast()
                    self.kill_opp_threat()
                    return True
            for c in sorted(self.held(('removal', 'removal_weak')), key=lambda c: CARDS[c]['t'] == 'I'):
                g, p = self.cost_of(c)
                if self.can_pay(g, p, res):
                    if CARDS[c]['role'] == 'removal_weak':
                        if self.cast(c, reserve=res):
                            i = max(L, key=lambda j: self.opp_power[j])
                            self.opp_power[i] = max(0, self.opp_power[i] - 2)
                            return True
                        return False
                    return self.cast(c, reserve=res)
        return False

    def end_main(self, res):
        if any(L['n'] == 'Mikokoro, Center of the Sea' for L in self.lands) and len(self.pool) - res >= 3:
            if self.per_draw_est(0) >= 1 or self.has('Psychosis Crawler'):
                self.pool = self.pool[3:]
                self.casts['Mikokoro (activation)'] += 1
                for i in self.living():
                    self.opp_draw(i, 1, 0)
                self.draw_me(1)

    def end_step_me(self):
        if self.has('Underworld Breach'):
            self.remove_perm('Underworld Breach')
        if self.has('Fevered Visions'):
            self.draw_me(1)
        if self.has('Kuja, Genome Sorcerer') and not self.trance:
            self.tokens += 2 if self.has('Harmonic Prodigy') else 1
            if self.wizard_count() >= 4:
                self.trance = True
        if self.locusts:
            L = self.living()
            for k in range(self.locusts):
                if L:
                    self.hit(L[k % len(L)], 1, 'The Locust God')
        self.bloodchief_check()
        if not any(CARDS.get(p['n'], {}).get('nomax') for p in self.perms):
            ex = len(self.hand) - 7
            if ex > 0:
                self.hand.sort(key=lambda c: (c not in LANDS, -(CARDS[c]['g'] + len(CARDS[c]['pips'])) if c in CARDS else 0))
                self.gy += self.hand[:ex]
                self.hand = self.hand[ex:]
        self.open_mana = len(self.pool)

    def bloodchief_check(self):
        if self.has('Bloodchief Ascension') and any(x >= 2 for x in self.lost_turn):
            self.bloodchief += 1

    def my_turn(self):
        self.my_active = True
        self.lost_turn = [0, 0, 0]
        self.drawn_turn = [0, 0, 0]
        for p in self.perms:
            p['sick'] = False
        self.pool = [(self.land_colors(L), 'L') for L in self.lands]
        self.land_units_total = len(self.pool)
        for p in self.perms:
            m = CARDS[p['n']].get('mana')
            if m:
                self.pool += [(x, 'A') for x in m]
        self.first_draw_done = False
        self.turn_over = False
        self.miracle_ready = False
        self.kess_used = False
        # upkeep
        if self.has('Stormfist Crusader'):
            self.draw_me(1); self.lose_life(1)
            for i in self.living():
                self.opp_draw(i, 1, 1 if self.opp_lands[i] >= 4 else 0)
                self.hit(i, 1, 'Stormfist Crusader')
        if self.has('Scrawling Crawler'):
            self.draw_me(1)
        # draw step
        if self.has("Teferi's Puzzle Box"):
            n = len(self.hand)
            self.lib = self.hand + self.lib
            self.hand = []
            self.draw_me(n)
        n = 0 if (self.round == 1 and self.seat == 0) else 1
        if self.has(NEK):
            n += 2 if self.has('Harmonic Prodigy') else 1
        if self.has('Spiteful Visions'):
            n += 1
        if self.has('Kami of the Crescent Moon'):
            n += 1
        self.draw_me(n)
        if self.miracle_ready and 'Reforge the Soul' in self.hand:
            act = (('hand', 'Reforge the Soul'), ())
            # emulate miracle cost
            r = self.evaluate_miracle()
            if r and (r['lethal'] or r['dmg'] >= 0.6 * self.P['wheel_min'] or len(self.hand) <= 3):
                self.cast_miracle()
        self.main_phase()
        self.end_step_me()
        self.my_active = False

    def evaluate_miracle(self):
        c = self.clone()
        before = sum(max(0, l) for l in self.opp_life)
        try:
            ok = c.cast_miracle()
        except Win:
            return dict(lethal=True, dmg=before)
        except Lose:
            return None
        if not ok:
            return None
        return dict(lethal=False, dmg=before - sum(max(0, l) for l in c.opp_life))

    def cast_miracle(self):
        if not self.pay(1, ['R']):
            return False
        self.hand.remove('Reforge the Soul')
        self.casts['Reforge the Soul'] += 1
        self.casts['Reforge (miracle)'] += 1
        self.A += CARDS['Reforge the Soul']['salt']
        self.on_noncreature_cast()
        if self.opp_counters('Reforge the Soul'):
            self.gy.append('Reforge the Soul')
            return True
        self.do_wheel('discard7')
        self.gy.append('Reforge the Soul')
        return True

    # ---------------------------------------------------------- opponents
    def removal_on_me(self):
        r = self.rng.random()
        kind = 'C' if r < 0.55 else ('AE' if r < 0.70 else 'any')
        prot = self.protected()
        cands = []
        for p in self.perms:
            d = CARDS[p['n']]
            if p['n'] in prot:
                continue
            if kind == 'C' and d['t'] != 'C':
                continue
            if kind == 'AE' and d['t'] not in 'AE':
                continue
            cands.append(p['n'])
        if not cands:
            return
        tgt = max(cands, key=self.threat)
        if self.threat(tgt) < 2:
            return
        if CARDS[tgt].get('ward') and self.rng.random() < 0.5:
            return
        if self.threat(tgt) >= 5 and 'Deflecting Swat' in self.hand:
            free = self.has(NEK)
            if free or self.open_mana >= 3:
                if not free:
                    self.open_mana -= 3
                self.hand.remove('Deflecting Swat'); self.gy.append('Deflecting Swat')
                self.casts['Deflecting Swat'] += 1; self.A += CARDS['Deflecting Swat']['salt']
                self.saves['Deflecting Swat'] += 1
                return
        # respond with a counter if it's worth it and we left mana open
        if self.threat(tgt) >= 5:
            for c in self.held(('counter',)):
                d = CARDS[c]
                if self.open_mana >= d['g'] + len(d['pips']):
                    self.open_mana -= d['g'] + len(d['pips'])
                    self.hand.remove(c); self.gy.append(c); self.casts[c] += 1
                    self.A += d['salt']
                    self.saves[c] += 1
                    return
        self.removed[tgt] += 1
        self.remove_perm(tgt)

    def opp_turn(self, i):
        if self.opp_life[i] <= 0:
            return
        self.lost_turn = [0, 0, 0]
        self.drawn_turn = [0, 0, 0]
        self.opp_lands[i] = min(12, self.opp_lands[i] + (1 if self.rng.random() < 0.85 else 0))
        cap = self.opp_lands[i] // 3
        if self.has('Scrawling Crawler'):
            self.opp_draw(i, 1, cap)
        if self.has("Teferi's Puzzle Box"):
            h = self.opp_hand[i]; self.opp_hand[i] = 0
            self.opp_draw(i, h, cap)
        n = 0 if (self.round == 1 and self.opp_seat(i) == 0) else 1
        ex = n
        if self.has(NEK):
            n += 2 if self.has('Harmonic Prodigy') else 1
        if self.has('Spiteful Visions'):
            n += 1
        if self.has('Kami of the Crescent Moon'):
            n += 1
        self.opp_draw(i, n, cap, exempt=ex)
        if self.opp_life[i] <= 0:
            return
        # their main phase: land + spells
        h = self.opp_hand[i]
        if h > 0:
            self.opp_hand[i] -= 1
        h = self.opp_hand[i]
        spells = min(h, 1 + (h >= 5) + (h >= 8), max(1, self.opp_lands[i] // 2))
        if self.P.get('opp_hold'):
            spells = max(0, spells - self.P['opp_hold'])
        if self.has('Forced Fruition'):
            spells = min(spells, 1 if self.rng.random() < 0.6 else 0)
        for _ in range(spells):
            self.opp_hand[i] -= 1
            if self.rng.random() < 0.4:
                self.opp_to_gy(i, 1)
            if self.has('Forced Fruition'):
                self.opp_draw(i, 7, 0)
            if self.opp_life[i] <= 0:
                return
        # interaction
        if self.mode != 'goldfish' and self.round >= 2:
            pme = self.p_me()
            if self.rng.random() < self.P['p_removal'] and self.rng.random() < pme:
                self.removal_on_me()
            if self.round >= 4 and self.rng.random() < self.P['p_wipe'] * (0.5 + 0.5 * self.aggro_mult()):
                for c in [p['n'] for p in self.perms if CARDS[p['n']]['t'] == 'C']:
                    self.removed[c] += 1
                self.wipe_creatures()
                self.opp_power = [0, 0, 0]
            if self.round >= 3 and self.rng.random() < pme:
                d = int(self.opp_power[i] * 0.6)
                if self.has('Propaganda'):
                    d = d // 2
                self.lose_life(d)
            if self.round >= 2:
                self.opp_power[i] += self.rng.choice((0, 1, 1, 2, 2, 3))
        # end step
        if self.has('Fevered Visions'):
            self.opp_draw(i, 1, 0)
            if self.opp_hand[i] >= 4:
                self.hit(i, 2, 'Fevered Visions')
        self.bloodchief_check()
        ex = self.opp_hand[i] - 7
        if ex > 0:
            self.opp_discard(i, ex)

    def opp_seat(self, i):
        seats = [s for s in range(4) if s != self.seat]
        return seats[i]

    def hazard(self):
        if self.mode == 'goldfish' or self.round < self.P['hazard_start']:
            return
        k = len(self.living())
        p = min(0.35, 0.05 + 0.03 * (self.round - self.P['hazard_start'])) * k / 3
        if self.rng.random() < p:
            for c in self.held(('counter',)):
                d = CARDS[c]
                if self.open_mana >= d['g'] + len(d['pips']) and self.rng.random() < 0.6:
                    self.hand.remove(c); self.gy.append(c); self.saves[c] += 1
                    self.open_mana -= d['g'] + len(d['pips'])
                    return
            for c in self.held(('removal', 'rift')):
                d = CARDS[c]
                if d['t'] == 'I' and self.open_mana >= d['g'] + len(d['pips']) and self.rng.random() < 0.3:
                    self.hand.remove(c); self.gy.append(c); self.saves[c] += 1
                    self.open_mana -= d['g'] + len(d['pips'])
                    return
            raise Lose('opponent_won')

    def play(self):
        self.removed = Counter()
        self.saves = Counter()
        order = list(range(4))
        result = dict(win=False, turn=None, reason='timeout')
        try:
            for r in range(1, self.P['max_rounds'] + 1):
                self.round = r
                for s in order:
                    if s == self.seat:
                        self.my_turn()
                    else:
                        self.opp_turn([x for x in range(4) if x != self.seat].index(s))
                self.hazard()
        except Win:
            result = dict(win=True, turn=self.round, reason='win')
        except Lose as e:
            result = dict(win=False, turn=self.round, reason=str(e))
        result.update(opening=getattr(self, 'opening', None), nek_first=self.nek_first, nek_casts=self.nek_casts, dmg=dict(self.dmg),
                      seen=self.seen, casts=dict(self.casts), removed=dict(self.removed),
                      saves=dict(self.saves), A=self.A, life=self.life, seat=self.seat,
                      opp_life=list(self.opp_life))
        return result


def NEK_castable(g):
    if g.has(NEK):
        return False
    a, p = g.cost_of(NEK)
    return g.can_pay(a, p)


def run(deck, P, seeds):
    return [Game(deck, P, s).play() for s in seeds]


if __name__ == '__main__':
    import sys, time
    cmd, main, side = load_deck('deck.txt')
    deck = main
    t = time.time()
    P = dict(BASE)
    P['mode'] = sys.argv[1] if len(sys.argv) > 1 else 'goldfish'
    res = run(deck, P, range(200))
    w = [r for r in res if r['win']]
    print(P['mode'], 'win%', len(w) / len(res), 'avg turn', sum(r['turn'] for r in w) / max(1, len(w)),
          'time', time.time() - t)
    print(Counter(r['reason'] for r in res))

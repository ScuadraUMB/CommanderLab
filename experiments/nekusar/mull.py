import json, multiprocessing as mp
from collections import defaultdict
from runner import simulate, BASE, load_deck
from sim import CARDS, LANDS
cmd, deck, side = load_deck('deck.txt')
for c_, a_ in zip(['Phyrexian Tyranny', 'Kess, Dissident Mage', 'Psychosis Crawler', 'Twincast'],
                  ["Day's Undoing", 'Ob Nixilis, the Hate-Twisted', 'Swamp', 'Burning Inquiry']):
    deck[deck.index(c_)] = a_
ROCKS = {c for c in CARDS if CARDS[c]['role'] == 'rock'} | {'Dark Ritual'}
WHEELS = {c for c in CARDS if CARDS[c]['role'] == 'wheel'}
CHEAP_WHEEL = {c for c in WHEELS if CARDS[c]['g'] + len(CARDS[c]['pips']) <= 3}
ENGINE = {c for c in CARDS if CARDS[c]['role'] == 'engine' and CARDS[c]['threat'] >= 3 and c not in ('Propaganda',)}
CHEAP_ENGINE = {c for c in ENGINE if CARDS[c]['g'] + len(CARDS[c]['pips']) <= 3}
def feats(h):
    return dict(lands=sum(c in LANDS for c in h), rocks=sum(c in ROCKS for c in h), sol='Sol Ring' in h,
                cwheel=sum(c in CHEAP_WHEEL for c in h), wheel=sum(c in WHEELS for c in h),
                ceng=sum(c in CHEAP_ENGINE for c in h), eng=sum(c in ENGINE for c in h),
                colors=''.join(sorted({col for c in h if c in LANDS for col in LANDS[c][0] if col in 'UBR'})))
if __name__ == '__main__':
    pool = mp.Pool(2)
    out = {}
    for m in ['goldfish', 'archenemy']:
        P = dict(BASE); P['mode'] = m
        base = simulate(deck, P, 8000, pool=pool)      # normal mulligan rule: the bar to beat
        P['no_mull'] = True
        res = simulate(deck, P, 30000, start=100000, pool=pool)
        rows = []
        for r in res:
            f = feats(r['opening'])
            f.update(w7=int(r['win'] and r['turn'] <= 7), win=int(r['win']))
            rows.append(f)
        out[m] = dict(rows=rows, base_w7=sum(r['win'] and r['turn'] <= 7 for r in base) / len(base),
                      base_win=sum(r['win'] for r in base) / len(base))
        print(m, 'bar to beat (normal mulligans): T7', round(out[m]['base_w7'], 3), 'win', round(out[m]['base_win'], 3), flush=True)
    json.dump(out, open('mull.json', 'w'))

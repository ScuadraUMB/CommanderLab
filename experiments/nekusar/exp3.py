import json, time, multiprocessing as mp
from runner import *
from exp2 import metrics
if __name__ == '__main__':
    pool = mp.Pool(2)
    N = 4000
    out = {}
    def var(rm=None, add=None):
        d = list(MAIN)
        if rm:
            d[d.index(rm)] = add or 'BLANK'
        return d
    tests = {'BASE': var()}
    for c in ['Phyrexian Tyranny', 'Megrim', 'Kess, Dissident Mage', 'Propaganda', 'Sheoldred, the Apocalypse',
              'Psychosis Crawler', 'Waste Not', 'Thought Vessel', 'Sigil of Sleep', "Teferi's Puzzle Box",
              'Wheel and Deal', 'Scrawling Crawler']:
        tests['-' + c] = var(c)
    for sb in SIDE:
        tests['Tyranny->' + sb] = var('Phyrexian Tyranny', sb)
    tests['Tyranny->Swamp (37 lands)'] = var('Phyrexian Tyranny', 'Swamp')
    d = var('Phyrexian Tyranny', 'Ob Nixilis, the Hate-Twisted'); d[d.index('Kess, Dissident Mage')] = 'Incendiary Command'; d[d.index('Psychosis Crawler')] = 'Swamp'
    tests['Speed: Tyranny->Ob, Kess->Incendiary, Crawler->Swamp'] = d
    for name, deck in tests.items():
        r = {}
        for m in ['flat', 'archenemy', 'goldfish']:
            if m == 'flat' and name.startswith('Tyranny->'):
                continue
            P = dict(BASE); P['mode'] = m
            res = simulate(deck, P, N if m != 'goldfish' else 3000, pool=pool)
            mm = metrics(res); mm['reasons'] = dict(Counter(x['reason'] for x in res)); del mm['raw']
            r[m] = mm
        out[name] = r
        print(name, {m: (round(v['win'], 3), round(v['w6'], 3), round(v['w7'], 3), round(v['turn'], 2), v['reasons'].get('died', 0)) for m, v in r.items()}, flush=True)
    json.dump(out, open('exp3.json', 'w'))

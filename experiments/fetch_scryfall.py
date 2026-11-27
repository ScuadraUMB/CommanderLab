"""Fetch oracle data for every card in the decklists from Scryfall's collection endpoint
and keep a trimmed copy in data/cards.json (name, cost, types, text, P/T, keywords)."""
import json, os, sys, time, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT); os.chdir(ROOT)
from engine.core import load_deck

names = set()
for deck in ('yawgmoth', 'beorn'):
    cmd, main, secs = load_deck(f'decks/{deck}/deck.txt')
    for v in secs.values():
        names |= set(v)
names = sorted(names)
out = json.load(open('data/cards.json')) if os.path.exists('data/cards.json') else {}
todo = [n for n in names if n not in out]

def trim(c):
    keep = ('name', 'mana_cost', 'cmc', 'type_line', 'oracle_text', 'power', 'toughness', 'keywords',
            'colors', 'color_identity', 'loyalty', 'game_changer', 'released_at')
    d = {k: c[k] for k in keep if k in c}
    if 'card_faces' in c:
        d['card_faces'] = [{k: f[k] for k in keep if k in f} for f in c['card_faces']]
    return d

for i in range(0, len(todo), 75):
    chunk = todo[i:i + 75]
    ids = [{'name': n.split(' // ')[0]} for n in chunk]
    req = urllib.request.Request('https://api.scryfall.com/cards/collection',
                                 data=json.dumps({'identifiers': ids}).encode(),
                                 headers={'Content-Type': 'application/json', 'Accept': 'application/json',
                                          'User-Agent': 'CommanderLab/0.1'})
    r = json.load(urllib.request.urlopen(req, timeout=60))
    for c in r['data']:
        full = next((n for n in chunk if n.split(' // ')[0] == c['name'].split(' // ')[0]), c['name'])
        out[full] = trim(c)
    for nf in r.get('not_found', []):
        print('NOT FOUND', nf)
    time.sleep(0.2)
json.dump(out, open('data/cards.json', 'w'), indent=1, sort_keys=True)
print(len(out), 'cards')

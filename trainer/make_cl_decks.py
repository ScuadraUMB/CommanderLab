# Writes cl_decks.js: deck lists and card text for the shared-engine decks in the trainer.
import sys, json, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from engine.core import load_deck
db = json.load(open(os.path.join(os.path.dirname(__file__), '../data/cards.json')))
TOKENS = {
  'Treasure': 'Artifact token. {T}, Sacrifice this: Add one mana of any color.',
  'Zombie Token': '2/2 black Zombie creature token.', 'Eldrazi Spawn': '0/1 Eldrazi Spawn token. Sacrifice it: Add {C}.',
  'Eldrazi Scion': '1/1 Eldrazi Scion token. Sacrifice it: Add {C}.', 'Human Soldier Token': '1/1 white Human Soldier creature token.',
  'Insect Token': '1/1 black Insect creature token.', 'Pest Token': '1/1 black and green Pest token. When it dies, you gain 1 life.',
  'Rat Token': '1/1 black Rat creature token.', 'Snake Token': '1/1 black Snake creature token with deathtouch.',
  'Faerie Token': '1/1 black Faerie Rogue creature token with flying.', 'Thrull Token': '1/1 black Thrull creature token.',
  'Decayed Zombie Token': '2/2 black Zombie token with decayed (can\'t block; when it attacks, sacrifice it at end of combat).', 'Shapeshifter Token': '3/2 colorless Shapeshifter creature token with changeling.',
}
out = {}
for deck, f in [('yawgmoth', 'yawgmoth/deck.txt'), ('yawgmoth_swaps', 'yawgmoth/deck_swaps.txt')]:
    cmd, main, _ = load_deck(os.path.join(os.path.dirname(__file__), f'../decks/{f}'))
    text = dict(TOKENS)
    for n in sorted(set(main + [cmd])):
        c = db.get(n) or db.get(n.split(' // ')[0])
        if not c: continue
        t = c.get('oracle_text') or ' // '.join(f.get('oracle_text', '') for f in c.get('card_faces', []))
        text[n] = (c.get('type_line', '') + '\n' + t).strip()
    out[deck] = {'cmd': cmd, 'main': main, 'text': text}
open(os.path.join(os.path.dirname(__file__), 'cl_decks.js'), 'w').write(
    'const CL_DECKS = ' + json.dumps(out) + ';\nif (typeof module !== "undefined") module.exports = CL_DECKS;\n')
print({k: (len(v['main']), len(v['text'])) for k, v in out.items()})

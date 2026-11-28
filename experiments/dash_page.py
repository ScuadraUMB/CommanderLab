"""Write dashboard/<deck>/index.html for the shared-engine decks (layout of the Nekusar dashboard)."""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DECKS = {
 'yawgmoth': dict(
   title='Yawgmoth, Thran Physician: 4,000-game simulation', cmd='Yawgmoth',
   lede_tail='Most wins come from drain triggers over many turns. The infinite loops work, but with three undying creatures and no tutors they rarely come together, so another player often wins first.',
   recs=[
    ('It is too slow for its table.', 'It only wins by turn 10 in about half its goldfish games, and most archenemy losses are another player winning first. Real Yawgmoth wins average about turn 7.'),
    ('The core is cheap, recurring fodder and drain on every death.', "Bastion, Geralf's Messenger, Bloodghast, Ayara, Bitterblossom, Ophiomancer and Blight Mound are each worth about 2 to 3 win points."),
    ('The top end does little.', 'Maha, Massacre Wurm, Liliana and Kokusho score about zero or below, and Maha, Liliana and Massacre Wurm cost turn-7 kills.'),
    ('Grave Pact and Dictate of Erebos come out negative.', 'They cost mana and do nothing in goldfish, and with interaction their high salt and threat draw removal. Their salt here is a placeholder, so check this once real scores are in.'),
    ('Add combo density, not more fodder.', 'Mikaeus, the Unhallowed, Sightless Ghoul and Treacherous Pit-Dweller each make more three-card loops with Yawgmoth, Pawn of Ulamog and your drain cards, which Bracket 3 allows at any turn.'),
    ('Cast Yawgmoth as soon as you can.', 'Win rate barely depends on the turn he lands, and he is removed often, so getting him down early costs little.'),
   ]),
 'beorn': dict(
   title='Beorn the Fierce: 4,000-game simulation', cmd='Beorn',
   lede_tail='Combat decides it: Beorn, Lumra and Gigantic Big Bear deal most of the damage, and Unnatural Growth, Craterhoof and Stampede make the fast kills.',
   recs=[
    ("It is at Nekusar's level.", 'Its archenemy and flat win rates are close to what Nekusar scored on the old engine.'),
    ('No single card carries it.', 'The deck is redundant: the most valuable card, Unnatural Growth, is worth about 2.5 win points, and most cards are within about 1.'),
    ('Speed comes from the finishers and ramp.', 'Craterhoof, Unnatural Growth, The Earth King, Sol Ring and Overwhelming Stampede add the most turn-7 kills.'),
    ('Natural Order breaks your no-tutor-Game-Changers rule.', "It is the only Game Changer in the 99. Green Sun's Zenith, already in the list, is the non-Game Changer alternative."),
    ('Weakest slots:', "Elemental Bond, Owlbear, Savage Punch, Blinding Fog, Garruk's Uprising and Return of the Wildspeaker score about zero. Krosan Grip and Force of Vigor score zero only because opponents' artifacts and enchantments aren't modelled."),
    ('Earlier Beorn wins more.', 'Games where Beorn lands on turn 3 or 4 win noticeably more often than ones where he lands on turn 6.'),
   ]),
}

TEMPLATE = open(os.path.join(ROOT, 'experiments', 'dash_template.html')).read()

for deck, d in DECKS.items():
    recs = '\n'.join(f'      <li><b>{a}</b> {b}</li>' for a, b in d['recs'])
    html = (TEMPLATE.replace('%%TITLE%%', d['title']).replace('%%CMD%%', d['cmd'])
            .replace('%%LEDE_TAIL%%', d['lede_tail']).replace('%%RECS%%', recs))
    open(os.path.join(ROOT, 'dashboard', deck, 'index.html'), 'w').write(html)
    print(deck, len(html))

"""Rank cards from an exp2 card-value run. Paired differences on the same seeds.
Usage: python3 experiments/card_value_table.py yawgmoth [markdown]"""
import json, math, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def table(deck):
    d = json.load(open(os.path.join(ROOT, 'results', deck, 'exp2.json')))
    B = d['BASE']
    rows = []
    for k, v in d.items():
        if k == 'BASE':
            continue
        def paired(key, f):
            x = [f(a) - f(b) for a, b in zip(v[key]['raw'], B[key]['raw'])]
            m = sum(x) / len(x)
            s = math.sqrt(sum((y - m) ** 2 for y in x) / (len(x) - 1) / len(x))
            return m, s
        gm, gs = paired('g', lambda r: r[1] if r[0] else 17)
        am, As = paired('a', lambda r: r[0])
        rows.append(dict(card=k[1:], g=gm, gse=gs, a=100 * am, ase=100 * As))
    rows.sort(key=lambda r: (r['a'], -r['g']))
    return B, rows


if __name__ == '__main__':
    deck = sys.argv[1]
    B, rows = table(deck)
    md = len(sys.argv) > 2
    if md:
        print('| Card | Archenemy wins without it | Goldfish turns slower without it |')
        print('|---|---|---|')
        for r in rows:
            print(f"| {r['card']} | {r['a']:+.1f} ± {r['ase']:.1f} | {r['g']:+.2f} ± {r['gse']:.2f} |")
    else:
        for r in rows:
            print(f"{r['card']:44s} arch {r['a']:+6.2f} ±{r['ase']:.2f}   goldfish {r['g']:+.3f} ±{r['gse']:.3f}")
    print('BASE goldfish turn (loss=17)', round(B['g']['turn'], 3), 'archenemy win', B['a']['win'])

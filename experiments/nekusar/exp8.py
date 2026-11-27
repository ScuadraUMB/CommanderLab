import json, math, statistics, multiprocessing as mp
from runner import *
from exp4 import res_metrics, run_deck
CUTS4 = ['Phyrexian Tyranny', 'Kess, Dissident Mage', 'Psychosis Crawler', 'Twincast']
CANDS = ["Day's Undoing", 'Ob Nixilis, the Hate-Twisted', 'Molten Psyche', 'Vision Skeins', 'Burning Inquiry',
         'Kami of the Crescent Moon', 'Swamp', 'Incendiary Command', 'Mind Stone', 'Deflecting Swat']
def pd(x, y, t):
    dd = [int(a[0] and a[1] <= t) - int(c[0] and c[1] <= t) for a, c in zip(x, y)]
    return sum(dd) / len(dd) * 100, statistics.pstdev(dd) / math.sqrt(len(dd)) * 100
if __name__ == '__main__':
    pool = mp.Pool(2)
    stripped = list(MAIN)
    for c in CUTS4:
        stripped[stripped.index(c)] = 'BLANK'
    slot = stripped.index('BLANK')
    base = run_deck(stripped, pool, 4000, 4000)
    rows = []
    for c in CANDS:
        d = list(stripped); d[slot] = c
        r = run_deck(d, pool, 4000, 4000)
        rows.append((c, pd(r['g']['raw'], base['g']['raw'], 7), pd(r['a']['raw'], base['a']['raw'], 99), pd(r['a']['raw'], base['a']['raw'], 7)))
        print(c, flush=True)
    # Khorvath vs Incendiary in Khorvath's slot (same stripped frame)
    kh = stripped.index("Khorvath's Fury")
    for nm in ['Incendiary Command', 'BLANK']:
        d = list(stripped); d[kh] = nm
        r = run_deck(d, pool, 4000, 4000)
        # positive = Khorvath better than nm
        rows.append((f"Khorvath's Fury vs {nm if nm != 'BLANK' else 'blank'}", pd(base['g']['raw'], r['g']['raw'], 7), pd(base['a']['raw'], r['a']['raw'], 99), pd(base['a']['raw'], r['a']['raw'], 7)))
    print(f"\n{'card (vs blank slot)':44s} {'GF T7':>13} {'AE win':>13} {'AE T7':>13}")
    for c, g7, aw, a7 in rows:
        print(f"{c:44s} {g7[0]:+6.2f}±{g7[1]:.2f} {aw[0]:+6.2f}±{aw[1]:.2f} {a7[0]:+6.2f}±{a7[1]:.2f}")
    json.dump(rows, open('exp8.json', 'w'))

import json, math, os
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
D = json.load(open(os.path.join(ROOT, 'results/nekusar/breach_partial.json')))
def paired(a, b, f):
    x = [f(p) - f(q) for p, q in zip(a, b)]; n = len(x); m = sum(x) / n
    return m, math.sqrt(sum((y - m) ** 2 for y in x) / (n - 1) / n)
names = sorted({k.split('|')[0] for k in D}, key=lambda s: (s != 'current', s))
base = {m: D[f'current|{m}'] for m in ('archenemy', 'goldfish')}
print(f"{'deck':36s} {'arch win':>9s} {'Δ pts':>11s} {'GF turn':>8s} {'Δ turns':>12s} {'GF≤T6':>6s} {'≤T7':>6s} {'Breach cast/game (A,G)':>22s}")
for n in names:
    a, g = D[f'{n}|archenemy'], D[f'{n}|goldfish']
    da = paired(a, base['archenemy'], lambda r: 100 * r[0]); dg = paired(g, base['goldfish'], lambda r: r[1])
    t6 = sum(1 for r in g if r[0] and r[1] <= 6) / len(g); t7 = sum(1 for r in g if r[0] and r[1] <= 7) / len(g)
    bc = (sum(r[2] > 0 for r in a) / len(a), sum(r[2] > 0 for r in g) / len(g))
    print(f"{n:36s} {100*sum(r[0] for r in a)/len(a):8.1f}% {da[0]:+5.1f}±{da[1]:.1f} {sum(r[1] for r in g)/len(g):8.2f} {dg[0]:+6.2f}±{dg[1]:.2f} {100*t6:5.1f}% {100*t7:5.1f}%   {100*bc[0]:5.1f}% {100*bc[1]:5.1f}%")

"""Swingi i strefy POI z cen 4H (bez OI): poziomy z przeszłości względem świecy zdarzenia."""
import math
D = 86400000
def round_dist(p):
    """względna odległość ceny od najbliższej 'okrągłej' liczby (1, 2, 2.5, 5 × 10^k)"""
    k = math.floor(math.log10(p)); best = 9
    for kk in (k - 1, k, k + 1):
        for m in (1, 2, 2.5, 5):
            lv = m * 10 ** kk; best = min(best, abs(lv / p - 1))
    return best
def fractals(bars, i, side, lo, w=3):
    """potwierdzone swingi (szczyty gdy side=+1, dołki gdy side=-1) o indeksach w [lo, i-1-w]"""
    out = []
    for j in range(max(w, lo), i - w):          # j+w <= i-1 -> potwierdzony przed świecą zdarzenia
        v = bars[j][2] if side > 0 else bars[j][3]
        nb = [bars[x][2] if side > 0 else bars[x][3] for x in range(j - w, j + w + 1) if x != j]
        if (side > 0 and v > max(nb)) or (side < 0 and v < min(nb)): out.append(v)
    return out
def feats(bars, e, tol=0.02, look=180):
    """side=+1: pompa (poziomy to szczyty), side=-1: zrzut (poziomy to dołki)"""
    i, side = e['i'], e['dir']
    t, o, h, l, c = bars[i]; ext = h if side > 0 else l          # skrajna cena świecy zdarzenia
    lo = max(0, i - look); f = {}
    sw = fractals(bars, i, side, lo)
    pick = (max if side > 0 else min)
    L = pick(sw) if sw else None
    f['sw'] = L
    rng = lambda n: pick((bars[x][2] if side > 0 else bars[x][3]) for x in range(max(0, i - n), i))
    lv = {'sw': L, 'r7': rng(42), 'r30': rng(180)}
    ds = (t // D) * D
    pd = [(bars[x][2] if side > 0 else bars[x][3]) for x in range(max(0, i - 12), i) if ds - D <= bars[x][0] < ds]
    lv['pd'] = pick(pd) if pd else None
    near = {k: (v is not None and abs(v / ext - 1) <= tol) for k, v in lv.items()}
    near['rd'] = round_dist(ext) <= tol
    f['near'] = near; f['poi_n'] = sum(near.values())
    if L is None: f['pos'] = 'none'
    else:
        beyond = (c > L * (1 + tol)) if side > 0 else (c < L * (1 - tol))
        reached = (h > L * (1 - tol)) if side > 0 else (l < L * (1 + tol))
        f['pos'] = 'brk' if beyond else ('sweep' if reached else 'under')
    return f

"""Chance of a low in each part of the Mediterranean, day by day, from the members of GEFS, ECMWF ENS and AIFS ENS (used by tools/synop_mv.py).

A low = a minimum of the smoothed sea-level pressure, at least 3 hPa deeper than its surroundings (ring 4-6 degrees around). A member counts for a
zone and a day when it has a low there at any step of that day. Every system weighs the same. No position is promised: beyond a week the position of a
single low is wrong by more than 300 km four times out of five (docs/studio-segnali.md), the share of the members is what can still be said.
  python tools/lows.py test"""
import sys
import numpy as np
from scipy import ndimage
ZONES = [('genova', 'Golfo di Genova', 42.8, 45.3, 7, 11.2), ('adriatico', 'Adriatico', 40.8, 46, 12.4, 19), ('tirreno', 'Tirreno', 38, 42.8, 9.6, 15.6), ('ionio', 'Ionio', 34.5, 40.8, 15.6, 21), ('baleari', 'Baleari e Sardegna', 37, 43.5, -1, 9.6),
         ('africa', 'Nord Africa', 30, 38, -6, 15.6), ('egeo', 'Grecia ed Egeo', 34.5, 41.5, 21, 29)]       # the first box that contains the low wins
DEEP = 3.0; SPAN = (28, 50, -12, 36)
def zone(la, lo): return next((k for k, _, a, b, c, d in ZONES if a <= la <= b and c <= lo <= d), None)
class Finder:
    """the lows of a field on a regular grid (any step up to 2 degrees)"""
    def __init__(s, LAT, LON):
        s.i = np.where((LAT >= SPAN[0]) & (LAT <= SPAN[1]))[0]; s.j = np.where((LON >= SPAN[2]) & (LON <= SPAN[3]))[0]; s.la, s.lo = LAT[s.i], LON[s.j]; d = abs(LAT[1] - LAT[0]); s.k = max(1, int(round(1 / d))); s.sg = .7 / d if d < 1 else 0
        s.a, s.b = s.la[::s.k], s.lo[::s.k]; g = abs(s.a[1] - s.a[0]); n = int(6 / g) + 1; s.w = max(1, int(round(2 / g))); s.rings = {}
        for x in s.a: c = np.cos(np.radians(x)); s.rings[x] = np.array([(p, q) for p in range(-n, n + 1) for q in range(-2 * n, 2 * n + 1) if 4 <= np.hypot(p * g, q * g * c) <= 6])
    def __call__(s, F):
        F = F[np.ix_(s.i, s.j)].astype(float)
        if np.isfinite(F).mean() < .9: return None
        F = np.where(np.isfinite(F), F, np.nanmean(F)); F = (ndimage.gaussian_filter(F, s.sg) if s.sg else F)[::s.k, ::s.k]; m = F == ndimage.minimum_filter(F, 2 * s.w + 1, mode='nearest'); out = []
        for i, j in zip(*np.where(m)):
            if i in (0, F.shape[0] - 1) or j in (0, F.shape[1] - 1): continue
            r = s.rings[s.a[i]] + (i, j); ok = (r[:, 0] >= 0) & (r[:, 0] < F.shape[0]) & (r[:, 1] >= 0) & (r[:, 1] < F.shape[1]); d = float(F[r[ok, 0], r[ok, 1]].mean() - F[i, j]); z = zone(s.a[i], s.b[j])
            if d >= DEEP and z: out.append((z, round(float(s.a[i]), 1), round(float(s.b[j]), 1), round(float(F[i, j]), 1), round(d, 1)))
        return out
class Lows:
    def __init__(s, LAT, LON): s.f = Finder(LAT, LON); s.seen = {}; s.hit = {}; s.steps = {}
    def add(s, ids, sys_, fields, day):
        """one step: ids and systems of the members, their pressure fields, the date it is valid for"""
        s.steps[day] = s.steps.get(day, 0) + 1
        for n, y, F in zip(ids, sys_, fields):
            L = s.f(F)
            if L is None: continue
            s.seen.setdefault((day, y), set()).add(n)
            for z, la, lo, p, d in L:
                h = s.hit.setdefault((day, y, z), {}); q = h.get(n)
                if q is None or p < q[2]: h[n] = (la, lo, p)
    def result(s, full=4):
        """{'days', 'z' [[key, name]], 'p' [day][zone] %, 'sys' {system: [day][zone] %}, 'c' [day][zone] [lat, lon, hPa] median or None}; the days with all their steps only"""
        D = sorted(d for d, n in s.steps.items() if n >= full); S = sorted({y for _, y in s.seen}); pc = {y: [[round(100 * len(s.hit.get((d, y, z[0]), {})) / max(len(s.seen.get((d, y), ())), 1)) if s.seen.get((d, y)) else None for z in ZONES] for d in D] for y in S}; P, C = [], []
        for i, d in enumerate(D):
            v = [[pc[y][i][k] for y in S if pc[y][i][k] is not None] for k in range(len(ZONES))]; P.append([round(sum(x) / len(x)) if x else None for x in v]); row = []
            for z in ZONES: q = [x for y in S for x in s.hit.get((d, y, z[0]), {}).values()]; row.append([round(float(np.median([x[t] for x in q])), 1) for t in range(3)] if len(q) >= 5 else None)
            C.append(row)
        return {'days': D, 'z': [[z[0], z[1]] for z in ZONES], 'p': P, 'sys': pc, 'c': C}
def test():
    ok = [0, 0]
    def chk(c, n): ok[0] += bool(c); ok[1] += 1; print('ok ' if c else 'NO ', n)
    for g in (.25, 1.0, 2.0):
        LAT, LON = np.arange(20, 72.001, g), np.arange(-35, 45.001, g); y, x = np.meshgrid(LAT, LON, indexing='ij'); low = lambda a, o, h: 1016 - h * np.exp(-((y - a) ** 2 + ((x - o) * np.cos(np.radians(a))) ** 2) / (2 * 2.2 ** 2)); f = Finder(LAT, LON)
        L = f(low(44, 9, 12)); chk(L and len(L) == 1 and L[0][0] == 'genova', f'grid {g}: Genoa low'); chk(f(low(38, 18, 12))[0][0] == 'ionio', f'grid {g}: Ionian low'); chk(not f(low(44, 9, 2)), f'grid {g}: a weak one does not count'); chk(not f(1016 + .1 * (y - 40) + .05 * x), f'grid {g}: no low on a slope')
    Z = Lows(LAT, LON)
    for s in range(4): Z.add(['a%d' % i for i in range(10)] + ['b%d' % i for i in range(10)], ['ens'] * 10 + ['gefs'] * 10, [low(44, 9, 12) if i < 5 and s == 1 else low(60, 30, 5) for i in range(10)] + [low(60, 30, 5)] * 10, '2026-12-26')
    Z.add(['a0'], ['ens'], [low(44, 9, 12)], '2026-12-27'); R = Z.result(); chk(R['days'] == ['2026-12-26'] and R['p'][0][0] == 25 and R['sys']['ens'][0][0] == 50 and R['sys']['gefs'][0][0] == 0, 'half of one system out of two = 25 %, the day without all its steps is left out'); print(ok[0], 'su', ok[1]); return ok[0] == ok[1]
if __name__ == '__main__': sys.exit(0 if test() else 1)

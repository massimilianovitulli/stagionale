"""Where the models put the lows and the air masses, against the analysis: the errors that could be corrected.

  python tools/hind_lows.py <folder of the hindcast files> <out.json>      python tools/hind_lows.py test

Lows: minima of the 850 hPa height at least 30 m deeper than their surroundings (ring 5-8 degrees around), in the Mediterranean box, October-April.
  Each low of the analysis is paired with the nearest one of the forecast within 900 km (one to one). By lead day: share found, median distance,
  mean shift east and north (the systematic part), depth error, false lows. Then the same after removing the shift learned on the OTHER winters.
Air masses: the shift (km east, km north) of the forecast 850 hPa temperature that best matches the analysis over Europe, by lead day."""
import os, sys, glob, json, datetime as dt
import numpy as np
LAT = np.arange(25, 72.001, 1.0); LON = np.arange(-40, 45.001, 1.0); G0 = 9.80665; KM = 111.2
BOX = (30, 47, -4, 36); MAXKM = 900; DEEP = 30; MONTHS = (10, 11, 12, 1, 2, 3, 4)
def fix(Z, lim=5000): m = np.nanmean(Z, axis=(-2, -1), keepdims=True); return np.where(m > lim, Z / G0, Z)
def smooth(F):
    P = np.pad(F, 1, mode='edge'); return (P[:-2, 1:-1] + P[2:, 1:-1] + P[1:-1, :-2] + P[1:-1, 2:] + 4 * F) / 8
def ring(la, r0=5, r1=8):
    c = np.cos(np.radians(la)); return [(i, j) for i in range(-r1, r1 + 1) for j in range(-int(r1 / c) - 1, int(r1 / c) + 2) if r0 <= np.hypot(i, j * c) <= r1]
RING = {int(a): np.array(ring(a)) for a in LAT}
def lows(F):
    """(lat, lon, depth m) of the minima, position refined below the degree with a parabola"""
    F = smooth(F); out = []; I = np.where((LAT >= BOX[0]) & (LAT <= BOX[1]))[0]; J = np.where((LON >= BOX[2]) & (LON <= BOX[3]))[0]
    C = F[np.ix_(I, J)]; m = np.ones(C.shape, bool)
    for a in range(-2, 3):
        for b in range(-2, 3):
            if a or b: m &= C <= F[np.ix_(I + a, J + b)]
    for i0, j0 in zip(*np.where(m)):
        i, j = I[i0], J[j0]; r = RING[int(LAT[i])] + (i, j); ok = (r[:, 0] >= 0) & (r[:, 0] < len(LAT)) & (r[:, 1] >= 0) & (r[:, 1] < len(LON)); d = float(np.mean(F[r[ok, 0], r[ok, 1]]) - F[i, j])
        if d < DEEP: continue
        q = lambda a, b, c: float(np.clip((a - c) / (2 * (a - 2 * b + c)), -.5, .5)) if a - 2 * b + c > 1e-6 else 0.0
        out.append((LAT[i] + q(F[i - 1, j], F[i, j], F[i + 1, j]), LON[j] + q(F[i, j - 1], F[i, j], F[i, j + 1]), d))
    return out
def dkm(a, b): return ((b[1] - a[1]) * KM * np.cos(np.radians((a[0] + b[0]) / 2)), (b[0] - a[0]) * KM)       # east, north: from a to b
def match(obs, fc):
    P = sorted((float(np.hypot(*dkm(o, f))), i, j) for i, o in enumerate(obs) for j, f in enumerate(fc)); uo, uf, out = set(), set(), []
    for d, i, j in P:
        if d > MAXKM or i in uo or j in uf: continue
        uo.add(i); uf.add(j); out.append((i, j, d))
    return out
EU = ((LAT >= 34) & (LAT <= 62), (LON >= -14) & (LON <= 34)); SH = 6
def airshift(f, o, w=None):
    """whole-degree shift (dlat, dlon) that lines the forecast up with the analysis, refined with a parabola; km that the forecast air is displaced east and north"""
    I, J = np.where(EU[0])[0], np.where(EU[1])[0]; O = o[np.ix_(I, J)]; W = np.cos(np.radians(LAT[I]))[:, None]; O = O - (O * W).sum() / (W.sum() * len(J)); E = np.full((2 * SH + 1, 2 * SH + 1), np.nan)
    for a in range(-SH, SH + 1):
        for b in range(-SH, SH + 1): X = f[np.ix_(I + a, J + b)]; X = X - (X * W).sum() / (W.sum() * len(J)); E[a + SH, b + SH] = ((X - O) ** 2 * W).sum()
    a, b = np.unravel_index(E.argmin(), E.shape); q = lambda x, y, z: float(np.clip((x - z) / (2 * (x - 2 * y + z)), -.5, .5)) if x - 2 * y + z > 1e-9 else 0.0
    da = a - SH + (q(E[a - 1, b], E[a, b], E[a + 1, b]) if 0 < a < 2 * SH else 0); db = b - SH + (q(E[a, b - 1], E[a, b], E[a, b + 1]) if 0 < b < 2 * SH else 0)
    return db * KM * np.cos(np.radians(48)), da * KM, float(1 - E.min() / E[SH, SH])
def truth(D):
    T = {}
    for f in sorted(glob.glob(os.path.join(D, 'ana_*.npz'))):
        z = np.load(f); A = z['a'].astype(np.float32)
        for i, d in enumerate(z['days']):
            t = dt.datetime.fromisoformat(str(d))
            if t.month not in MONTHS: continue
            for h in (0, 1):
                if np.isfinite(A[i, h, 1]).mean() > .99: T[t + dt.timedelta(hours=12 * h)] = (fix(A[i, h, 1]), A[i, h, 2])
    return T
def winter(t): return t.year + (t.month >= 7)
def study(D, models=('ifs', 'aifs', 'gefs'), days=(1, 2, 3, 4, 5, 6, 7, 8, 10, 12, 15)):
    T = truth(D); L0 = {t: lows(v[0]) for t, v in T.items()}; out = {'analyses': len(T), 'lows_per_analysis': round(float(np.mean([len(v) for v in L0.values()])), 2), 'rows': []}; base = {}
    # the honest yardstick beyond a week: a low 'found' by chance, pairing the analysis with the one of the same date in another year
    K = sorted(T); ch = [0, 0, []]
    for t in K[::3]:
        for y in (-1, 1):
            try: u = t.replace(year=t.year + y)
            except ValueError: continue
            if u in L0: m = match(L0[t], L0[u]); ch[0] += len(m); ch[1] += len(L0[t]); ch[2] += [q[2] for q in m]
    out['chance'] = {'found': round(ch[0] / max(ch[1], 1), 3), 'median_km': round(float(np.median(ch[2])), 0) if ch[2] else None, 'found_300': round(sum(x <= 300 for x in ch[2]) / max(ch[1], 1), 3)}
    for m in models:
        rec = {d: [] for d in days}; air = {d: [] for d in days}
        for f in sorted(glob.glob(os.path.join(D, m + '_*.npz'))):
            if int(f[-6:-4]) not in MONTHS + (9,): continue
            z = np.load(f); st = z['steps'].tolist(); F = z['f']
            for i, d0 in enumerate(z['inits']):
                t0 = dt.datetime.fromisoformat(str(d0))
                for d in days:
                    if d * 24 not in st: continue
                    t = t0 + dt.timedelta(days=d); k = st.index(d * 24)
                    if t not in T or not np.isfinite(F[i, k, 1]).mean() > .99: continue
                    a = fix(F[i, k, 1].astype(np.float32)); rec[d].append((winter(t), L0[t], lows(a)))
                    if np.isfinite(F[i, k, 2]).mean() > .99: air[d].append((winter(t),) + airshift(F[i, k, 2].astype(np.float32), T[t][1]))
        for d in days:
            if len(rec[d]) < 40: continue
            prs = [(w, dkm(o[i], f[j]), o[i][2], f[j][2]) for w, o, f in rec[d] for i, j, _ in match(o, f)]; no = sum(len(o) for _, o, _ in rec[d]); nf = sum(len(f) for *_, f in rec[d]); w = np.array([p[0] for p in prs]); V = np.array([p[1] for p in prs]).reshape(-1, 2); dep = np.array([p[3] - p[2] for p in prs]); km = np.hypot(*V.T)
            C = V.copy()
            for q in set(w): C[w == q] -= V[w != q].mean(0) if (w != q).sum() > 20 else 0
            A = np.array([x[1:] for x in air[d]]); se = V.std(0) / np.sqrt(max(len(V), 1))
            out['rows'].append({'m': m, 'd': d, 'n': len(rec[d]), 'lows': no, 'found': round(len(prs) / max(no, 1), 3), 'found_300': round(float((km <= 300).sum()) / max(no, 1), 3), 'false': round(1 - len(prs) / max(nf, 1), 3), 'median_km': round(float(np.median(km)), 0), 'shift': np.round(V.mean(0), 0).tolist(), 'shift_se': np.round(se, 0).tolist(),
                                'median_km_corr': round(float(np.median(np.hypot(*C.T))), 0), 'number_ratio': round(nf / max(no, 1), 2), 'depth': round(float(dep.mean()), 1), 'air_km': round(float(np.median(np.hypot(A[:, 0], A[:, 1]))), 0) if len(A) else None, 'air_shift': np.round(A[:, :2].mean(0), 0).tolist() if len(A) else None, 'air_se': np.round(A[:, :2].std(0) / np.sqrt(len(A)), 0).tolist() if len(A) else None})
        print(m, 'fatto', flush=True)
    return out
def test():
    ok = [0, 0]
    def chk(c, n): ok[0] += bool(c); ok[1] += 1; print('ok ' if c else 'NO ', n)
    y, x = np.meshgrid(LAT, LON, indexing='ij'); g = lambda a, o, h: -h * np.exp(-(((y - a) * KM) ** 2 + ((x - o) * KM * np.cos(np.radians(a))) ** 2) / (2 * 300 ** 2)); base = 1500 - 3 * (y - 45)
    L = lows(base + g(44.3, 9.4, 120)); chk(len(L) == 1 and abs(L[0][0] - 44.3) < .35 and abs(L[0][1] - 9.4) < .35, 'a low is found where it was put'); chk(not lows(base + g(44, 9, 15)), 'a weak one is not a low')
    M = match(L, lows(base + g(44.3, 12.4, 120))); chk(len(M) == 1 and abs(M[0][2] - 239) < 40, 'distance of a shifted low'); chk(dkm((44, 9), (44, 12))[0] > 0 and dkm((44, 9), (46, 9))[1] > 0, 'signs: east and north positive')
    f = lambda s: 5 * np.sin((x - s) / 6) + 4 * np.cos(y / 5); s = airshift(f(2.0), f(0.0)); chk(abs(s[0] - 2 * KM * np.cos(np.radians(48))) < 25 and abs(s[1]) < 25, 'air mass moved two degrees east'); print(ok[0], 'su', ok[1]); return ok[0] == ok[1]
if __name__ == '__main__':
    if sys.argv[1:] == ['test']: sys.exit(0 if test() else 1)
    json.dump(study(sys.argv[1]), open(sys.argv[2], 'w'))

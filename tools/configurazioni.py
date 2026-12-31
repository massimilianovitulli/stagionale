"""How the models do on the typical weather patterns of the Euro-Atlantic area: for each one a plain rule finds it in what really happened (mean of the analyses of ECMWF and GFS) and in the forecasts,
and counts seen, missed and invented, how far, how strong, how long. Reads the files of tools/cubo.py (wide map, 2 degrees; cube, 1 degree for the lows of the Mediterranean).
  python tools/configurazioni.py DIR data/configurazioni.json        python tools/configurazioni.py test
Rules (kept simple on purpose, the same for all the models):
  centres   a low (high) is a minimum (maximum) of the pressure at least D hPa under (over) the mean of the points 500-800 km away; for the Mediterranean the rule of cubo.lows
  block     Tibaldi and Molteni (1990) on the 500 hPa height: at a longitude the gradient 40-60 N turns round and 60-80 N is under -10 m per degree; blocked day = 14 degrees of longitude in a row between 30 W and 50 E. Omega = the ridge has a low at 500 hPa on both sides
  cold from the east   in 48 hours T850 falls at least 3 degrees as a mean of the box and the wind at 850 hPa has a part from the east
  exchange  mean |v| at 500 hPa from the height, 36-64 N, 40 W-40 E; warm rise = T850 of 18 °C reaches 42 N between 10 W and 40 E; cut-off = closed low at 500 hPa between 28 and 46 N, west of 12 E
  flow      NAO as pressure of the Azores minus Iceland; latitude and strength of the jet at 250 hPa over the Atlantic (60 W-0)"""
import sys, os, json, time, datetime as dt
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cubo
from cubo import LEAD, MODELS, BAD, WLA, WLO, WK, KEYS, LA, LO, K, km, log
YX = np.meshgrid(WLA, WLO, indexing='ij'); box = lambda la0, la1, lo0, lo1: (YX[0] >= la0) & (YX[0] <= la1) & (YX[1] >= lo0) & (YX[1] <= lo1)
CEN = {      # name: (box, sign, hPa over or under the surroundings, limit of the pressure, distance that counts as the same centre)
    'minimi atlantici': ((40, 66, -50, -8), -1, 6, 1000, 700), 'alte su Baltico e Scandinavia': ((54, 72, 4, 36), 1, 4, 1025, 800), 'alta russa': ((46, 66, 36, 58), 1, 4, 1030, 900)}
LOWS = {'minimi sul Ligure': (42., 45.5, 6.5, 12.), 'minimi sullo Ionio': (34., 41., 15.5, 21.), 'altri minimi mediterranei': (34., 46., -4., 36.)}
COLD = {'freddo da est, Europa centrale': (46, 54, 6, 20), 'freddo da est, Iberia': (37, 44, -8, 3)}
def dec(a): o = a.astype(np.float32); o[a == BAD] = np.nan; return o
def fields(z, m, i):
    """{quantity: field} of the wide map, or None when incomplete"""
    if m + '_w' not in z.files: return None
    A = dec(z[m + '_w'][i]); F = {k: A[j] / K[cubo.base(k)] + (1000 if k == 'msl' else 0) for j, k in enumerate(WK)}; return F if all(np.isfinite(F[k]).all() for k in ('z500', 't850', 'msl')) else None
def centres(P, b, sign, deep, lim):
    Q = -sign * P; o = []
    for i, j in zip(*np.nonzero(box(*b))):
        if not (0 < i < WLA.size - 1 and 0 < j < WLO.size - 1) or Q[i, j] > Q[i - 1:i + 2, j - 1:j + 2].min() or sign * (P[i, j] - lim) < 0: continue
        d = km((WLA[i], WLO[j]), YX); r = (d > 500) & (d < 800)
        if Q[r].mean() - Q[i, j] >= deep: o.append((WLA[i], WLO[j], float(P[i, j])))
    o.sort(key=lambda q: -sign * q[2]); k = []
    for q in o:
        if all(km(q, w) > 600 for w in k): k.append(q)
    return k
def block(Z):
    """(blocked, longitudes blocked, omega)"""
    r = lambda la: Z[int((la - 20) // 2)]; S = (r(60) - r(40)) / 20; N = (r(80) - r(60)) / 20; q = (S > 0) & (N < -10) & (WLO >= -30) & (WLO <= 50); best = n = 0; end = 0
    for j, x in enumerate(q):
        n = n + 1 if x else 0
        if n > best: best, end = n, j
    if best < 7: return False, 0, False
    c = end - best // 2; m = Z[box(44, 66, -70, 60)[:, 0]] if 0 else Z[(WLA >= 40) & (WLA <= 60)].mean(0); w = lambda a, b: m[max(0, a):max(1, b)].min(); return True, best * 2, bool(m[c] - w(c - 18, c - 5) > 60 and m[c] - w(c + 6, c + 19) > 60)
def exchange(Z):
    f = 2 * 7.292e-5 * np.sin(np.radians(WLA)); dx = 111200. * np.cos(np.radians(WLA)) * 2; v = 9.81 / f[:, None] * np.gradient(Z, axis=1) / dx[:, None]; q = box(36, 64, -40, 40); w = np.cos(np.radians(YX[0])); return float((np.abs(v) * w)[q].sum() / w[q].sum())
def cutoff(Z):
    o = []
    for i, j in zip(*np.nonzero(box(28, 46, -24, 12))):
        if Z[i, j] > Z[i - 1:i + 2, j - 1:j + 2].min(): continue
        d = km((WLA[i], WLO[j]), YX); r = (d > 400) & (d < 650)
        if Z[r].min() - Z[i, j] >= 20: o.append((WLA[i], WLO[j], float(Z[i, j])))
    return sorted(o, key=lambda q: q[2])[:1]
def warm(T): return bool((T[box(42, 48, -10, 40)] >= 18).any())
def flow(F): a = F['msl'][box(36, 40, -30, -20)].mean() - F['msl'][box(63, 67, -26, -16)].mean(); u = F['u250'][:, (WLO >= -60) & (WLO <= 0)].mean(1); q = (WLA >= 26) & (WLA <= 72); return float(a), float(WLA[q][np.nanargmax(u[q])]), float(np.nanmax(u[q]))
def cold(F1, F0, U, b):
    q = box(*b); ok = np.isfinite(U).all(); return bool(ok and (F1['t850'] - F0['t850'])[q].mean() <= -3 and U.mean() < 0)
def u850(z, m, i, b): return dec(z[m][i][KEYS.index('u850')])[(LA >= b[0]) & (LA <= b[1])][:, (LO >= b[2]) & (LO <= b[3])] / K['u']
def count(R, name, h, m, real, prev, near=None, val=2):
    """real, prev: lists of centres (or booleans)"""
    r = R.setdefault(name, {}).setdefault(h, {}).setdefault(m, dict(giorni=0, casi=0, visti=0, falsi=0, km=[], dif=[])); r['giorni'] += 1
    if isinstance(real, bool): r['casi'] += real; r['visti'] += real and prev; r['falsi'] += prev and not real; return
    for q in real[0]:
        r['casi'] += 1; g = min(prev[1], key=lambda w: km(q, w), default=None)
        if g and km(q, g) <= near: r['visti'] += 1; r['km'].append(float(km(q, g))); r['dif'].append(g[val] - q[val])
    r['falsi'] += sum(1 for g in prev[0] if all(km(q, g) > near for q in real[1]))
def cont(R, name, h, m, real, prev): r = R.setdefault(name, {}).setdefault(h, {}).setdefault(m, dict(giorni=0, dif=[], ass=[], vero=[])); r['giorni'] += 1; r['dif'].append(prev - real); r['ass'].append(abs(prev - real)); r['vero'].append(real)
def main(d, out):
    D = cubo.load(d); T, C = {}, cubo.truths(D, 'media'); t0 = time.time()
    for t, z in D.items():
        A = [fields(z, m, 0) for m in ('ifs', 'gfs')]
        if all(A): T[t] = {k: (A[0][k] + A[1][k]) / 2 for k in WK}
    log('giorni con la carta larga', len(T)); im = KEYS.index('msl'); wide = lambda b, g=4: (b[0] - g, b[1] + g, b[2] - 2 * g, b[3] + 2 * g); H1 = dt.timedelta(hours=1); BL = {t: block(F['z500']) for t, F in T.items()}
    low = {t: cubo.lows(a[im] / K['msl'] + 1000) for t, a in C.items()}; inb = lambda q, n: (lambda b: b[0] <= q[0] <= b[1] and b[2] <= q[1] <= b[3])(LOWS[n]) and (n != 'altri minimi mediterranei' or not any(inb(q, x) for x in list(LOWS)[:2]))
    tru = {t: {**{n: (centres(F['msl'], *c[:4]), centres(F['msl'], wide(c[0]), *c[1:4])) for n, c in CEN.items()}, 'x': exchange(F['z500']), 'c': cutoff(F['z500']), 'w': warm(F['t850']), 'f': flow(F)} for t, F in T.items()}; R = {}
    for t, z in D.items():
        for m in MODELS:
            FF = {h: fields(z, m, i) for i, h in enumerate(LEAD) if h}; run = []
            for i, h in enumerate(LEAD):
                v = t + h * H1; F = FF.get(h)
                if not h or v not in T or F is None: continue
                q = tru[v]
                for n, c in CEN.items(): count(R, n, h, m, q[n], (centres(F['msl'], *c[:4]), centres(F['msl'], wide(c[0]), *c[1:4])), c[4])
                P = dec(z[m][i][im])
                if np.isfinite(P).all() and v in low:
                    G = cubo.lows(P / K['msl'] + 1000)
                    for n in LOWS: count(R, n, h, m, ([w for w in low[v] if inb(w, n)], low[v]), ([w for w in G if inb(w, n)], G), 500)
                b = block(F['z500']); count(R, 'blocchi', h, m, BL[v][0], b[0]); count(R, 'omega', h, m, BL[v][2], b[2]); x = cutoff(F['z500']); count(R, 'gocce fredde', h, m, (q['c'], q['c']), (x, x), 800); count(R, 'risalite calde dal Nord Africa', h, m, q['w'], warm(F['t850'])); cont(R, 'scambi meridiani (m/s)', h, m, q['x'], exchange(F['z500']))
                if F.get('u250') is not None and np.isfinite(F['u250']).all():
                    f = flow(F)
                    for n, a, e in zip(('NAO (hPa)', 'latitudine del getto', 'forza del getto (m/s)'), q['f'], f): cont(R, n, h, m, a, e)
                h0 = h - 48; F0 = T.get(t) if h0 == 0 else FF.get(h0); v0 = v - 48 * H1
                if h0 >= 0 and F0 is not None and v0 in T:
                    for n, b_ in COLD.items():
                        ra = C.get(v); ur = None if ra is None else ra[KEYS.index('u850')][(LA >= b_[0]) & (LA <= b_[1])][:, (LO >= b_[2]) & (LO <= b_[3])] / K['u']
                        if ur is not None: count(R, n, h, m, cold(T[v], T[v0], ur, b_), cold(F, F0, u850(z, m, i, b_), b_))
            # how long the block of the start lasts: days in a row, up to the eighth
            if t in BL and BL[t][0] and all(FF.get(24 * k) is not None and t + 24 * k * H1 in BL for k in range(1, 9)):
                last = lambda f: next((k - 1 for k in range(1, 9) if not f(k)), 8); a, e = last(lambda k: BL[t + 24 * k * H1][0]), last(lambda k: block(FF[24 * k]['z500'])[0]); cont(R, 'durata dei blocchi (giorni)', 0, m, float(a), float(e))
    av = lambda x, n=1: round(float(np.mean(x)), n) if x else None
    for N in R.values():
        for H in N.values():
            for r in H.values():
                if 'km' in r: r['km'], r['dif'] = av(r['km'], 0), av(r['dif'])
                else: r['dif'], r['ass'], r['vero'] = av(r['dif'], 2), av(r['ass'], 2), av(r['vero'], 2)
    json.dump({'made': int(time.time()), 'giorni': len(T), 'conf': R}, open(out, 'w'), separators=(',', ':'), ensure_ascii=False)
    for n, H in R.items():
        for h, M in sorted(H.items()):
            if h in (0, 72, 120, 168, 240, 360): log(n, f'+{h // 24} g', {m: (r['casi'], r['visti'], r['falsi'], r['km'], r['dif']) if 'casi' in r else (r['giorni'], r['vero'], r['dif'], r['ass']) for m, r in M.items()})
    log('fatto in', round(time.time() - t0), 's')
def test():
    ok = []; c = lambda t, x: (ok.append(bool(x)), print('ok ' if x else 'NO ', t)); y, x = YX; B = lambda la, lo, dp, w=600: dp * np.exp(-(km((la, lo), YX) / w) ** 2); Z0 = 5800 - 12. * (y - 30)
    q = centres(1015 + B(54, -30, -40), *CEN['minimi atlantici'][:4]); c('Atlantic low', len(q) == 1 and q[0][:2] == (54, -30)); q = centres(1010 + B(62, 20, 35), *CEN['alte su Baltico e Scandinavia'][:4]); c('Scandinavian high', len(q) == 1 and q[0][2] > 1040); c('no centre in a flat field', centres(1015 + 0 * y, *CEN['minimi atlantici'][:4]) == [])
    c('zonal flow is no block', not block(Z0)[0]); om = Z0 + B(62, 10, 420, 1400) + B(46, -14, -260, 900) + B(46, 38, -260, 900); b = block(om); c(f'omega found, {b[1]} degrees', b[0] and b[2]); hi = Z0 + B(64, 10, 480, 1500) + B(40, 10, -250, 1200); b = block(hi); c('high over low: a block, not an omega', b[0] and not b[2])
    c('exchange grows with the waves', exchange(Z0) < .5 < 5 < exchange(Z0 + 150 * np.sin(np.radians(x * 6)))); c('cut-off', len(cutoff(5700 + B(36, -10, -120, 500))) == 1 and cutoff(Z0) == [])
    F = {'msl': 1015 - .3 * (y - 40), 'u250': 40 * np.exp(-((y - 48) / 8) ** 2)}; f = flow(F); c('jet at 48 N, NAO positive', f[1] == 48 and f[0] > 5); a = {'t850': 5 + 0 * y}; e = {'t850': -4 + 0 * y}; c('cold from the east', cold(e, a, np.full((3, 3), -6.), COLD['freddo da est, Iberia']) and not cold(e, a, np.full((3, 3), 6.), COLD['freddo da est, Iberia'])); print(sum(ok), 'su', len(ok)); return all(ok)
if __name__ == '__main__': sys.exit(0 if test() else 1) if sys.argv[1] == 'test' else main(sys.argv[1], sys.argv[2])

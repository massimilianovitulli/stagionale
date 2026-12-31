"""The register of the wrong forecasts: every low of the Mediterranean that a model missed or put far away, with where the error came from.
  python tools/casi.py DIR data/casi.json        python tools/casi.py test
For each low of what really happened (tools/cubo.py) and each model at 3, 5, 6 and 7 days: error of place (km to the east and to the north), of depth, and the way back of the error of the 500 hPa height:
from the day of the low the nearest strong error is followed back day by day (within 2,200 km); its ORIGIN is the first day on which it is at least 1.6 times the usual error of that model at that distance.
The cause is a likely one, not a proof: "onda in arrivo" = the origin is over the Atlantic or America (west of 12 W); "vicino alle Alpi" = born between 40-50 N and 2 W-18 E, where mountains and sea make the low; "da nord o da est"; "in quota giusto" = no strong error above, only the low at the ground is wrong."""
import sys, os, json, time, datetime as dt
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cubo, configurazioni as C
from cubo import LEAD, MODELS, BAD, WLA, WLO, KEYS, LO, LA, K, km, log
YX = C.YX; H1 = dt.timedelta(hours=1); Q = C.box(28, 72, -66, 44); FAR = 200
def peak(E, S, near=None):
    """the strongest error of a map in units of the usual one: (lat, lon, times, metres)"""
    R = np.where(Q & np.isfinite(E), np.abs(E) / S, 0); E = np.nan_to_num(E)      # a run with a missing field gives no error, not a broken register
    if near is not None: R = np.where(km(near, YX) <= 2200, R, 0)
    i, j = np.unravel_index(np.nanargmax(R), R.shape); return float(WLA[i]), float(WLO[j]), float(R[i, j]), float(E[i, j])
def cause(o):
    if o is None: return 'in quota giusto'
    la, lo = o[1], o[2]; return 'onda in arrivo' if lo < -12 else 'vicino alle Alpi' if 40 <= la <= 50 and -2 <= lo <= 18 else 'da nord o da est' if la > 50 or lo > 18 else 'dal Mediterraneo o dal Nord Africa'
def trace(E, S, days, q):
    """E, S {hours: map}; days = hours from the first to the last; q = place of the low"""
    out = []; near = q
    for h in days[::-1]:
        la, lo, r, m = peak(E[h], S[h], near); out.append((h, la, lo, round(r, 1), round(m))); near = (la, lo)
        if r < 1.6: break
    s = [x for x in out if x[3] >= 1.6]; return out[::-1], (s[-1] if s else None)
def main(d, out):
    D = cubo.load(d); T = cubo.truths(D, 'media'); im = KEYS.index('msl'); W = {}
    for t, z in D.items():
        for m in MODELS:
            if m + '_w' in z.files: a = z[m + '_w'][:, 0].astype(np.float32); a[a == BAD] = np.nan; W[t, m] = a
    Z = {t: (W[t, 'ifs'][0] + W[t, 'gfs'][0]) / 2 for t in D if (t, 'ifs') in W and (t, 'gfs') in W}; L = {t: cubo.lows(a[im] / K['msl'] + 1000) for t, a in T.items()}; S = {}
    for m in MODELS:
        for i, h in enumerate(LEAD):
            e = [W[t, m][i] - Z[t + h * H1] for t in D if (t, m) in W and t + h * H1 in Z] if h else []
            if len(e) >= 20: S[m, h] = np.maximum(np.sqrt(np.nanmean(np.square(e), 0)), 3)
    name = lambda q: next((n for n, b in C.LOWS.items() if b[0] <= q[0] <= b[1] and b[2] <= q[1] <= b[3]), None); O = []; G = {}
    for v in sorted(L):
        for q in L[v]:
            n = name(q)
            if not n: continue
            for m in MODELS:
                for h in (72, 120, 144, 168):
                    t = v - h * H1
                    if (t, m) not in W or (m, h) not in S: continue
                    if (t, m, h) not in G: P = D[t][m][LEAD.index(h)][im]; G[t, m, h] = None if (P == BAD).any() else cubo.lows(P / K['msl'] + 1000.)
                    g = G[t, m, h]
                    if g is None: continue
                    g = min(g, key=lambda w: km(q, w), default=None); d_ = float(km(q, g)) if g else None; seen = d_ is not None and d_ <= 500; r = dict(v=f'{v:%Y%m%d}', h=h, m=m, conf=n, km=round(d_) if seen else None)
                    if seen: r['est'] = round((g[1] - q[1]) * 111.2 * float(np.cos(np.radians(q[0])))); r['nord'] = round((g[0] - q[0]) * 111.2); r['hPa'] = round(g[2] - q[2], 1)
                    if not seen or d_ > FAR:
                        days = [x for x in LEAD if 0 < x <= h and (m, x) in S and t + x * H1 in Z]; E = {x: W[t, m][LEAD.index(x)] - Z[t + x * H1] for x in days}; way, o = trace(E, {x: S[m, x] for x in days}, days, q[:2]); r['causa'] = cause(o); r['strada'] = way
                        if o: r['nato'] = o
                    O.append(r)
    A = {}
    for r in O:
        a = A.setdefault(r['conf'], {}).setdefault(str(r['h']), {}).setdefault(r['m'], dict(casi=0, sbagliati=0, cause={})); a['casi'] += 1
        if 'causa' in r: a['sbagliati'] += 1; a['cause'][r['causa']] = a['cause'].get(r['causa'], 0) + 1
    json.dump(dict(made=int(time.time()), somma=A, casi=O), open(out, 'w'), separators=(',', ':'), ensure_ascii=False)
    for n, H in A.items():
        for h, M in H.items(): log('casi', n, f'+{int(h) // 24} g', {m: (a['casi'], a['sbagliati'], a['cause']) for m, a in M.items()})
def test():
    ok = []; c = lambda t, x: (ok.append(bool(x)), print('ok ' if x else 'NO ', t)); y, x = YX; B = lambda la, lo, a: a * np.exp(-(km((la, lo), YX) / 700) ** 2); S = {h: 10. + h / 6 + 0 * y for h in (24, 48, 72, 96, 120)}; days = [24, 48, 72, 96, 120]
    E = {24: B(50, -50, 5), 48: B(52, -40, 40), 72: B(52, -24, 60), 96: B(48, -8, 80), 120: B(44, 8, 110)}; way, o = trace(E, S, days, (44., 9.)); c(f'an error that comes from the Atlantic: born at {o}', o[0] == 48 and cause(o) == 'onda in arrivo' and len(way) == 5)
    E = {24: B(50, -50, 5), 48: B(52, -40, 5), 72: B(52, -24, 5), 96: B(47, 6, 60), 120: B(44, 8, 90)}; c('an error born near the Alps', cause(trace(E, S, days, (44., 9.))[1]) == 'vicino alle Alpi'); c('right above, wrong at the ground', cause(trace({h: B(50, 0, 3) for h in days}, S, days, (44., 9.))[1]) == 'in quota giusto'); print(sum(ok), 'su', len(ok)); return all(ok)
if __name__ == '__main__': sys.exit(0 if test() else 1) if sys.argv[1] == 'test' else main(sys.argv[1], sys.argv[2])

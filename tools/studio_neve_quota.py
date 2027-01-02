"""Study (by hand, workflow "probe"): how high does the snow usually reach in December-March over the Italian mountains? From the real soundings (balloons) 2011-2026, archive of Iowa State University.
The Season Forecast takes it from the January means of the stations, moved to the sea level: in the Alps and the Po valley the cold air of the plain made it 0 m."""
import urllib.request as U, csv, io, time, numpy as np
S = {'LIML': 'Milano', 'LIMN': 'Novara', 'LIMZ': 'Cuneo', 'LIPI': 'Udine', 'LIPD': 'Udine', 'LIPB': 'Bolzano', 'LIPC': 'Cervia', 'LIRE': 'Roma Pratica', 'LIBR': 'Brindisi', 'LIBN': 'Galatina', 'LICT': 'Trapani', 'LIEE': 'Decimomannu', 'LSMP': 'Payerne', 'LOWI': 'Innsbruck'}
def wb(t, d): rh = np.clip(100 * np.exp(17.625 * d / (243.04 + d) - 17.625 * t / (243.04 + t)), 5, 100); return t * np.arctan(.151977 * np.sqrt(rh + 8.313659)) + np.arctan(t + rh) - np.arctan(rh - 1.676331) + .00391838 * rh ** 1.5 * np.arctan(.023101 * rh) - 4.686035, rh
for s, nm in S.items():
    O = {}
    for y in range(2011, 2026):
        u = f'https://mesonet.agron.iastate.edu/cgi-bin/request/raob.py?station={s}&sts={y}-12-01T00:00Z&ets={y + 1}-03-31T23:00Z&dl=1'
        try: t = U.urlopen(U.Request(u, headers={'User-Agent': 'foreclime.com'}), timeout=120).read().decode()
        except Exception as e: print(s, y, repr(e)[:70]); break
        for r in csv.DictReader(io.StringIO(t)):
            try: p, h, a, b = (float(r[k]) for k in ('pressure_mb', 'height_m', 'tmpc', 'dwpc'))
            except Exception: continue
            if p >= 500 and h < 6000: O.setdefault(r.get('validUTC') or r.get('valid'), []).append((h, a, b))
        time.sleep(1)
        if y == 2012 and not O: break
    R = {}
    for k, L in O.items():
        L = np.array(sorted(L))
        if len(L) < 6: continue
        h = np.arange(0, 4001, 50.); t, d = np.interp(h, L[:, 0], L[:, 1]), np.interp(h, L[:, 0], L[:, 2]); w, rh = wb(t, d); m = int(k[5:7]); f = lambda x, z: float(h[np.where(x > z)[0].max()]) if (x > z).any() else 0.
        wet = rh[(h >= 1000) & (h <= 3000)].mean() > 85; i8 = np.interp(1500, h, t); R.setdefault(m, []).append((f(t, 0), f(w, 1.), wet, i8))
    if not R: print(s, nm, 'niente'); continue
    for m in (12, 1, 2, 3):
        a = np.array(R.get(m, [(np.nan,) * 4]), float); q = a[a[:, 2] == 1]; print(f'{nm:12} {s} mese {m:2} n {len(a):4} zero termico {np.median(a[:, 0]):5.0f} | quota neve tutti {np.median(a[:, 1]):5.0f} | con aria umida n {len(q):3}: {np.median(q[:, 1]) if len(q) else -1:5.0f} (10-90%: {np.percentile(q[:, 1], [10, 90]).round() if len(q) else ""}) | T a 1500 m {a[:, 3].mean():.1f}', flush=True)

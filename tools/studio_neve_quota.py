"""Study (by hand, workflow "probe"): how high does the snow usually reach in December-March over the Italian mountains? From the real soundings (balloons) 2011-2026, NOAA archive IGRA 2.
The Season Forecast takes it from the January means of the stations, moved to the sea level: in the Alps and the Po valley the cold air of the plain made it 0 m."""
import urllib.request as U, io, zipfile, numpy as np
S = {'ITM00016080': 'Milano', 'ITM00016113': 'Cuneo', 'ITM00016044': 'Udine', 'ITM00016045': 'Rivolto', 'ITM00016144': 'S. Pietro Capofiume', 'ITM00016245': 'Roma Pratica', 'ITM00016320': 'Brindisi', 'ITM00016429': 'Trapani', 'ITM00016560': 'Cagliari', 'SZM00006610': 'Payerne', 'AUM00011120': 'Innsbruck'}
def wb(t, d): rh = np.clip(100 * np.exp(17.625 * d / (243.04 + d) - 17.625 * t / (243.04 + t)), 5, 100); return t * np.arctan(.151977 * np.sqrt(rh + 8.313659)) + np.arctan(t + rh) - np.arctan(rh - 1.676331) + .00391838 * rh ** 1.5 * np.arctan(.023101 * rh) - 4.686035, rh
for s, nm in S.items():
    try: t = zipfile.ZipFile(io.BytesIO(U.urlopen(U.Request(f'https://www.ncei.noaa.gov/data/integrated-global-radiosonde-archive/access/data-por/{s}-data.txt.zip', headers={'User-Agent': 'foreclime.com'}), timeout=300).read())); t = t.read(t.namelist()[0]).decode('latin1')
    except Exception as e: print(s, nm, 'mese', repr(e)[:90]); continue
    O = {}; L = None
    for l in t.split('\n'):
        if l[:1] == '#':
            y, mo = int(l[13:17]), int(l[18:20]); L = O.setdefault(l[13:26], []) if y >= 1991 and mo in (12, 1, 2, 3) else None
        elif L is not None and len(l) > 38:
            h, a, d = int(l[16:21]), int(l[22:27]), int(l[34:39])
            if h > -100 and h < 6000 and a > -2000 and d >= 0: L.append((h, a / 10, (a - d) / 10))
    R = {}
    for k, L in O.items():
        L = np.array(sorted(L))
        if len(L) < 6: continue
        h = np.arange(0, 4001, 50.); t, d = np.interp(h, L[:, 0], L[:, 1]), np.interp(h, L[:, 0], L[:, 2]); w, rh = wb(t, d); m = int(k[5:7]); f = lambda x, z: float(h[np.where(x > z)[0].max()]) if (x > z).any() else 0.
        wet = rh[(h >= 1000) & (h <= 3000)].mean() > 85; i8 = np.interp(1500, h, t); R.setdefault(m, []).append((f(t, 0), f(w, 1.), wet, i8))
    if not R: print(s, nm, 'niente'); continue
    for m in (12, 1, 2, 3):
        a = np.array(R.get(m, [(np.nan,) * 4]), float); q = a[a[:, 2] == 1]; print(f'{nm:12} {s} mese {m:2} n {len(a):4} zero termico {np.median(a[:, 0]):5.0f} | quota neve tutti {np.median(a[:, 1]):5.0f} | con aria umida n {len(q):3}: {np.median(q[:, 1]) if len(q) else -1:5.0f} (10-90%: {np.percentile(q[:, 1], [10, 90]).round() if len(q) else ""}) | T a 1500 m {a[:, 3].mean():.1f}', flush=True)

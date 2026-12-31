"""Season Forecast, larger area and 3-day steps (branch 'lungo', no history).
Area: from Alaska to European Russia, 12-84 N, one value each degree. No request to the Open-Meteo API: everything comes from open archives.
  base   weekly anomalies of ECMWF EC46 and monthly ones of SEAS5 (Open-Meteo open data on AWS, CC BY 4.0), on the same periods as data/data.json
  steps  what each 3 days differ from their week, from the mean of the NOAA GEFS members (35 days, public domain): in the first two weeks this is real information, then it fades
Study (45 runs, winters 2023-24 to 2025-26, tested on the winter left out): error of 3 days against the plain week -49% pressure / -43% temperature in week 1, -5% / -4% in week 2, nothing from week 3. CP and CT are the regression slopes found there.
Files: P<k>.png one for each period, S<yyyymmdd>.png the difference of the 3 days from that date; R temperature, G rain (%), B 850 hPa height; index.json
  python tools/lungo.py OUT        python tools/lungo.py test"""
import sys, os, re, json, time, datetime as dt, numpy as np, urllib.request as U, threading
from concurrent.futures import ThreadPoolExecutor
LO0, LA0, NX, NY = -170, 84, 245, 72                      # west edge, north edge, columns, rows (1 degree)
lon = LO0 + .5 + np.arange(NX); lat = LA0 - .5 - np.arange(NY)
ENC = {'P': {'t': 20, 'p': (-100, 200), 'z': 240}, 'S': {'t': 20, 'p': 200, 'z': 320}}
CD = [3.5, 10.5, 17.5, 24.5, 31.5, 34]; CP = [1, .91, .75, .54, .24, 0]; CT = [.96, .83, .51, .45, .1, 0]
DAY = dt.timedelta(days=1); EP = dt.date(1970, 1, 1); loc = threading.local()
def log(*a): print('[lungo]', *a, flush=True)
def get(u, h={}, n=4):
    for k in range(n):
        try:
            with U.urlopen(U.Request(u, headers={'User-Agent': 'foreclime.com', **h}), timeout=90) as r: return r.read()
        except Exception as e:
            if getattr(e, 'code', 0) in (403, 404) or k == n - 1: return None
            time.sleep(2 + 3 * k)
# ---- ECMWF, on the reduced Gaussian grid O320
def o320():
    x, _ = np.polynomial.legendre.leggauss(640); la = np.degrees(np.arcsin(x))[::-1]; n = [20 + 4 * i for i in range(320)]; n += n[::-1]
    return np.concatenate([np.full(k, a) for a, k in zip(la, n)]), np.concatenate([np.arange(k) * 360 / k for k in n])
def togrid(): # four nearest points, weight 1/distance
    from scipy.spatial import cKDTree
    la, lo = o320(); X = lambda a, o: np.c_[np.cos(np.radians(a)) * np.cos(np.radians(o)), np.cos(np.radians(a)) * np.sin(np.radians(o)), np.sin(np.radians(a))]
    G, L = np.meshgrid(lon, lat); d, i = cKDTree(X(la, lo)).query(X(L.ravel(), G.ravel()), 12); w = 1 / np.maximum(d, 1e-3); w /= w.sum(1, keepdims=True)
    return lambda v: (v[i] * w).sum(1).reshape(NY, NX), la, lo
OM = 'https://openmeteo.s3.amazonaws.com/data/'
MI = lambda y, m: (y - 1970) * 12 + m - 1      # the monthly archive counts real months since 1970
def om(model, var, dt_s):
    """every step still in the archive: {step index: values}, the newest chunk and the one before"""
    import omfiles
    n = json.loads(get(f'{OM}{model}/static/meta.json'))['chunk_time_length']; now = int(time.time()) // dt_s if dt_s else MI(*dt.date.today().timetuple()[:2]); out = {}
    for c in sorted({now // n, (now + 7) // n, (now - 2) // n}):
        b = get(f'{OM}{model}/{var}/chunk_{c}.om')
        if not b: continue
        f = f'/tmp/{model}_{var}_{c}.om'; open(f, 'wb').write(b); r = omfiles.OmFileReader(f); A = r[0, :, max(0, now - 3 - c * n):min(n, max(0, now + 10 - c * n))]
        for j in range(A.shape[1]):
            v = A[:, j]
            if np.isfinite(v).mean() > .9: out[c * n + max(0, now - 3 - c * n) + j] = v.astype(np.float32)
    return out
# ---- GEFS, mean of the members, each day: pressure, temperature, rain
GB = 'https://noaa-gefs-pds.s3.amazonaws.com/'; WANT = {'z': ':PRMSL:mean sea level:', 't': ':TMP:2 m above ground:', 'p': ':APCP:surface:'}
def gefs_step(d, f):
    import eccodes as E
    u = f'{GB}gefs.{d:%Y%m%d}/00/atmos/pgrb2ap5/geavg.t00z.pgrb2a.0p50.f{f:03d}'; i = get(u + '.idx')
    if not i: return None
    L = i.decode().split('\n'); o = {}
    for k, w in WANT.items():
        j = next((j for j, l in enumerate(L) if w in l), None)
        if j is None: return None
        a = int(L[j].split(':')[1]); b = int(L[j + 1].split(':')[1]) - 1 if j + 1 < len(L) and L[j + 1] else ''; m = get(u, {'Range': f'bytes={a}-{b}'})
        if not m: return None
        g = E.codes_new_from_message(m); v = E.codes_get_values(g).reshape(361, 720); E.codes_release(g); v = np.roll(v, 360, 1)      # 90..-90, -180..179.5
        r = ((90 - (lat + .5)) * 2).round().astype(int); c = ((lon - .5 + 180) * 2).round().astype(int)
        s = lambda y, x: v[np.ix_(r + y, (c + x) % 720)]; o[k] = ((s(0, 0) + s(0, 2) + s(2, 0) + s(2, 2)) / 16 + (s(0, 1) + s(1, 0) + s(1, 2) + s(2, 1)) / 8 + s(1, 1) / 4) / (100 if k == 'z' else 1)
    return o
def gefs(d, days):
    J = [24 * k + h for k in range(days) for h in (6, 12, 18, 24)]
    with ThreadPoolExecutor(16) as P: R = list(P.map(lambda f: gefs_step(d, f), J))
    out = {}
    for k in range(days):
        q = R[4 * k:4 * k + 4]
        if all(x is not None for x in q): out[d + k * DAY] = {'z': np.mean([x['z'] for x in q], 0), 't': np.mean([x['t'] for x in q], 0), 'p': np.sum([x['p'] for x in q], 0)}
    return out
def mean(G, a, n):
    q = [G.get(a + k * DAY) for k in range(n)]
    return None if any(x is None for x in q) else {k: np.mean([x[k] for x in q], 0) for k in 'ztp'}      # rain: mm a day
def lead(c, C): return float(np.interp(c, CD, C))
def steps(G, OLD, run, weeks, first, clim, n=36):
    """difference of the 3 days from each date to the week (or weeks) they belong to. OLD: the run of the first day of the current week, which the weekly value comes from"""
    S = {}; W = {}
    for w in weeks: W[w] = mean(G if w >= run else {**OLD, **{}}, w, 7)
    for k in range(n):
        a = first + k * DAY; m = mean(G, a, 3)
        if m is None: break
        D = {k_: 0. for k_ in 'ztp'}; pc = 0; ok = 1
        for j in range(3):
            w = next((w for w in weeks if w <= a + j * DAY < w + 7 * DAY), None)
            if w is None or W[w] is None: ok = 0; break
            for k_ in 'ztp': D[k_] = D[k_] + W[w][k_] / 3
            pc = pc + clim[w] / 7 / 3
        if not ok: break
        c = (a - run).days + 1.5; ct, cp = lead(c, CT), lead(c, CP); t = ct * (m['t'] - D['t']); z = cp * (m['z'] - D['z']); p = cp * 100 * (m['p'] - D['p']) / np.maximum(pc, .7)
        S[a] = {'t': t, 'p': np.clip(p, -200, 200), 'z': 8 * z + 2.5 * t}
    return S
def smooth(v, s):
    from scipy.ndimage import gaussian_filter
    return gaussian_filter(v, s, mode='nearest')
def png(f, F, kind):
    from PIL import Image
    ch = []
    for k in 'tpz':
        e = ENC[kind][k]; lo, hi = e if isinstance(e, tuple) else (-e, e); ch.append(np.round((np.clip(F[k], lo, hi) - lo) / (hi - lo) * 254).astype(np.uint8))
    Image.fromarray(np.dstack(ch), 'RGB').save(f, optimize=True)
def main(out):
    os.makedirs(out, exist_ok=True); D = json.load(open('data/data.json')); d0 = dt.date.fromisoformat(D['d0']); ed = D['edges']; KD = D['kinds']; today = dt.datetime.now(dt.timezone.utc).date()
    run = next((today - k * DAY for k in range(4) if get(f'{GB}gefs.{today - k * DAY:%Y%m%d}/00/atmos/pgrb2ap5/geavg.t00z.pgrb2a.0p50.f840.idx')), None)
    try: old = json.load(open(out + '/index.json'))
    except Exception: old = {}
    if run and old.get('gefs') == run.isoformat() and old.get('d0') == D['d0'] and old.get('upd') == D['updated'] and old.get('v') == 2: log('niente di nuovo', run); return
    G320, la, lo = togrid(); wk = {v: om('ecmwf_ec46_weekly', v, 604800) for v in ('temperature_2m_anomaly', 'pressure_msl_anomaly', 'precipitation_anomaly', 'precipitation_mean', 'temperature_2m_mean')}; mo = {v: om('ecmwf_seas5_monthly', v, 0) for v in ('temperature_2m_anomaly', 'pressure_msl_anomaly', 'precipitation_anomaly', 'precipitation_mean', 'temperature_2m_mean')}
    log('settimane', {v: sorted(x) for v, x in wk.items()}); log('mesi', {v: sorted(x) for v, x in mo.items()})
    # the order of the points of the file is not written anywhere: north first or south first, longitude from 0 or from -180. The one that looks like the Earth is kept, or nothing is published
    T = wk['temperature_2m_mean'][max(wk['temperature_2m_mean'])]; G0 = gefs(run, 35); m = np.mean([x['t'] for x in G0.values()], 0) - 273.15; row = np.unique(la, return_index=True, return_counts=True); best = None
    for ns in (0, 1):
        for sh in (0, 1):
            ix = np.arange(len(la))
            if sh: ix = np.concatenate([np.roll(np.arange(a, a + n), n // 2) for a, n in sorted(zip(row[1], row[2]))])
            if ns: ix = np.concatenate([ix[a:a + n] for a, n in sorted(zip(row[1], row[2]))][::-1])
            r = np.corrcoef(G320(T[ix]).ravel(), m.ravel())[0, 1]; log('ordine', ns, sh, round(r, 4))
            if best is None or r > best[0]: best = (r, ix)
    if best[0] < .96: raise SystemExit('ordine dei punti non riconosciuto')
    g = lambda v: G320(v[best[1]]); wi = lambda d: ((d - EP).days * 86400) // 604800; mi = MI
    nh = {k: float(v[best[1]][(la > 40) & (la < 65)].mean()) for k, v in mo['temperature_2m_mean'].items()}; log('40-65 N, mese per mese', {f'{1970 + k // 12}-{k % 12 + 1:02d}': round(x, 1) for k, x in sorted(nh.items())})
    if len(nh) < 5 or abs((min(nh, key=nh.get) % 12 + 6) % 12 - 6) > 1: raise SystemExit('mesi fuori posto')      # the coldest must be January, or the first or last month near it
    P = []; clim = {}
    for k in range(len(KD)):
        a, b = d0 + ed[k] * DAY, d0 + ed[k + 1] * DAY; n = (b - a).days
        if KD[k] == 'w' and wi(a) in wk['temperature_2m_anomaly']:
            q = {v: g(x[wi(a)]) for v, x in wk.items()}; cl = q['precipitation_mean'] - q['precipitation_anomaly']; clim[a] = np.maximum(cl, 0); src = 'EC46'
        else:
            M = {}
            for j in range(n): x = a + j * DAY; M[(x.year, x.month)] = M.get((x.year, x.month), 0) + 1 / n
            if any(mi(*x) not in mo['temperature_2m_anomaly'] for x in M): log('periodo senza dati', a, b, list(M)); break
            q = {v: g(sum(x[mi(*c)] * w for c, w in M.items())) for v, x in mo.items()}; cl = (q['precipitation_mean'] - q['precipitation_anomaly']) * n / 30.5; q['precipitation_anomaly'] = q['precipitation_anomaly'] * n / 30.5; src = 'SEAS5'
        t, z = smooth(q['temperature_2m_anomaly'], .7), smooth(q['pressure_msl_anomaly'], .7); p = 100 * smooth(q['precipitation_anomaly'], .7) / np.maximum(smooth(cl, .7), 5)
        F = {'t': t, 'p': np.clip(p, -95, 200), 'z': 8 * z + 2.5 * t}; P.append(F); png(f'{out}/P{k}.png', F, 'P'); log(a, b, src, 't', round(float(t.min()), 1), round(float(t.max()), 1), 'z', round(float(F['z'].min())), round(float(F['z'].max())), 'pioggia media %', round(float(np.median(F['p']))))
    weeks = sorted(clim); cur = next((w for w in weeks if w <= run < w + 7 * DAY), None); OLD = gefs(cur, 7) if cur and cur < run else {}
    S = steps(G0, OLD, run, weeks, run, clim); [os.remove(f'{out}/{f}') for f in os.listdir(out) if re.match(r'S\d+\.png', f)]
    for a, F in S.items(): F = {k: smooth(v, .8) for k, v in F.items()}; png(f'{out}/S{a:%Y%m%d}.png', F, 'S'); log(a, 't', round(float(np.abs(F['t']).mean()), 2), 'z', round(float(np.abs(F['z']).mean()), 1), 'p', round(float(np.abs(F['p']).mean())))
    if len(P) < 6 or len(S) < 10: raise SystemExit('troppo pochi dati: resta la versione di prima')
    json.dump({'made': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%MZ'), 'gefs': run.isoformat(), 'upd': D['updated'], 'd0': D['d0'], 'edges': ed[:len(P) + 1], 's0': min(S).isoformat(), 'n': len(S), 'v': 2, 'box': [LO0, LA0, NX, NY], 'enc': ENC}, open(out + '/index.json', 'w')); log('fatto', len(P), 'periodi', len(S), 'passi')
def test():
    r = dt.date(2027, 1, 5); w0 = dt.date(2027, 1, 4); Z = np.zeros((2, 2)); f = lambda k: {'z': Z + k, 't': Z + 2 * k, 'p': Z + 1}
    G = {r + k * DAY: f(k) for k in range(35)}; O = {w0 + k * DAY: f(k - 1) for k in range(7)}; W = [w0 + 7 * k * DAY for k in range(5)]; S = steps(G, O, r, W, r, {w: Z + 7 for w in W}); a = S[r]; ok = 1
    ok &= abs(a['t'][0, 0] - .96 * (2 - 4)) < 1e-6; ok &= abs(a['z'][0, 0] - (8 * (1 - 2) + 2.5 * a['t'][0, 0])) < 1e-6; ok &= abs(a['p']).max() < 1e-6      # days 5-7: one less than the mean of their week
    b = S[dt.date(2027, 1, 13)]; ok &= abs(b['t']).max() < 1e-6; ok &= max(S) == dt.date(2027, 2, 5)      # centre of the week: no difference; last window inside whole weeks
    c = S[dt.date(2027, 1, 10)]; ok &= abs(c['z'][0, 0] - 2.5 * c['t'][0, 0] - 8 * np.interp(6.5, CD, CP) * (6 - (2 + 9 + 9) / 3)) < 1e-6      # across two weeks
    ok &= len(o320()[0]) == 421120; print('ok' if ok else ('errore', {k: (v['t'][0, 0], v['z'][0, 0]) for k, v in S.items()})); return ok
if __name__ == '__main__': sys.exit(0 if test() else 1) if sys.argv[1] == 'test' else main(sys.argv[1])

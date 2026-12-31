"""The atmosphere over Europe cut in cubes, to see which model is wrong the least: every day the run of 00 UTC of ECMWF IFS, ECMWF AIFS, NOAA GFS and of the official member of the MVFS Model is kept
on the same points (1 degree, 34-72 N, 12 W-36 E; 925, 850, 700, 500, 250 hPa and the ground) for 1, 2, 3, 4, 5, 6, 7, 8, 10 and 15 days ahead, with the analyses of ECMWF and GFS (what the atmosphere really was, as rebuilt from all the observations).
  python tools/cubo.py raccogli DIR [YYYYMMDD ...]     one file DIR/cubo_<YYYYMMDD>.npz for each day (int16; -32768 = missing)
  python tools/cubo.py errori DIR data/cubo.json [ARCHIVE]       root mean square error of each model by quantity, height and distance, over the SAME days for all of them
  python tools/cubo.py test
The truth is the mean of the two analyses, so that it does not favour ECMWF or NOAA; the error against each one is written too. Two tables that are never mixed: single against single (the official member of the MVFS with the main runs of ECMWF, AIFS and GFS, at every distance) and, from the seventh day, mean against mean (the mean of the MVFS, that is of its three ensembles with the weights of tools/sysw.py, with the means of ECMWF ENS, AIFS ENS and GEFS): a mean is smoother and is wrong less by construction. The means come from the archive of the members (releases archivio-YYYYMM): 500 hPa height, 850 hPa temperature and pressure, up to the tenth day.
Sources: ECMWF open data (CC BY 4.0), NOAA GFS and GEFS (public domain)."""
import os, sys, re, json, glob, time, datetime as dt, concurrent.futures as cf, urllib.request, urllib.error
import numpy as np
LEAD = (0, 24, 48, 72, 96, 120, 144, 168, 192, 240, 360); LEV = (925, 850, 700, 500, 250); LA = np.arange(34, 73.); LO = np.arange(-12, 37.)
VAR = ('t', 'u', 'v', 'q', 'z'); SFC = ('t2', 'u10', 'v10', 'msl'); K = {'t': 50, 'u': 50, 'v': 50, 'q': 1000, 'z': 1, 't2': 50, 'u10': 50, 'v10': 50, 'msl': 20}      # °C, m/s, g/kg, m, hPa - 1000
EC = ('https://storage.googleapis.com/ecmwf-open-data/', 'https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com/', 'https://data.ecmwf.int/forecasts/')
MODELS = ('ifs', 'aifs', 'gfs', 'mvfs'); BAD = -32768
def log(*a): print('[cubo]', *a, flush=True)
def get(urls, rng=None, tries=6):
    h = {'User-Agent': 'Foreclime/1.0 (foreclime.com)'}; miss = set()
    if rng: h['Range'] = 'bytes=%d-%d' % rng
    for k in range(tries):
        u = urls[k % len(urls)]
        if u in miss: continue
        try:
            b = urllib.request.urlopen(urllib.request.Request(u, headers=h), timeout=60).read()
            if not rng or len(b) == rng[1] - rng[0] + 1: return b
        except urllib.error.HTTPError as e:
            if e.code in (403, 404): miss.add(u)
        except Exception: pass
        if len(miss) == len(urls): return None
        time.sleep(.5 * 1.8 ** k)
    return None
WLA, WLO, WK = np.arange(20, 85., 2), np.arange(-70, 61., 2), ('z500', 't850', 'msl', 't500', 'u250')      # the wide map, 2 degrees: Atlantic, Europe, European Russia, Mediterranean and North Africa, for the configurations (tools/configurazioni.py)
def decode(raw):
    """one GRIB message on the points of the cube and on those of the wide map"""
    import eccodes as e
    g = e.codes_new_from_message(raw); q = lambda k: e.codes_get(g, k); e.codes_set(g, 'missingValue', 1e20); v = e.codes_get_values(g).reshape(q('Nj'), q('Ni')); d = q('iDirectionIncrementInDegrees'); la0, lo0 = q('latitudeOfFirstGridPointInDegrees'), q('longitudeOfFirstGridPointInDegrees'); s = 1 if q('jScansPositively') else -1; e.codes_release(g)
    def cut(la, lo): i = np.round((la - la0) * s / d).astype(int); j = np.round(((lo - lo0) % 360) / d).astype(int) % v.shape[1]; o = v[i][:, j].astype(np.float32); o[o > 1e19] = np.nan; return o
    return cut(LA, LO), cut(WLA, WLO)
def hum(t, r, p):
    """specific humidity g/kg from °C, % and hPa"""
    e = 6.112 * np.exp(17.67 * t / (t + 243.5)) * np.clip(r, 0, 105) / 100; return 622 * e / (p - .378 * e)
def finish(F):
    """the raw fields {(name, level)} -> {quantity: field}"""
    o = {}; g = lambda k, l=None: F.get((k, l))
    for l in LEV:
        t = g('t', l); t = None if t is None else t - 273.15; z = g('gh', l); z = z if z is not None else None if g('z', l) is None else g('z', l) / 9.80665; q = g('q', l); q = q * 1000 if q is not None else None if g('r', l) is None or t is None else hum(t, g('r', l), l)
        for k, v in (('t', t), ('u', g('u', l)), ('v', g('v', l)), ('q', q), ('z', z)):
            if v is not None: o[f'{k}{l}'] = v
    for k, r, c in (('t2', '2t', 273.15), ('u10', '10u', 0), ('v10', '10v', 0)):
        if g(r) is not None: o[k] = g(r) - c
    if g('msl') is not None: o['msl'] = g('msl') / 100 - 1000
    return o
def ec(run, h, kind, num=None):
    D = f'{run:%Y%m%d}/{run:%H}z/'; n = f'{run:%Y%m%d%H}0000-{h}h-'
    p = D + {'ifs': 'ifs/0p25/oper/' + n + 'oper-fc', 'aifs': 'aifs-single/0p25/oper/' + n + 'oper-fc', 'ENS': 'ifs/0p25/enfo/' + n + 'enfo-ef', 'AIFS': 'aifs-ens/0p25/enfo/' + n + 'enfo-pf'}[kind]; raw = get([b + p + '.index' for b in EC])
    if raw is None: return {}
    W = {}
    for l in raw.decode().splitlines():
        if not l.strip(): continue
        x = json.loads(l); k, lv = x['param'], x.get('levelist')
        if num is not None and str(x.get('number', '')) != str(num): continue
        if x['levtype'] == 'pl' and k in ('t', 'u', 'v', 'r', 'q', 'gh', 'z') and int(lv) in LEV: W[(k, int(lv))] = (x['_offset'], x['_offset'] + x['_length'] - 1)
        elif x['levtype'] == 'sfc' and k in ('2t', '10u', '10v', 'msl'): W[(k, None)] = (x['_offset'], x['_offset'] + x['_length'] - 1)
    if any(k == 'q' for k, _ in W): W = {k: v for k, v in W.items() if k[0] != 'r'}
    if any(k == 'gh' for k, _ in W): W = {k: v for k, v in W.items() if k[0] != 'z'}
    return {k: decode(b) for k, r in W.items() if (b := get([m + p + '.grib2' for m in EC], r))}
NM = {'TMP': 't', 'UGRD': 'u', 'VGRD': 'v', 'RH': 'r', 'HGT': 'gh'}
def ncep(run, h, num=None):
    u = f'https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.{run:%Y%m%d}/{run:%H}/atmos/gfs.t{run:%H}z.pgrb2.0p25.f{h:03d}' if num is None else f'https://noaa-gefs-pds.s3.amazonaws.com/gefs.{run:%Y%m%d}/{run:%H}/atmos/pgrb2ap5/{num}.t{run:%H}z.pgrb2a.0p50.f{h:03d}'
    raw = get([u + '.idx']); W = {}
    if raw is None: return {}
    L = [l.split(':') for l in raw.decode().splitlines() if l]
    for i, x in enumerate(L):
        a = int(x[1]); b = int(L[i + 1][1]) - 1 if i + 1 < len(L) else None; m = re.fullmatch(r'(\d+) mb', x[4]); k = None
        if m and int(m[1]) in LEV and x[3] in NM: k = (NM[x[3]], int(m[1]))
        elif (x[3], x[4]) in (('TMP', '2 m above ground'), ('UGRD', '10 m above ground'), ('VGRD', '10 m above ground')): k = ({'TMP': '2t', 'UGRD': '10u', 'VGRD': '10v'}[x[3]], None)
        elif x[3] == 'PRMSL': k = ('msl', None)
        if k and b and k not in W: W[k] = (a, b)
    return {k: decode(b) for k, r in W.items() if (b := get([u], r))}
KEYS = [f'{k}{l}' for k in VAR for l in LEV] + list(SFC); base = lambda k: k if k in K else k[0]
def collect(run, member=None):
    """{model: array (lead, quantity, lat, lon) int16}"""
    def one(q):
        m, h = q
        try: F = ec(run, h, m) if m in ('ifs', 'aifs') else ncep(run, h) if m == 'gfs' else (ncep(run, h, member.split()[1]) if member.split()[0] == 'GEFS' else ec(run, h, member.split()[0], member.split()[1]))
        except Exception as e: log(run.date(), m, h, repr(e)[:120]); F = {}
        return q, [finish({k: v[i] for k, v in F.items()}) for i in (0, 1)]
    J = [(m, h) for m in MODELS if m != 'mvfs' or member for h in LEAD if not (m == 'mvfs' and h == 0)]; o = {}
    with cf.ThreadPoolExecutor(8) as ex:
        for (m, h), F in ex.map(one, J):
            A = o.setdefault(m, np.full((len(LEAD), len(KEYS), LA.size, LO.size), BAD, np.int16))
            B = o.setdefault(m + '_w', np.full((len(LEAD), len(WK), WLA.size, WLO.size), BAD, np.int16)); enc = lambda k, v: np.where(np.isfinite(v), np.clip(np.round(v * K[base(k)]), -32767, 32767), BAD)
            for k, v in F[1].items():
                if k in WK: B[LEAD.index(h), WK.index(k)] = enc(k, v)
            for k, v in F[0].items(): A[LEAD.index(h), KEYS.index(k)] = enc(k, v)
    return o
def official():
    """(run, member) of the last maps of the official member"""
    try: I = json.loads(get(['https://raw.githubusercontent.com/massimilianovitulli/stagionale/synopmv/index.json?t=%d' % time.time()])); return dt.datetime.strptime(I['run'], '%Y-%m-%dT%HZ'), (I.get('off') or {}).get('member')
    except Exception as e: log('membro ufficiale', repr(e)[:100]); return None, None
def gather(d, days):
    os.makedirs(d, exist_ok=True); orun, mem = official(); log('membro ufficiale', orun, mem); t0 = time.time(); lim = float(os.environ.get('CUBO_MIN', 90)) * 60; n = 0
    if not days: now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None); days = [f'{now - dt.timedelta(days=k):%Y%m%d}' for k in range(4)]
    done = set((os.environ.get('CUBO_FATTI') or '').split())
    for x in days:
        run = dt.datetime.strptime(x, '%Y%m%d'); m = mem if orun == run else None; f = f'{d}/cubo_{x}.npz'
        if x in done and (not m or x in (os.environ.get('CUBO_MEMBRO') or '').split()): continue      # the official member is known only for the last run: that day is done again when it arrives
        if time.time() - t0 > lim: log('tempo finito prima di', x); break
        o = collect(run, m); full = {k: round(float((v[:, :, 0, 0] != BAD).mean()), 2) for k, v in o.items() if not k.endswith('_w')}; log(x, 'pieni', full, 'membro', m, round(time.time() - t0), 's')
        if sum(v > .8 for k, v in full.items() if k != 'mvfs') < 2: continue
        np.savez_compressed(f, member=str(m or ''), keys=np.array(KEYS), lead=np.array(LEAD), lat=LA, lon=LO, wlat=WLA, wlon=WLO, wkeys=np.array(WK), **o); n += 1
    log('giorni salvati', n); return n
MEANS = ('mvfs', 'ens', 'aifs', 'gefs')
def truths(D, truth):
    fl = lambda a: np.where(a == BAD, np.nan, a.astype(np.float32)); T = {}
    for t, z in D.items():
        A = [fl(z[m][0]) for m in ('ifs', 'gfs') if m in z.files and (truth == 'media' or truth == m)]
        if len(A) == (2 if truth == 'media' else 1): T[t] = np.mean(A, 0)
    return T
def load(d): return {dt.datetime.strptime(f[-12:-4], '%Y%m%d'): np.load(f) for f in sorted(glob.glob(f'{d}/cubo_*.npz'))}
def rms(X, T): e = (X - T) ** 2; ok = np.isfinite(e); w = np.cos(np.radians(LA))[:, None] * ok; s = w.sum((1, 2)); return np.where(s > 0, (np.where(ok, e, 0) * w).sum((1, 2)) / np.maximum(s, 1e-9), np.nan)
def mean_scores(D, arch, truth='media'):
    """the same for the means of the ensembles, from the archive of the members"""
    try: import sysw; W = lambda h: sysw.weights(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'sysw.json'), h)
    except Exception: W = lambda h: {}
    T = truths(D, truth); S = {}
    for h in (168, 192, 240):
        S[h] = {}
        for p in sorted(glob.glob(f'{arch}/20????????')):
            t = dt.datetime.strptime(os.path.basename(p), '%Y%m%d%H'); v = t + dt.timedelta(hours=h); f = f'{p}/f{h:03d}.npz'
            if v not in T or not os.path.exists(f): continue
            z = np.load(f); i = np.searchsorted(z['lat1'], LA); j = np.searchsorted(z['lon1'], LO); X = {}
            for m in ('ens', 'aifs', 'gefs'):
                if f'z500_{m}_mean' not in z.files: continue
                A = np.full((len(KEYS), LA.size, LO.size), np.nan, np.float32)
                for k, c in (('z500', lambda a: a), ('t850', lambda a: a / 10 * K['t']), ('msl', lambda a: (a / 10 - 1000) * K['msl'])): a = z[f'{k}_{m}_mean'].astype(np.float32); a[a == BAD] = np.nan; A[KEYS.index(k)] = c(a[i][:, j])
                X[m] = A
            if len(X) < 3: continue
            w = W(h); w = np.array([w.get(m, 1 / 3) for m in X]); X['mvfs'] = np.tensordot(w / w.sum(), np.stack(list(X.values())), 1)
            for m, A in X.items(): S[h].setdefault(m, {})[t] = rms(A, T[v])
    return S
# ---- the lows of the Mediterranean, the hardest thing for Europe: seen or not, how far, how deep. A mean error hides them
AREAS = {'ligure': (42., 45.5, 6.5, 12.), 'mediterraneo': (34., 46., -4., 36.)}      # the second one without the first
def km(a, b): return 111.2 * np.hypot(a[0] - b[0], (a[1] - b[1]) * np.cos(np.radians((a[0] + b[0]) / 2)))
def lows(P, deep=2.0):
    """closed lows of a pressure field (hPa) over the Mediterranean: [(lat, lon, hPa)], deepest first: a minimum at least `deep` hPa under the mean of the points 300-450 km away. The place is refined between the points with a parabola"""
    if not np.isfinite(P).all(): return []
    y, x = np.meshgrid(LA, LO, indexing='ij'); o = []
    for i in range(1, LA.size - 1):
        for j in range(1, LO.size - 1):
            if not (34 <= LA[i] <= 46 and -4 <= LO[j] <= 36) or P[i, j] > P[i - 1:i + 2, j - 1:j + 2].min(): continue
            d = km((LA[i], LO[j]), (y, x)); r = (d > 300) & (d < 450)
            if P[r].mean() - P[i, j] < deep: continue
            f = lambda a, b, c: 0. if a - 2 * b + c <= 0 else float(np.clip(.5 * (a - c) / (a - 2 * b + c), -.5, .5)); o.append((LA[i] + f(P[i - 1, j], P[i, j], P[i + 1, j]), LO[j] + f(P[i, j - 1], P[i, j], P[i, j + 1]), float(P[i, j])))
    o.sort(key=lambda q: q[2]); k = []
    for q in o:
        if all(km(q, w) > 300 for w in k): k.append(q)
    return k
inside = lambda q, a: (lambda b: b[0] <= q[0] <= b[1] and b[2] <= q[1] <= b[3])(AREAS[a]) and (a == 'ligure' or not inside(q, 'ligure'))
def low_scores(d, truth='media', near=500.):
    """{area: {hours: {model: {casi, visti, falsi, km, hPa}}}}: cases = lows of the analysis; seen = the model has one within 500 km; false = lows of the model with none of the analysis within 500 km"""
    D = load(d); T = truths(D, truth); i0 = KEYS.index('msl'); L = {t: lows(a[i0] / K['msl'] + 1000) for t, a in T.items()}; o = {}
    for a in AREAS:
        for i, h in enumerate(LEAD):
            if not h: continue
            for t, z in D.items():
                v = t + dt.timedelta(hours=h)
                if v not in L: continue
                for m in MODELS:
                    if m not in z.files: continue
                    P = z[m][i][i0].astype(np.float32)
                    if (P == BAD).any(): continue
                    G = lows(P / K['msl'] + 1000); r = o.setdefault(a, {}).setdefault(h, {}).setdefault(m, dict(giorni=0, casi=0, visti=0, falsi=0, km=[], hPa=[])); r['giorni'] += 1
                    for q in (q for q in L[v] if inside(q, a)):
                        r['casi'] += 1; g = min(G, key=lambda w: km(q, w), default=None)
                        if g and km(q, g) <= near: r['visti'] += 1; r['km'].append(float(km(q, g))); r['hPa'].append(g[2] - q[2])
                    r['falsi'] += sum(1 for g in G if inside(g, a) and all(km(q, g) > near for q in L[v]))
    for A in o.values():
        for H in A.values():
            for r in H.values(): r['km'] = round(float(np.mean(r['km']))) if r['km'] else None; r['hPa'] = round(float(np.mean(r['hPa'])), 1) if r['hPa'] else None
    return o
def scores(d, truth='media'):
    """{quantity: {lead: {model: rmse, n: days}}} on the days that all the models have; persistence = the atmosphere of the start"""
    D = load(d)
    fl = lambda a: np.where(a == BAD, np.nan, a.astype(np.float32)); T = truths(D, truth); S = {}
    for i, h in enumerate(LEAD):
        if h: S[h] = {}
        for t, z in D.items():
            v = t + dt.timedelta(hours=h)
            if not h or v not in T: continue
            for m in MODELS + ('fermo',):
                X = T.get(t) if m == 'fermo' else fl(z[m][i]) if m in z.files else None
                if X is None: continue
                S[h].setdefault(m, {})[t] = rms(X, T[v])
    return S
def table(S, need):
    """root mean square errors over the days in common of the models in `need`"""
    o = {}
    for h, M in S.items():
        if any(m not in M for m in need): continue
        days = sorted(set.intersection(*[set(M[m]) for m in need]))
        if not days: continue
        o[h] = {'n': len(days), **{m: {k: round(float(np.sqrt(np.nanmean([M[m][t][i] for t in days]))) / K[base(k)], 3) for i, k in enumerate(KEYS) if np.isfinite([M[m][t][i] for t in days]).any()} for m in need + ('fermo',) if m in M and all(t in M[m] for t in days)}}
    return o
def main_scores(d, out, arch=None):
    o = {'made': int(time.time()), 'units': {'t': '°C', 'u': 'm/s', 'v': 'm/s', 'q': 'g/kg', 'z': 'm', 't2': '°C', 'u10': 'm/s', 'v10': 'm/s', 'msl': 'hPa'}, 'truth': {}}
    for tr in ('media', 'ifs', 'gfs'):
        S = scores(d, tr); o['truth'][tr] = {'tre': table(S, ('ifs', 'aifs', 'gfs')), 'quattro': table(S, MODELS), 'medie': table(mean_scores(load(d), arch, tr), MEANS) if arch else {}}
    o['minimi'] = low_scores(d); json.dump(o, open(out, 'w'), separators=(',', ':')); X = o['truth']['media']
    for g in ('tre', 'quattro', 'medie'):
        for h, r in X[g].items(): log(g, f'+{h // 24} g', 'giorni', r['n'], {m: (r[m].get('z500'), r[m].get('t850'), r[m].get('msl')) for m in r if m != 'n'})
def report(d, out, arch=None):
    main_scores(d, out, arch)
    for a, A in json.load(open(out))['minimi'].items():
        for h, H in A.items(): log('minimi', a, f'+{int(h) // 24} g', {m: (r['casi'], r['visti'], r['falsi'], r['km'], r['hPa']) for m, r in H.items()})
def test():
    import tempfile; d = tempfile.mkdtemp(); ok = []; c = lambda t, x: (ok.append(bool(x)), print('ok ' if x else 'NO ', t)); rng = np.random.default_rng(1); T = {k: 100 * rng.standard_normal((len(KEYS), LA.size, LO.size)) for k in range(12)}
    for k in range(10):
        o = {m: np.full((len(LEAD), len(KEYS), LA.size, LO.size), BAD, np.int16) for m in MODELS}
        for m, e in (('ifs', 10), ('aifs', 8), ('gfs', 14), ('mvfs', 11)):
            for i, h in enumerate(LEAD[:4]):
                if k + h // 24 < 12: o[m][i] = np.round(T[k + h // 24] + (e * h / 24 * rng.standard_normal(T[0].shape) if h else 0))
        np.savez_compressed(f'{d}/cubo_202701{k + 1:02d}.npz', **o)
    X = table(scores(d), MODELS); c('days at +1', X[24]['n'] == 9); c('error +1 of ifs 10 codes', abs(X[24]['ifs']['z500'] - 10) < .3); c('error grows', X[72]['aifs']['z500'] > 2.8 * X[24]['aifs']['z500']); c('order', X[48]['aifs']['msl'] < X[48]['ifs']['msl'] < X[48]['mvfs']['msl'] < X[48]['gfs']['msl']); c('persistence', X[24]['fermo']['z500'] > 100)
    a_ = tempfile.mkdtemp(); la, lo = np.arange(20, 73.), np.arange(-80, 46.)
    for k in range(2):
        q = f'{a_}/202701{k + 1:02d}00'; os.makedirs(q); O = {'lat1': la, 'lon1': lo}; i0, j0 = np.searchsorted(la, 34), np.searchsorted(lo, -12)
        for m, b in (('ens', 3), ('aifs', -3), ('gefs', 6)):
            for v in ('z500', 't850', 'msl'): A = np.full((la.size, lo.size), BAD, np.int16); A[i0:, j0:][:, :LO.size][:, :A[i0:, j0:].shape[1]] = np.round((T[k + 7][KEYS.index(v)] / K[base(v)] * (1 if v == 'z500' else 10) + (10000 if v == 'msl' else 0) + b)[:, :A[i0:, j0:].shape[1]]); O[f'{v}_{m}_mean'] = A
        np.savez(f'{q}/f168.npz', **O)
    Y = table(mean_scores(load(d), a_), MEANS); c('means: ENS 3 m, GEFS 6 m, MVFS 2 m', abs(Y[168]['ens']['z500'] - 3) < .3 and abs(Y[168]['gefs']['z500'] - 6) < .3 and abs(Y[168]['mvfs']['z500'] - 2) < .4 and abs(Y[168]['ens']['msl'] - .3) < .06)
    y, x = np.meshgrid(LA, LO, indexing='ij'); B = lambda la0, lo0, dp: 1015 - dp * np.exp(-(km((la0, lo0), (y, x)) / 350) ** 2); q = lows(B(43.8, 8.7, 12)); c('one low, in its place', len(q) == 1 and km(q[0], (43.8, 8.7)) < 40 and inside(q[0], 'ligure')); c('flat field: none', lows(B(43.8, 8.7, 1)) == [])
    e_ = tempfile.mkdtemp()
    for k, (la0, lo0) in enumerate(((44, 9), (44, 9), (39, 5))):
        o = {m: np.full((len(LEAD), len(KEYS), LA.size, LO.size), BAD, np.int16) for m in ('ifs', 'gfs')}
        for m in o: o[m][0] = 0; o[m][0][KEYS.index('msl')] = np.round((B(la0, lo0, 12) - 1000) * K['msl'])
        o['ifs'][1] = 0; o['ifs'][1][KEYS.index('msl')] = np.round((B(43, 9, 10) - 1000) * K['msl']); np.savez(f'{e_}/cubo_202701{k + 1:02d}.npz', **o)
    r = low_scores(e_); g = r['ligure'][24]['ifs']; c('seen at 111 km, one false', (g['casi'], g['visti'], g['falsi']) == (1, 1, 1) and abs(g['km'] - 111) < 25 and 1 < g['hPa'] < 3); c('missed', r['mediterraneo'][24]['ifs']['casi'] == 1 and r['mediterraneo'][24]['ifs']['visti'] == 0)
    c('humidity 20 °C 50% 1000 hPa 7.3 g/kg', abs(hum(20., 50., 1000.) - 7.26) < .1); print(sum(ok), 'su', len(ok)); return all(ok)
if __name__ == '__main__':
    a = sys.argv[1]
    if a == 'test': sys.exit(0 if test() else 1)
    if a == 'raccogli': gather(sys.argv[2], sys.argv[3:])
    if a == 'errori': report(*sys.argv[2:5])

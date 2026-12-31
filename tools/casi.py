"""Past events of Deep Dive ("Caso reale") as maps of MV Deep: every 3 hours, same letters and codes as tools/fchd.py, one folder per event on the branch "casi" (app: fc3.js, F3.caso).
The fields come from the open archive of Open-Meteo on AWS (forecasts of the first hours of every run, one after the other; CC BY 4.0), read straight from the files: no limit of calls.
python tools/casi.py OUT [id ...]"""
import os, sys, json, time, math, datetime as dt, concurrent.futures as cf
import numpy as np
from scipy import ndimage
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import fc3, fcw
from fchd import hailrisk
UTC = dt.timezone.utc; T0 = dt.datetime(1970, 1, 1); log = lambda *a: print('[casi]', *a, flush=True)
# model: name, credit, km, hours in a file, box of the grid (lat0, lon0, step) for the plain grids; HRRR and HRDPS have projections of their own
MOD = {'d2': ('dwd_icon_d2', 'ICON-D2 · DWD', 2, 121, (43.18, -3.94, .02)), 'eu': ('dwd_icon_eu', 'ICON-EU · DWD', 7, 193, (29.5, -23.5, .0625)), 'i2': ('italia_meteo_arpae_icon_2i', 'ICON-2I · ItaliaMeteo-ARPAE', 2, 96, (33.7, 3., (.02, .025))), 'gl': ('dwd_icon', 'ICON · DWD', 13, 253, (-90., -180., .125)),
       'hr': ('ncep_hrrr_conus', 'HRRR · NOAA', 3, 145, None), 'hd': ('cmc_gem_hrdps', 'HRDPS · ECCC', 2.5, 84, None), 'jm': ('jma_msm', 'MSM · JMA', 5, 114, (22.4, 120., (.05, .0625)))}
# event: model, first day, days, box W S E N, step of the picture
CASI = {
 'chinook': ('hd', '2026-03-16', 3, (-119., 46.5, -107., 53.), .03), 'cierzo': ('eu', '2026-02-13', 3, (-4., 39., 5., 44.), .04), 'santaana': ('hr', '2026-10-15', 3, (-121.5, 32., -113.5, 37.5), .03), 'pampero': ('gl', '2026-09-20', 3, (-70., -42., -50., -28.), .08),
 'zonda': ('gl', '2025-06-14', 3, (-73., -36., -63., -28.), .06), 'meltemi': ('eu', '2026-07-29', 3, (21., 33.5, 31., 42.), .05), 'levante': ('eu', '2025-04-10', 3, (-9., 34., 0., 38.5), .04), 'scirocco': ('eu', '2025-03-13', 3, (7., 35.5, 20., 46.5), .045),
 'jpsnow': ('jm', '2026-01-26', 3, (128., 33., 146., 45.5), .07), 'foehn': ('d2', '2025-10-23', 2, (5., 43.2, 12., 48.), .025), 'bora': ('d2', '2025-12-23', 3, (11.5, 43.2, 17.5, 47.), .025), 'maestrale': ('eu', '2026-02-11', 3, (4., 37.5, 13., 44.5), .04),
 'mistral': ('eu', '2026-02-13', 3, (1.5, 40.5, 9., 46.), .035), 'garbino': ('i2', '2026-02-18', 3, (10.5, 39.5, 18.5, 45.), .03), 'nwsnow': ('d2', '2026-02-02', 3, (6.3, 43.2, 10.5, 46.8), .02), 'emsnow': ('d2', '2025-02-13', 2, (8.8, 43.2, 13., 46.), .02), 'ase': ('i2', '2026-01-05', 3, (11., 39.3, 19.5, 44.9), .03), 'les': ('hr', '2026-01-19', 3, (-91., 41., -73., 48.8), .05),
 'hail': ('d2', '2023-07-24', 1, (6.2, 43.7, 14.6, 47.), .02, 1), 'tornado_n': ('d2', '2023-07-21', 2, (6.2, 43.7, 14.6, 47.), .02, 1)}      # the last number: hours between two pictures (3 where it is missing)
import fsspec
from omfiles import OmFileReader
FS = fsspec.filesystem('s3', anon=True); FH = {}
def om(name, v, c, whole=False):
    """a file of the archive; whole = brought here in one piece (many small readings over the network take minutes)"""
    import urllib.request, urllib.error
    k = f'data/{name}/{v}/chunk_{c}.om'
    for q in range(4):
        try:
            if k not in FH:
                if not whole: FH[k] = OmFileReader.from_fsspec(FS, 'openmeteo/' + k) if FS.exists('openmeteo/' + k) else None
                else:
                    p = '/tmp/om_' + k.replace('/', '_')
                    try: urllib.request.urlretrieve('https://openmeteo.s3.amazonaws.com/' + k, p); FH[k] = OmFileReader(p)
                    except urllib.error.HTTPError as e:
                        if e.code not in (403, 404): raise
                        FH[k] = None
            return FH[k]
        except Exception as e: err = e; time.sleep(2 + 3 * q)
    raise err
def sub(m, v, t0, nh, J, I):
    """hours t0 .. t0+nh-1 of the variable v in the window J x I (slices) of the grid of m; None if the archive does not have it"""
    name, _, _, L, _ = MOD[m]; h0 = int((t0 - T0).total_seconds() // 3600); out = None
    for c in range(h0 // L, (h0 + nh - 1) // L + 1):
        f = om(name, v, c, True)
        if f is None: return None
        a, b = max(h0, c * L), min(h0 + nh, (c + 1) * L); two = len(f.shape) == 2; ny, nx = (746, 1215) if two else f.shape[:2]; j1, i1 = min(J[1], ny), min(I[1], nx); d = np.asarray(f[:, a - c * L:b - c * L], np.float32).reshape(ny, nx, -1)[J[0]:j1, I[0]:i1] if two else np.asarray(f[J[0]:j1, I[0]:i1, a - c * L:b - c * L], np.float32); out = d if out is None else np.concatenate([out, d], 2)
    return out
def place(m, LAT, LON):
    """fractional row and column of every point of the picture in the grid of the model (south first)"""
    LO, LA = np.meshgrid(LON, LAT); g = MOD[m][4]
    if g: sy, sx = g[2] if isinstance(g[2], tuple) else (g[2], g[2]); return (LA - g[0]) / sy, (LO - g[1]) / sx
    R = 6371229.; r = np.radians
    if m == 'hr':
        n = math.sin(r(38.5)); F = math.cos(r(38.5)) * math.tan(math.pi / 4 + r(38.5) / 2) ** n / n; rho = lambda la: R * F / np.tan(np.pi / 4 + r(la) / 2) ** n; p = lambda la, lo: (rho(la) * np.sin(n * r(lo + 97.5)), -rho(la) * np.cos(n * r(lo + 97.5))); x0, y0 = p(21.138, -122.72); x, y = p(LA, LO); return (y - y0) / 3000, (x - x0) / 3000
    import pyproj
    rl, ra = pyproj.Transformer.from_crs('+proj=longlat +R=6371229 +no_defs', '+proj=ob_tran +o_proj=longlat +o_lat_p=36.0885 +o_lon_p=0 +lon_0=245.305 +R=6371229 +no_defs', always_xy=True).transform(LO, LA); return (ra + 12.302501) / .0225, (rl + 14.82122) / .0225
def cerca():
    """the snowiest days of the archive at a few places, to choose the events"""
    P = {'nwsnow Cuneo': ('eu', 44.4, 7.55), 'nwsnow Savonese': ('eu', 44.42, 8.2), 'emsnow Pavullo': ('eu', 44.33, 10.83), 'emsnow Parma': ('eu', 44.75, 10.3), 'ase Altamura': ('eu', 40.83, 16.55), 'ase Campobasso': ('eu', 41.56, 14.66), 'ase Ancona int': ('eu', 43.35, 13.), 'les Buffalo': ('hr', 42.75, -78.8), 'les Watertown': ('hr', 43.75, -75.9), 'les Keweenaw': ('hr', 47., -88.6)}
    R = {'eu': range(2425, 2586), 'hr': range(3228, 3447)}
    for n, (m, la, lo) in P.items():
        y, x = [int(round(float(q[0, 0]))) for q in place(m, np.array([la]), np.array([lo]))]; L = MOD[m][3]
        def one(c):
            try: f = om(MOD[m][0], 'snowfall_water_equivalent', c); return np.asarray(f[y:y + 1, x:x + 1, :]).ravel()[:L]
            except Exception: return np.full(L, np.nan)
        with cf.ThreadPoolExecutor(20) as ex: s = np.concatenate(list(ex.map(one, R[m])))
        h0 = R[m][0] * L; k = (-h0) % 24; s = s[k:]; D = np.nansum(s[:s.size // 24 * 24].reshape(-1, 24), 1); o = np.argsort(-D)[:7]; print('@@', n, [(str((T0 + dt.timedelta(hours=h0 + k + int(i) * 24)).date()), round(float(D[i]), 1)) for i in o], flush=True)
def ridges(u, v, st, la0):
    """lines where the winds near the ground meet: convergence of the wind smoothed over about 12 km, the longest bands as a few points each"""
    ky = st * 111200; kx = ky * math.cos(math.radians(la0)); sg = 12000 / ky; f = lambda a: ndimage.gaussian_filter(np.nan_to_num(a), sg); C = -(np.gradient(f(u), axis=1) / kx + np.gradient(f(v), axis=0) / ky); b = int(3 * sg) + 1; C[:b] = C[-b:] = 0; C[:, :b] = C[:, -b:] = 0
    L, n = ndimage.label(C > 9e-5); out = []
    for k in range(1, n + 1):
        y, x = np.nonzero(L == k)
        if y.size < 25: continue
        w = C[y, x]; X = np.c_[x * kx, y * ky]; m = (X * w[:, None]).sum(0) / w.sum(); Z = X - m; e, V = np.linalg.eigh((Z * w[:, None]).T @ Z / w.sum()); s_, p = Z @ V[:, 1], Z @ V[:, 0]; ln = np.ptp(s_)
        if ln < 70000 or e[0] > .16 * e[1]: continue
        q = np.linspace(s_.min(), s_.max(), int(min(14, max(4, ln / 18000)))); h = ln / len(q); c = np.array([(p * w * np.exp(-((s_ - i) / h) ** 2)).sum() / (w * np.exp(-((s_ - i) / h) ** 2)).sum() for i in q]); Q = m + np.outer(q, V[:, 1]) + np.outer(c, V[:, 0]); out.append((w.sum() * ky * kx, [[round(float(i / kx), 1), round(float(j / ky), 1)] for i, j in Q]))
    return [q for _, q in sorted(out, key=lambda z: -z[0])[:7]]
def spots(A, thr, sep, n):
    """the strongest cells of A over thr, not nearer than sep cells to each other"""
    M = ndimage.maximum_filter(A, 2 * sep + 1); y, x = np.nonzero((A >= thr) & (A == M)); o = np.argsort(-A[y, x]); Q = []
    for i in o:
        if len(Q) < n and not any(abs(y[i] - a) <= sep and abs(x[i] - b) <= sep for a, b, _ in Q): Q.append((int(y[i]), int(x[i]), float(A[y[i], x[i]])))
    return Q
def cores(W, VO, UH, R, st, la0, seen=None):
    """the points of strong convection of an hour: [row, col, level, speed of the updraught, rotation]. Level 1 = strong updraught (8 m/s and more), 2 = with rotation, 3 = strong rotation.
    W = strongest updraught (m/s), VO = rotation (1/s; of the updraught where the model gives it, of the wind at 10 m in the archive), UH = updraught helicity 2-5 km (m2/s2) or None. The limits of the helicity (50 and 120) come from the American studies on models with cells of 3 km: to be checked on the Italian storms. In the archive the rotation is only that of the wind at 10 m, smoothed: 12 and 16 ten-thousandths are the top 3 % of the cores of 21-22 July 2023"""
    n = max(1, int(round(6000 / (st * 111200)))); vo = ndimage.maximum_filter(np.abs(np.nan_to_num(VO)), 2 * n + 1); uh = ndimage.maximum_filter(np.abs(np.nan_to_num(UH)), 2 * n + 1) if UH is not None else None; out = []
    for a, b, w in spots(np.where(np.nan_to_num(R) >= .5, np.nan_to_num(W), 0), 8., max(3, int(round(15000 / (st * 111200)))), 40):
        q = float(vo[a, b]); h = float(uh[a, b]) if uh is not None else None; lv = (3 if h >= 120 else 2 if h >= 50 else 1) if h is not None else (3 if q >= .0016 and w >= 14 else 2 if q >= .0012 else 1); out.append([a, b, lv, round(w), round(h) if h is not None else round(q * 1e4)])
    return out
def follow(S, st, B, sp=95.):
    """where every core goes: the nearest one of the hour after that lies on a path like that of the others (sp = fastest speed, km/h); else the mean path of the hour. Adds east and north speed in km/h"""
    N = sorted(S); kx = 111.2 * math.cos(math.radians((B[1] + B[3]) / 2)) * st; ky = 111.2 * st; last = (35., 12.)
    for i, n in enumerate(N):
        nx = S[N[i + 1]] if i + 1 < len(N) else []; V = []
        for c in S[n]:
            D = [((d[1] - c[1]) * kx, (d[0] - c[0]) * ky) for d in nx]; D = [v for v in D if math.hypot(v[0] - last[0], v[1] - last[1]) < 45 and math.hypot(*v) < sp]; V.append(min(D, key=lambda v: math.hypot(v[0] - last[0], v[1] - last[1])) if D else None)
        G = [v for v in V if v]; mean = tuple(np.median(np.array(G), 0)) if G else last; last = (.5 * last[0] + .5 * float(mean[0]), .5 * last[1] + .5 * float(mean[1]))
        S[n] = [[round(B[0] + c[1] * st, 2), round(B[1] + c[0] * st, 2), c[2], c[3], c[4], int(round((v or mean)[0])), int(round((v or mean)[1]))] for c, v in zip(S[n], V)]
    return S
def one(out, i):
    m, day, days, B, st = CASI[i][:5]; dh = CASI[i][5] if len(CASI[i]) > 5 else 3; t0 = dt.datetime.fromisoformat(day); nh = days * 24 + 1; LAT, LON = np.arange(B[1], B[3] + st / 2, st), np.arange(B[0], B[2] + st / 2, st); y, x = place(m, LAT, LON)
    J = (max(0, int(y.min()) - 2), int(y.max()) + 4); I = (max(0, int(x.min()) - 2), int(x.max()) + 4); K = np.stack([y - J[0], x - I[0]]); fc3.OUT = fcw.OUT = o = f'{out}/{i}'; os.makedirs(o, exist_ok=True)
    def get(v):
        a = sub(m, v, t0 - dt.timedelta(hours=1), nh + 1, J, I)
        if a is None: log(i, 'manca', v); return None
        if not np.isfinite(a).any(): log(i, 'vuoto', v); return None
        sg = max(0, .45 * (st / {'d2': .02, 'eu': .0625, 'i2': .02, 'gl': .125, 'hr': .03, 'hd': .0225, 'jm': .055}[m]) - .3); return np.stack([ndimage.map_coordinates(ndimage.gaussian_filter(np.nan_to_num(a[..., k]), sg) if sg else np.nan_to_num(a[..., k]), K, order=1, mode='constant', cval=np.nan) for k in range(a.shape[2])])      # hour, south-north, west-east
    N = ['temperature_2m', 'wind_gusts_10m', 'precipitation', 'snowfall_water_equivalent', 'cloud_cover_low', 'cloud_cover_mid', 'cloud_cover_high', 'freezing_level_height', 'cape', 'lightning_potential', 'updraft'] + (['wind_speed_10m', 'wind_direction_10m'] if m in ('i2', 'hd') else ['wind_u_component_10m', 'wind_v_component_10m'])
    with cf.ThreadPoolExecutor(6) as ex: V = dict(zip(N, ex.map(get, N)))
    if m in ('i2', 'hd'): d = np.radians(V['wind_direction_10m']); u, v = -V['wind_speed_10m'] * np.sin(d), -V['wind_speed_10m'] * np.cos(d)
    else: u, v = V['wind_u_component_10m'], V['wind_v_component_10m']
    T, G, R, S, Z, CP, LP = (V[k] for k in ('temperature_2m', 'wind_gusts_10m', 'precipitation', 'snowfall_water_equivalent', 'freezing_level_height', 'cape', 'lightning_potential')); has, ev = {}, {}
    if S is None and R is not None: S = R * np.clip((2 - T) / 1.5, 0, 1)
    ok = np.isfinite(T).any(0); e = max(2, int(.25 / st)); edge = np.minimum(np.minimum(np.arange(ok.shape[0])[:, None], np.arange(ok.shape[0])[::-1, None]), np.minimum(np.arange(ok.shape[1]), np.arange(ok.shape[1])[::-1])); fcw.pack('mask', (np.where(ndimage.binary_erosion(ok, iterations=2, border_value=1), np.clip((edge + 1) / e, 0, 1), 0) * 254)[::-1])
    acc = lambda A, k, f: f(np.nan_to_num(A[max(1, k - dh + 1):k + 1]), 0)
    W, ST = V['updraft'] if dh == 1 else None, {}
    for k in range(1 + dh, nh + 1, dh):      # index 1 = t0
        t = t0 + dt.timedelta(hours=k - 1); n = f'{t:%Y%m%d%H}'; L, X = {'t': T[k]}, {}; r = sn = None
        if R is not None:
            r = acc(R, k, np.sum); sn = np.minimum(acc(S, k, np.sum), r); X['r'] = fcw.rgbr(150)(r, sn, np.zeros_like(r), (T[k] < .8).astype(np.float32)); L['n'] = fc3.fresh(sn, np.minimum(np.nan_to_num(T[k]), 0))
        if G is not None: L['g'] = acc(G, k, np.max) * 3.6
        for a, q in (('l', 'low'), ('m', 'mid'), ('k', 'high')):
            if V['cloud_cover_' + q] is not None: X[a] = np.clip(V['cloud_cover_' + q][k], 0, 100) * 2.54
        if all(a in X for a in 'lmk'): X['q'] = 254 * (1 - (1 - X['l'] / 254) * (1 - X['m'] / 254) * (1 - .8 * X['k'] / 254))
        if Z is not None: X['z'] = np.clip(np.nan_to_num(Z[k]), 0, 6000) / 24
        if dh == 1 and all(a in X for a in 'lmk'): l_, m_, k_ = (X[a] / 254 for a in 'lmk'); X['c'] = (2. * l_ + 4.5 * m_ * np.clip(.3 + l_, 0, 1) + 5. * k_ * np.clip(m_, 0, 1)) * 15      # thickness of the clouds, estimated from the three layers: 1 = 1/15 km
        if dh == 1 and CP is not None and LP is not None: X['e'] = hailrisk(CP[k], LP[k], Z[k] if Z is not None else None, st) * 80
        X['i'] = (fcw.chill(T[k], np.hypot(u[k], v[k])) + 80) * 2; X['v'] = np.concatenate([v[k] * 2 + 128, u[k] * 2 + 128]); has[n] = fc3.regional('', n, L, X)
        if W is not None: KY = st * 111200; f1 = lambda a: ndimage.gaussian_filter(np.nan_to_num(a), .8); ST[n] = cores(W[k], np.gradient(f1(v[k]), axis=1) / (KY * math.cos(math.radians((B[1] + B[3]) / 2))) - np.gradient(f1(u[k]), axis=0) / KY, None, r, st, 0)
        E = {}; ln = ridges(u[k], v[k], st, (B[1] + B[3]) / 2)
        if ln: E['c'] = [[[round(B[0] + a * st, 2), round(B[1] + b * st, 2)] for a, b in q] for q in ln]
        P = []; sep = max(2, int(.16 / st))
        if LP is not None: P += [(a, b, 2) for a, b, _ in spots(acc(LP, k, np.max), 2., sep, 60)]
        if CP is not None and r is not None: P += [(a, b, 1) for a, b, _ in spots(np.where(r >= 1.2 * dh, acc(CP, k, np.max), 0), 250., sep, 60) if not any(abs(a - c) + abs(b - d) < 2 * sep for c, d, _ in P)]
        if P: E['p'] = [[round(B[0] + b * st, 2), round(B[1] + a * st, 2), c] for a, b, c in P]
        if G is not None: E['g'] = [[round(B[0] + b * st, 2), round(B[1] + a * st, 2), int(round(c))] for a, b, c in spots(ndimage.uniform_filter(L['g'], 3), 60., max(3, int(.045 * (B[2] - B[0]) / st)), 26)]
        if E: ev[n] = E
    if ST:
        for n, q in follow(ST, st, B).items():
            if q: ev.setdefault(n, {})['x'] = q
    json.dump({'v': 2, 'made': int(time.time() * 1000), 'msk': 'mask', 'run': day.replace('-', '') + '00', 'src': MOD[m][1], 'km': MOD[m][2], 'dh': dh, 'box': B, 'g': [round(B[0] - st / 2, 4), round(LON.size * st, 4), round(float(LAT[-1]) + st / 2, 4), round(LAT.size * st, 4)], 'w': LON.size, 'h': LAT.size, 'has': has, 'ev': ev}, open(o + '/index.json', 'w'), separators=(',', ':'))
    log(i, len(has), 'momenti', next(iter(has.values())), round(sum(os.path.getsize(f'{o}/{f}') for f in os.listdir(o)) / 1e6, 1), 'MB')
    # what happened, for the texts of the page: the strongest gusts and the series at a few towns
    try: C = json.load(open(os.path.join(HERE, '..', 'data', 'premium.json')))['maps'].get(i, {}).get('towns') or []
    except Exception: C = []
    if G is not None: q = np.nanmax(G, 0); y_, x_ = np.unravel_index(np.nanargmax(q), q.shape); log(i, 'raffica massima', round(float(q[y_, x_] * 3.6)), 'km/h a', round(float(LAT[y_]), 2), round(float(LON[x_]), 2), t0 + dt.timedelta(hours=int(np.nanargmax(G[:, y_, x_])) - 1))
    for c in C[:14]:
        a, b = int(round((c[2] - B[1]) / st)), int(round((c[1] - B[0]) / st))
        if not (0 <= a < LAT.size and 0 <= b < LON.size): continue
        log(i, '  ', c[0], 'T', [round(float(q)) for q in T[1::6, a, b]], 'raffiche', [round(float(q) * 3.6) for q in G[1::6, a, b]] if G is not None else '', 'dir', [int(q) for q in (np.degrees(np.arctan2(-u[1::6, a, b], -v[1::6, a, b])) + 360) % 360], 'mm', round(float(np.nansum(R[1:, a, b])), 1) if R is not None else '', 'neve mm', round(float(np.nansum(S[1:, a, b])), 1) if S is not None else '')
def main(out, ids):
    if ids == ['cerca']: cerca(); return
    bad = []
    for i in ids:
        t = time.time()
        try: one(out, i)
        except Exception as e:
            import traceback; traceback.print_exc(); bad.append(i)
        FH.clear(); [os.remove('/tmp/' + f) for f in os.listdir('/tmp') if f.startswith('om_data')]; log(i, 'secondi', round(time.time() - t))
    log('non riusciti', bad)
if __name__ == '__main__': main(sys.argv[1], sys.argv[2:] or list(CASI))

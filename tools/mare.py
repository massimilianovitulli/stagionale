"""Sea maps for the whole world, every 6 hours for 3 days. Output: folder with index.json and one grey PNG per moment (branch "mare").
Two grids: 'w' the world at 1/6 degree, 'e' the European seas at 0.1 x 0.05 degrees. Value = lo + (pixel-1)/253*(hi-lo); 0 = no data (ice, far inland).
  waves   world: NOAA GFS-Wave (1/6 degree from 15 S to 52.5 N, 0.25 beyond); Europe: DWD EWAM, 5 km; German coasts and the Baltic entrance: DWD CWAM, 1 km
  period  world: DWD GWAM 0.25; Europe: EWAM (mean period)
  wind    world: NOAA GFS 0.25; Europe: DWD ICON-EU, about 7 km (10 m wind and gusts)
  water   NOAA OISST v2.1 (temperature and difference from the 1991-2020 mean), 0.25 degrees
Along the shore the value is that of the nearest sea cell of the model, carried a few cells inland (the app draws the land over it).
Usage: python tools/mare.py OUT [branch folder of the previous run]"""
import sys, os, io, re, bz2, json, time, threading, urllib.request, datetime as dt
from concurrent.futures import ThreadPoolExecutor
import numpy as np, eccodes as ec
from PIL import Image
from scipy import ndimage as nd
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True); T0 = time.time(); H1 = dt.timedelta(hours=1)
S3 = 'https://noaa-gfs-bdp-pds.s3.amazonaws.com/'; DW = 'https://opendata.dwd.de/weather/maritime/wave_models/'; IC = 'https://opendata.dwd.de/weather/nwp/v1/m/icon-eu/p/'
G = {'w': dict(lon0=-180.0, lat0=84.0, dx=1 / 6, dy=1 / 6, nx=2160, ny=972), 'e': dict(lon0=-10.5, lat0=66.0, dx=0.1, dy=0.05, nx=525, ny=720)}
LAY = {'wave': (0, 15.18), 'wper': (0, 25.3), 'wind': (0, 253), 'gust': (0, 253), 'sst': (-2, 34), 'ssta': (-6, 6)}
def log(*a): print(f'[mare {time.time() - T0:4.0f}s]', *a, flush=True)
def get(u, rng=None, tries=3):
    for k in range(tries):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Foreclime/1.0 (+https://foreclime.com)', **({'Range': f'bytes={rng[0]}-{rng[1]}'} if rng else {})}), timeout=90).read()
        except urllib.error.HTTPError as e:
            if e.code in (403, 404): return None
        except Exception: pass
        time.sleep(2 + 3 * k)
    return None
LK = threading.Lock()
def grib(b):
    if not b: return None
    if b[:3] == b'BZh': b = bz2.decompress(b)
    with LK:                                    # one at a time: the library is not safe between threads
        g = ec.codes_new_from_message(b)
        try:
            v = ec.codes_get_values(g).astype(np.float32); v[v == np.float32(ec.codes_get(g, 'missingValue'))] = np.nan; v[v > 9e3] = np.nan
            if ec.codes_get(g, 'gridType') != 'regular_ll': return v
            f = {k: ec.codes_get(g, q) for k, q in (('nx', 'Ni'), ('ny', 'Nj'), ('la', 'latitudeOfFirstGridPointInDegrees'), ('lo', 'longitudeOfFirstGridPointInDegrees'), ('la2', 'latitudeOfLastGridPointInDegrees'), ('dx', 'iDirectionIncrementInDegrees'), ('dy', 'jDirectionIncrementInDegrees'))}
        finally: ec.codes_release(g)
    a = v.reshape(f['ny'], f['nx']); f['la'], a = (f['la'], a) if f['la'] > f['la2'] else (f['la2'], a[::-1]); return a, f
def cen(g): return g['lon0'] + (np.arange(g['nx']) + .5) * g['dx'], g['lat0'] - (np.arange(g['ny']) + .5) * g['dy']
def put(q, r, glob=False):
    """model grid -> our grid: linear between sea cells only (land cells weigh nothing); empty where fewer than a quarter of the weight is sea"""
    if q is None: return None
    a, f = q; lo, la = cen(G[r]); jx = (lo - f['lo']) % 360 / f['dx']; iy = (f['la'] - la) / f['dy']
    if glob: a = np.concatenate([a, a[:, :2]], 1)
    ok = np.isfinite(a); J, I = np.meshgrid(jx, iy); w = nd.map_coordinates(ok.astype(np.float32), [I, J], order=1, mode='constant', cval=0); v = nd.map_coordinates(np.where(ok, a, 0), [I, J], order=1, mode='constant', cval=0)
    return np.where(w > .25, v / np.maximum(w, 1e-3), np.nan).astype(np.float32)
def nmax(L):
    L = [x for x in L if x is not None]
    if not L: return None
    m = L[0].copy()
    for x in L[1:]: m = np.fmax(m, x)
    return m
def inland(f, n):
    """carry the shore value inland n cells"""
    ok = np.isfinite(f); d, (i, j) = nd.distance_transform_edt(~ok, return_indices=True); g = f[i, j]; g[d > n] = np.nan; return g
def save(f, layer, r, k):
    lo, hi = LAY[layer]; e = np.where(np.isfinite(f), 1 + np.round((np.clip(np.nan_to_num(f), lo, hi) - lo) / (hi - lo) * 253), 0).astype(np.uint8); Image.fromarray(e, 'L').save(f'{OUT}/{layer}_{r}_{k}.png', optimize=False, compress_level=9)
# ---- moments: 12 pieces of 6 hours from midnight in Rome
from zoneinfo import ZoneInfo
NOW = dt.datetime.now(dt.timezone.utc); mid = NOW.astimezone(ZoneInfo('Europe/Rome')).replace(hour=0, minute=0, second=0, microsecond=0); FR = [mid + 6 * H1 * k for k in range(12)]
hours = lambda k: [FR[k].astimezone(dt.timezone.utc).replace(tzinfo=None) + H1 * h for h in range(7)]
now = NOW.replace(tzinfo=None)
runs = lambda step: [now.replace(hour=0, minute=0, second=0, microsecond=0) + dt.timedelta(hours=h) for h in range(24 - step, -49, -step) if now.replace(hour=0, minute=0, second=0, microsecond=0) + dt.timedelta(hours=h) <= now]
END = hours(11)[-1]
def newest(step, ok, what):
    L = []
    for r in runs(step):
        if ok(r): L.append(r)
        if len(L) and L[-1] <= hours(0)[0] or len(L) >= 5: break
    log(what, [f'{r:%d/%m %H}' for r in L]); return L
def pick(L, h): return next((r for r in L if r <= h), None)     # the newest run that already covers that hour
# ---- NOAA
IDX = {}
def idx(u):
    if u not in IDX: t = get(u + '.idx'); IDX[u] = [l.split(':') for l in t.decode().strip().split('\n')] if t else []
    return IDX[u]
def noaa(u, name, lev):
    L = idx(u)
    for i, l in enumerate(L):
        if l[3] == name and l[4] == lev: return grib(get(u, (int(l[1]), int(L[i + 1][1]) - 1 if i + 1 < len(L) else '')))
    return None
def gw(r, h, g): s = int((h - r).total_seconds() // 3600); return f'{S3}gfs.{r:%Y%m%d}/{r:%H}/wave/gridded/gfswave.t{r:%H}z.{g}.f{s:03d}.grib2'
def ga(r, h): s = int((h - r).total_seconds() // 3600); return f'{S3}gfs.{r:%Y%m%d}/{r:%H}/atmos/gfs.t{r:%H}z.pgrb2.0p25.f{s:03d}'
head = lambda u: bool(idx(u))
NW = newest(6, lambda r: head(gw(r, END, 'global.0p16')) and head(gw(r, END, 'global.0p25')) and head(ga(r, END)), 'NOAA')
# ---- DWD
def dw(m, v, r, h): return f'{DW}{m}/grib/{r:%H}/{v}/{m.upper()}_{v.upper()}_{r:%Y%m%d%H}_{int((h - r).total_seconds() // 3600):03d}.grib2.bz2'
LS = {}
def there(u):
    d, f = u.rsplit('/', 1)
    if d not in LS: t = get(d + '/'); LS[d] = set(re.findall(r'href="([^"?]+)"', t.decode())) if t else set()
    return f in LS[d]
EW = newest(12, lambda r: there(dw('ewam', 'tm10', r, r + 78 * H1)), 'EWAM'); CW = newest(12, lambda r: there(dw('cwam', 'swh', r, r + 78 * H1)), 'CWAM'); GW = newest(12, lambda r: there(dw('gwam', 'tm10', r, r + 78 * H1)), 'GWAM')
def iu(v, r, h): return f'{IC}{v}/r/{r:%Y-%m-%dT%H}%3A00/s/PT{int((h - r).total_seconds() // 3600):03d}H00M.grib2'
IR = newest(6, lambda r: there(iu('VMAX_10M', r, r + 84 * H1)), 'ICON-EU'); TREE = None
def icon(v, h):
    r = pick(IR, h)
    if r is None or (v == 'VMAX_10M' and h == r): return None
    q = grib(get(iu(v, r, h))); return None if q is None else np.asarray(q)
def tri(v):
    """triangles of ICON-EU -> our European grid: mean of the 3 nearest centres, weighted by distance"""
    i, w = TREE; return (v[i] * w).sum(1).reshape(G['e']['ny'], G['e']['nx']).astype(np.float32)
if IR:
    from scipy.spatial import cKDTree
    la, lo = (np.asarray(grib(get(iu(q, IR[0], IR[0])))) for q in ('CLAT', 'CLON')); X = lambda a, o: np.c_[np.cos(np.radians(a)) * np.cos(np.radians(o)), np.cos(np.radians(a)) * np.sin(np.radians(o)), np.sin(np.radians(a))]
    LO, LA = np.meshgrid(*cen(G['e'])); d, i = cKDTree(X(la, lo)).query(X(LA.ravel(), LO.ravel()), k=3); w = 1 / (d + 1e-4); TREE = (i, (w / w.sum(1, keepdims=True)).astype(np.float32))
# water of the lakes: ICON-EU carries a lake model (FLake); the mean of the cells that are mostly lake within 9 km of the middle of each Italian lake of 8 km2 or more
LAKES = {}
if IR:
    try:
        fl, tg = (np.asarray(grib(get(iu(q, IR[0], IR[0])))) for q in ('FR_LAKE', 'T_G')); C3 = X(la, lo) * 6371; wet = np.where(fl >= .5)[0]
        for q in json.load(open('data/geo/laghi_it.json')):
            if q[3] < 8 or q[9] == 2: continue
            d = np.sqrt(((C3[wet] - X(np.array([q[1]]), np.array([q[2]])) * 6371) ** 2).sum(1)); z = wet[d < (22 if q[3] > 120 else 9)]
            if len(z): LAKES[q[0]] = round(float(np.median(tg[z])) - 273.15, 1)
        log('laghi', LAKES)
    except Exception as e: log('laghi ERR', repr(e)[:200])
# edges of the European grid fade into the world one over 1.5 degrees
def fade():
    g = G['e']; x = np.minimum(np.arange(g['nx']) + .5, 1e9) * g['dx']; y = np.minimum(np.arange(g['ny']) + .5, g['ny'] - np.arange(g['ny']) - .5) * g['dy']; x = np.minimum(x, g['nx'] * g['dx'] - x); return np.clip(np.minimum(x[None], y[:, None]) / 1.5, 0, 1).astype(np.float32)
FD = fade()
def w2e(f):
    lo, la = cen(G['e']); g = G['w']; J, I = np.meshgrid((lo - g['lon0']) / g['dx'] - .5, (g['lat0'] - la) / g['dy'] - .5); ok = np.isfinite(f); w = nd.map_coordinates(ok.astype(np.float32), [I, J], order=1); v = nd.map_coordinates(np.where(ok, f, 0), [I, J], order=1); return np.where(w > .2, v / np.maximum(w, 1e-3), np.nan)
def mix(e, w):
    if e is None: return w2e(w)
    b = w2e(w); return np.where(np.isfinite(e) & np.isfinite(b), e * FD + b * (1 - FD), np.where(np.isfinite(e), e, b if False else np.where(FD < 1, b, np.nan)))
POOL = ThreadPoolExecutor(12); par = lambda fn, L: list(POOL.map(fn, L))
def waves(k):
    Q = [h for h in hours(k) if h.hour % 3 == 0]; one = lambda h, g: (lambda r: noaa(gw(r, h, g), 'HTSGW', 'surface') if r else None)(pick(NW, h))
    A = par(lambda h: put(one(h, 'global.0p16'), 'w', True), Q); B = par(lambda h: put(one(h, 'global.0p25'), 'w', True), Q); W = nmax([np.where(np.isfinite(a), a, b) if a is not None and b is not None else (a if a is not None else b) for a, b in zip(A, B)])
    la = cen(G['w'])[1]; W = nd_smooth(W, la)
    E = nmax(par(lambda h: (lambda r: put(grib(get(dw('ewam', 'swh', r, h))), 'e') if r and h - r <= 78 * H1 else None)(pick(EW, h)), hours(k)[:6]))
    C = nmax(par(lambda h: (lambda r: put(cg(grib(get(dw('cwam', 'swh', r, h)))), 'e') if r and h - r <= 78 * H1 else None)(pick(CW, h)), hours(k)[:6]))
    if E is not None and C is not None: E = np.where(np.isfinite(C), C, E)
    return W, mix(E, W)
def cg(q):
    """CWAM (1 km) averaged on 5 km cells before being read"""
    if q is None: return None
    a, f = q; ok = np.isfinite(a).astype(np.float32); s = nd.uniform_filter(ok, 5); v = nd.uniform_filter(np.where(ok > 0, a, 0), 5); return np.where(s > .5, v / np.maximum(s, 1e-3), np.nan).astype(np.float32), f
def nd_smooth(W, la):                       # the joint between the two NOAA grids at 52.5 N and 15 S: a light blur of two degrees
    for c in (52.5, -15.0):
        i = int((G['w']['lat0'] - c) / G['w']['dy']); s = slice(i - 6, i + 6); a = W[i - 12:i + 12]; ok = np.isfinite(a); b = nd.gaussian_filter1d(np.where(ok, a, 0), 2, axis=0) / np.maximum(nd.gaussian_filter1d(ok.astype(np.float32), 2, axis=0), 1e-3); W[s] = np.where(ok[6:18], b[6:18], np.nan)
    return W
zn = lambda q: q and (np.where(q[0] < .5, np.nan, q[0]), q[1])      # GWAM writes 0 under the ice: there is no period there, not waves of 0 seconds
def steep(t, h):
    """no wave is steeper than 1 to 12.5: it breaks. Where the two models disagree so much (ice edge, closed bays), or the period is missing, the usual period of a wind sea of that height"""
    if t is None or h is None: return t
    lim = np.sqrt(np.maximum(h, 0) / (1.56 * .08)); new = np.sqrt(np.maximum(h, 0) / (1.56 * .05)); return np.where((h > .3) & ~(t >= lim), new, t).astype(np.float32)
def period(k):
    Q = [h for h in hours(k) if h.hour % 3 == 0]; W = nmax(par(lambda h: (lambda r: put(zn(grib(get(dw('gwam', 'tm10', r, h)))), 'w', True) if r else None)(pick(GW, h)), Q))
    E = nmax(par(lambda h: (lambda r: put(zn(grib(get(dw('ewam', 'tm10', r, h)))), 'e') if r and h - r <= 78 * H1 else None)(pick(EW, h)), hours(k)[:6:2])); return W, mix(E, W)
def full(q):                                # GFS has values on land too
    a, f = q; lo, la = cen(G['w']); a = np.concatenate([a, a[:, :2]], 1); J, I = np.meshgrid((lo - f['lo']) % 360 / f['dx'], (f['la'] - la) / f['dy']); return nd.map_coordinates(a, [I, J], order=1).astype(np.float32)
def wind(k):
    Q = [h for h in hours(k) if h.hour % 3 == 0]; mh = min(Q, key=lambda h: abs((h - hours(k)[3]).total_seconds()))
    def one(h):
        r = pick(NW, h)
        if r is None: return None
        u, v, g = (noaa(ga(r, h), n, l) for n, l in (('UGRD', '10 m above ground'), ('VGRD', '10 m above ground'), ('GUST', 'surface'))); return None if u is None or v is None else (full(u), full(v), full(g) if g else None)
    R = dict(zip(Q, par(one, Q))); L = [x for x in R.values() if x is not None]; S = nmax([np.hypot(u, v) * 3.6 for u, v, g in L]); GU = nmax([g * 3.6 for u, v, g in L if g is not None]); U, V, _ = R.get(mh) or L[len(L) // 2]
    H = hours(k)[:6]; Z = par(lambda a: icon(*a), [(v, h) for h in H for v in ('U_10M', 'V_10M', 'VMAX_10M')]); eS, eG, eU, eV = [], [], None, None
    for n, h in enumerate(H):
        u, v, g = Z[3 * n:3 * n + 3]
        if u is not None and v is not None:
            eS.append(np.hypot(u, v) * 3.6)
            if h == H[3] or eU is None: eU, eV = u, v
        if g is not None: eG.append(g * 3.6)
    if GU is not None: GU = np.fmax(GU, S)      # the gust of GFS can be weaker than its mean wind
    w = (S, GU, U, V); bl = lambda e, f: w2e(f) if e is None else tri(e) * FD + w2e(f) * (1 - FD); return w, tuple(bl(a, b) for a, b in zip((nmax(eS), nmax(eG), eU, eV), w))
def direc(U, V, r, k):
    s = 2; U, V = (nd.uniform_filter(x, s)[::s, ::s] for x in (U, V)); d = np.degrees(np.arctan2(-U, -V)) % 360; Image.fromarray((1 + np.round(d / 360 * 240) % 240).astype(np.uint8), 'L').save(f'{OUT}/dir_{r}_{k}.png', compress_level=9)
LAB = [f.strftime('%Y-%m-%dT%H:%M') for f in FR]; J = {'v': 1, 't0': int(FR[0].timestamp()), 'made': int(time.time()), 'ver': NOW.strftime('%Y%m%d%H%M'), 'updated': NOW.strftime('%Y-%m-%d'), 'grid': G, 'layers': {}, 'runs': {}}
HW = (None, None); done = {'wave': 0, 'wper': 0, 'wind': 0}
for k in range(12):
    for name, fn in (('wave', waves), ('wper', period), ('wind', wind)):
        try:
            a, b = fn(k)
            if name == 'wave': HW = (a, b)
            if name == 'wper': a, b = (steep(x, y) for x, y in zip((a, b), HW))
            if name == 'wind':
                for r, q in (('w', a), ('e', b)): save(q[0], 'wind', r, k); save(q[1], 'gust', r, k); direc(q[2], q[3], r, k)
            else: save(inland(a, 6), name, 'w', k); save(inland(b, 5), name, 'e', k)
            done[name] += 1
        except Exception as e: log(name, k, 'ERR', repr(e)[:200])
    log('momento', k, LAB[k], {n: f"{os.path.getsize(f'{OUT}/{n}_w_{k}.png') // 1024}+{os.path.getsize(f'{OUT}/{n}_e_{k}.png') // 1024} kB" for n in ('wave', 'wper', 'wind', 'dir') if os.path.exists(f'{OUT}/{n}_w_{k}.png')}); IDX_KEEP = None
for n in done:
    if done[n] == 12: J['layers'][n] = {'n': 12, 'labels': LAB, 'lo': LAY[n][0], 'hi': LAY[n][1]}
if done['wind'] == 12: J['gust'] = LAY['gust']
def oisst():
    import h5py
    for d in range(1, 8):
        day = now - dt.timedelta(days=d)
        for s in ('_preliminary', ''):
            b = get(f'https://www.ncei.noaa.gov/data/sea-surface-temperature-optimum-interpolation/v2.1/access/avhrr/{day:%Y%m}/oisst-avhrr-v02r01.{day:%Y%m%d}{s}.nc', tries=2)
            if not b: continue
            f = h5py.File(io.BytesIO(b)); la, lo = f['lat'][:], f['lon'][:]; g = dict(la=float(la[-1]), lo=float(lo[0]), dx=.25, dy=.25)
            for n, v in (('sst', 'sst'), ('ssta', 'anom')):
                a = f[v][0, 0].astype(np.float32); a[a < -900] = np.nan; a = (a * .01)[::-1]; W = put((a, g), 'w', True); save(inland(W, 6), n, 'w', 0); E = put((a, g), 'e'); save(inland(E, 8), n, 'e', 0); J['layers'][n] = {'n': 1, 'labels': [f'{day:%Y-%m-%d}T12:00'], 'lo': LAY[n][0], 'hi': LAY[n][1]}
            log('acqua del', f'{day:%d/%m}'); return
try: oisst()
except Exception as e: log('acqua ERR', repr(e)[:200])
if len([n for n in done if done[n] == 12]) < 3: log('INCOMPLETO', done); sys.exit(1)
J['runs'] = {n: f'{L[0]:%Y-%m-%dT%HZ}' for n, L in (('NOAA', NW), ('EWAM', EW), ('ICON-EU', IR), ('GWAM', GW)) if L}
J['laghi'] = LAKES; json.dump(J, open(f'{OUT}/index.json', 'w'), separators=(',', ':')); log('finito', sum(os.path.getsize(f'{OUT}/{f}') for f in os.listdir(OUT)) // 1024, 'kB')

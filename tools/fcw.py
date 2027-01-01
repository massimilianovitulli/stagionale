"""The whole world for the next 15 days, 0.1 degrees (about 9 km; after the tenth day only the 0.3 degree pictures: finer detail would mean nothing), from ECMWF IFS (open data, CC BY 4.0), with the fog of the Met Office (10 km, CC BY-SA 4.0: the files of the layer f have the same licence): branch 'fcw', no history. The map of the app (fc3.js) reads it for the 3 days
(every 3 hours) and for the 10 days (every 6 hours); over Europe and North America the finer grids of tools/fc3.py (branch 'fc3') are laid on it.
Files, lat-lon, north in the first row, <time> = yyyymmddHH UTC:   w<layer><time>.webp the world at 0.3 degrees      h<layer><time>_<k>.webp the same at 0.1 degrees in 10 pieces (each with 2 points more on every side)
  r rain and snow of the 3 hours, R of 6 hours (12 hours are two of them, added by the map; r as far as the sixth day): red = mm of water, 0 dry, else 1 + 253 log(1+v)/log(top+1), top 150; green = share of snow, blue = share of freezing rain or ice pellets
  n, N fresh snow of 3, 6 hours, cm, same scale (top 150)      d snow on the ground, cm (top 600)      t 2 m temperature (°C + 60) x 2      a its anomaly x 4 + 128      v 10 m wind, m/s x 2 + 128 (grey: above the part to the east, below the part to the north, so that the compression does not mix them)
  g gust km/h      8, 5 temperature at 850 hPa (°C + 60) x 2 and 500 hPa (°C + 80) x 3      j wind at 250 hPa, m/s + 128      o waves: red height m x 15, green and blue where they go x 120 + 128 (the pieces: only the height, grey)      L M H q low, middle, high, total cloud x 2.54
  f fog: 254 (1 - visibility / 5 km)      u water in the first 7 cm of soil, m3/m3 x 400      h heat index and i wind chill, (°C + 80) x 2      z freezing level and s snow level, m / 24      G how the air changes with the height in the first 600 m above the ground, (°C each 1000 m + 12) x 10, from the levels of the model: positive in an inversion      c<time>.json lines, as in fc3.py
python tools/fcw.py OUT      python tools/fcw.py test"""
import os, sys, io, re, json, time, threading, datetime as dt, concurrent.futures as cf, multiprocessing as mp, urllib.request
import numpy as np
from PIL import Image
from scipy import ndimage
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
UTC = dt.timezone.utc; OUT = '/tmp/fcw'
H1 = [('https://data.ecmwf.int/forecasts/'), ('https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com/')]
CX, CY = [0, 800, 1500, 2400, 3000, 3600], [0, 630, 1801]          # pieces: columns from 180 W, rows from the north (Europe in one)
def log(*a): print('[mondo 9 km]', *a, flush=True)
def get(u, rng=None, to=90, tries=9):
    h = {'User-Agent': 'Mozilla/5.0 (foreclime.com)'}
    if rng: h['Range'] = 'bytes=%d-%d' % rng
    for k in range(tries):
        v = H1[k % 2] + u
        try:
            b = urllib.request.urlopen(urllib.request.Request(v, headers=h), timeout=to).read()
            if not rng or len(b) == rng[1] - rng[0] + 1: return b
        except urllib.error.HTTPError as e:
            if e.code == 404 and k >= 1: return None
        except Exception: pass
        time.sleep(min(20, .6 * 1.7 ** k))
    return None
base = lambda run, st: f'{run:%Y%m%d}/{run:%H}z/ifs/0p1/{st}/{run:%Y%m%d%H}0000-'
def index(run, h, part='sfc', st='oper'):
    raw = get(f'{base(run, st)}{h}h-{st}-fc-{part}.index', to=30, tries=4); return [json.loads(l) for l in raw.decode().splitlines() if l.strip()] if raw else []
def field(run, h, I, name, lev=None, part='sfc', st='oper'):
    """one field, north first, from 180 W"""
    import eccodes
    r = next((x for x in I if x['param'] == name and (lev is None or str(x.get('levelist')) == str(lev))), None)
    raw = r and get(f'{base(run, st)}{h}h-{st}-fc-{part}.grib2', (r['_offset'], r['_offset'] + r['_length'] - 1))
    if not raw: return None
    g = eccodes.codes_new_from_message(raw); q = lambda k: eccodes.codes_get(g, k); eccodes.codes_set(g, 'missingValue', 1e20); v = eccodes.codes_get_values(g).reshape(q('Nj'), q('Ni')).astype(np.float32); v[v > 1e19] = np.nan; o = q('longitudeOfFirstGridPointInDegrees'); s = q('latitudeOfFirstGridPointInDegrees') < 0; eccodes.codes_release(g)
    return np.roll(v[::-1] if s else v, int(round(((o + 180) % 360) * 10)), 1)
lg = lambda v, top, lo=.05: np.where(np.nan_to_num(v) < lo, 0, np.clip(np.round(1 + 253 * np.log1p(np.clip(np.nan_to_num(v), 0, top)) / np.log1p(top)), 1, 254))
def fresh(mm, t2): return mm * np.clip(1 - .07 * (t2 + 1), .6, 1.8)          # cm of fresh snow from mm of water: 0.6 for wet snow, 1 at -1 °C, 1.8 in the cold
def heat(t, rh):
    """heat index (Rothfusz, US National Weather Service); below 27 °C the air temperature"""
    F = t * 1.8 + 32; R = np.clip(rh, 0, 100); H = -42.379 + 2.04901523 * F + 10.14333127 * R - .22475541 * F * R - 6.83783e-3 * F * F - 5.481717e-2 * R * R + 1.22874e-3 * F * F * R + 8.5282e-4 * F * R * R - 1.99e-6 * F * F * R * R
    S = .5 * (F + 61 + (F - 68) * 1.2 + R * .094); H = np.where((S + F) / 2 < 80, S, H); H = np.where((R < 13) & (F > 80), H - (13 - R) / 4 * np.sqrt(np.clip((17 - np.abs(F - 95)) / 17, 0, 1)), H); return np.where(t < 26, t, np.maximum(t, (H - 32) / 1.8) if np.ndim(t) else max(float(t), float((H - 32) / 1.8)))
def chill(t, ms):
    """wind chill (Environment Canada / NWS), above 10 °C or with less than 5 km/h the air temperature"""
    V = np.clip(ms * 3.6, 0, 200); w = V ** .16; return np.where((t <= 10) & (V > 4.8), np.minimum(t, 13.12 + .6215 * t - 11.37 * w + .3965 * t * w), t)
rhum = lambda t, td: 100 * np.exp(17.625 * td / (243.04 + td) - 17.625 * t / (243.04 + t))
def wetb(t, rh):
    """wet bulb temperature (Stull 2011)"""
    r = np.clip(rh, 5, 100); return t * np.arctan(.151977 * np.sqrt(r + 8.313659)) + np.arctan(t + r) - np.arctan(r - 1.676331) + .00391838 * r ** 1.5 * np.arctan(.023101 * r) - 4.686035
def level(X, Z, v0, zs):
    """height where X (from the ground up) goes under v0 for the last time; the ground, or under it, where it is colder already"""
    o = np.full(X[0].shape, np.nan, np.float32); done = np.zeros(X[0].shape, bool)
    for k in range(len(X) - 1, 0, -1):
        a, b = X[k - 1], X[k]; m = ~done & (a >= v0) & (b < v0); o[m] = (Z[k - 1] + (Z[k] - Z[k - 1]) * (a - v0) / np.where(a - b == 0, 1, a - b))[m]; done |= m
    lo = ~done & (X[0] < v0); o[lo] = (Z[0] + (X[0] - v0) / .0065)[lo]; return np.clip(np.nan_to_num(o, nan=6000), 0, 6000)
def gradient(T, Z, top=600.):
    """°C each 1000 m between the ground and 600 m above it, from the levels of the model (levels under the ground repeat the ground)"""
    zt = Z[0] + top; o = np.full(T[0].shape, np.nan, np.float32); done = np.zeros(T[0].shape, bool)
    for k in range(1, len(T)):
        m = ~done & (Z[k] >= zt); d = np.where(Z[k] - Z[k - 1] < 1, 1, Z[k] - Z[k - 1]); o[m] = (T[k - 1] + (T[k] - T[k - 1]) * (zt - Z[k - 1]) / d)[m]; done |= m
    return np.clip(np.where(done, (o - T[0]) / top * 1000, -6.5), -9.8, 8)
def pack(name, A, q=None):
    """grey (h, w) or colour (h, w, 3) picture; q = quality of the lossy ones"""
    a = np.clip(np.round(np.nan_to_num(A)), 0, 254).astype(np.uint8); Image.fromarray(a).save(f'{OUT}/{name}.webp', **(dict(lossless=True, quality=60, method=4) if q is None else dict(quality=q, method=4)))
def coarse(A, peak=0):
    """0.3 degrees: the mean of 3 x 3 (for the rain half-way between the mean and the strongest)"""
    P = np.concatenate([A[:, -1:], A, A[:, :1]], 1); P = np.concatenate([P[:1], P, P[-1:]], 0); m = sum(P[i:i + 1801, j:j + 3600] for i in range(3) for j in range(3))[::3, ::3] / 9
    if peak: x = np.max([P[i:i + 1801, j:j + 3600][::3, ::3] for i in range(3) for j in range(3)], 0); m = m * (1 - peak) + x * peak
    return m
def put(l, n, f, peak=0, q=None, hi=True, ex=None):
    """f: function that turns the values (tuple of fields) into codes"""
    A, enc = f; C = [coarse(a, peak if i == 0 else 0) for i, a in enumerate(A)]; pack('w' + l + n, enc(*C), q)
    if not hi: return
    pieces(l, n, A, enc, q)
def pieces(l, n, A, enc, q):
    P = [np.concatenate([a[:, -2:], a, a[:, :2]], 1) for a in A]; P = [np.concatenate([a[:1], a[:1], a, a[-1:], a[-1:]], 0) for a in P]
    for r in range(2):
        for c in range(5): pack(f'h{l}{n}_{r * 5 + c}', enc(*[a[CY[r]:CY[r + 1] + 4, CX[c]:CX[c + 1] + 4] for a in P]), q)
stack = lambda *a: np.stack(a, -1)
def wetbulb(t, rh):
    """wet-bulb temperature from temperature (°C) and relative humidity (%), Stull 2011"""
    r = np.clip(rh, 5, 100); return t * np.arctan(.151977 * np.sqrt(r + 8.313659)) + np.arctan(t + r) - np.arctan(r - 1.676331) + .00391838 * r ** 1.5 * np.arctan(.023101 * r) - 4.686035
def below(v, gr, t, t0, st):
    """level of a temperature (v, metres) where the ground is already colder than it. There ICON writes the height of the ground (snow level) or zero (freezing level): on the map the lines became the contour lines of the mountains, or holes over them.
    The cold air does not climb with the relief, so there the level lies under the ground: as much lower as the ground is colder than t0 (t = its temperature, or wet bulb), 6.5 °C each 1000 m. Smoothed over some 8 km with what lies around; st = degrees of the grid"""
    from scipy import ndimage
    cold = (v <= gr + 150) | (v <= 0) | ~np.isfinite(v); cold &= t < t0 + .5; low = np.minimum(gr, gr + (t - t0) / .0065); f = np.where(cold, low, v); ok = np.isfinite(f).astype(np.float32); f = np.nan_to_num(f); s = max(1., .072 / st); m = ndimage.gaussian_filter(f.astype(np.float32), s) / np.maximum(ndimage.gaussian_filter(ok, s), .01)
    return np.clip(np.where(cold, np.minimum(m, gr), np.where(ok > 0, f, m)), 0, None)
def sole(lo, mi, fog, lat, lon, t):
    """share of the sun that comes through, for the layer "Sole" (letter Y): 0 by night, else 10 + 244 x share (far from 0, so that the compression never mixes clouds and night). lo, mi, fog 0-1, lat and lon 1-D, t UTC. The high clouds do not count: a veil lets the sun through.
    Checked on 131 stations of MeteoSwiss (200-3600 m, 9-15 UTC, Nov-Dec 2026, tools/studio_sole.py): right in 83-85 hours of 100; where it says sun there is sun 72-76 times, above 1800 m 82-85"""
    d = (t - t.replace(month=1, day=1, hour=0)).total_seconds() / 86400; b = 2 * np.pi * (d - 80.5) / 365.25; dec = np.radians(23.44) * np.sin(b); eq = 9.87 * np.sin(2 * b) - 7.53 * np.cos(b) - 1.5 * np.sin(b)
    la = np.radians(np.asarray(lat, np.float32))[:, None]; ha = np.radians(((t.hour + t.minute / 60 + eq / 60) - 12) * 15 + np.asarray(lon, np.float32))[None]; el = np.degrees(np.arcsin(np.sin(la) * np.sin(dec) + np.cos(la) * np.cos(dec) * np.cos(ha)))
    s = (1 - np.clip(np.nan_to_num(lo, nan=1), 0, 1)) * (1 - np.clip(np.nan_to_num(mi, nan=1), 0, 1)); s = s if fog is None else s * (1 - np.clip(np.nan_to_num(fog) * 1.2, 0, 1)); return np.where(el > 1, (10 + 244 * s) * np.clip((el - 1) / 2, 0, 1), 0)
def tiles():
    return [{'g': [round(-180.05 + (CX[c] - 2) * .1, 3), round((CX[c + 1] - CX[c] + 4) * .1, 3), round(90.05 - (CY[r] - 2) * .1, 3), round((CY[r + 1] - CY[r] + 4) * .1, 3)], 'w': CX[c + 1] - CX[c] + 4, 'h': CY[r + 1] - CY[r] + 4} for r in range(2) for c in range(5)]
rgbr = lambda top: lambda mm, sn, fz, cold: stack(np.where(mm < .1, 0, np.round(lg(mm, top) / 4) * 4), np.round(np.where(mm < .1, cold, np.clip(sn / np.maximum(mm, .01), 0, 1)) * 12) * 21, np.where(mm < .1, 0, np.round(np.clip(fz, 0, 1) * 28) * 9))      # the blue: how much of the total fell as freezing rain; where it is dry the green says if it would snow, so that the edges keep their colour
MO = 'https://met-office-atmospheric-model-data.s3.eu-west-2.amazonaws.com/global-deterministic-10km/'
def mo(run, h, name):
    """one field of the global model of the Met Office on the grid of 0.1 degrees, north first, from 180 W (visibility: metres)"""
    import netCDF4
    u = f'{MO}{run:%Y%m%dT%H}00Z/{run + dt.timedelta(hours=h):%Y%m%dT%H}00Z-PT{h:04d}H00M-{name}.nc'; b = None
    for k in range(4):
        try: b = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Foreclime/1.0'}), timeout=120).read(); break
        except urllib.error.HTTPError as e:
            if e.code in (403, 404): return None
        except Exception: pass
        time.sleep(3 + 4 * k)
    if not b: return None
    with netCDF4.Dataset('x', memory=b) as d:
        v = next(d[k] for k in d.variables if d[k].ndim >= 2 and d[k].shape[-1] > 1000 and d[k].shape[-2] > 1000); yn, xn = v.dimensions[-2:]; la, lo = np.asarray(d[yn][:], float), np.asarray(d[xn][:], float); a = np.ma.filled(np.squeeze(v[:]).astype(np.float32), np.nan)
    if la[0] > la[-1]: la, a = la[::-1], a[::-1]
    y = np.clip((90 - .1 * np.arange(1801) - la[0]) / (la[1] - la[0]), 0, la.size - 1); x = ((-180 + .1 * np.arange(3600) - lo[0]) % 360) / (lo[1] - lo[0]); a = np.concatenate([a, a[:, :1]], 1); return ndimage.map_coordinates(np.nan_to_num(a), np.meshgrid(y, np.clip(x, 0, a.shape[1] - 1), indexing='ij'), order=1).astype(np.float32)
def fog(run, h, rh=None):
    """how thick the fog is, 0 (visibility of 5 km or more) to 1, from the visibility of the Met Office (10 km, CC BY-SA 4.0): only where that model has fog, or where the air is damp and it does not rain or snow"""
    v = mo(run, h, 'visibility_at_screen_level'); f = v is not None and mo(run, h, 'fog_fraction_at_screen_level')
    if v is None or f is None: return None
    pr = mo(run, h, 'precipitation_rate'); dry = 1 if pr is None else np.clip((.5 - pr * 36e5) / .4, 0, 1); damp = 1 if rh is None else np.clip((rh - 88) / 6, 0, 1); return np.clip(1 - v / 5000, 0, 1) * np.maximum(np.clip(f * 2, 0, 1), dry * damp)
_ACC, _LK = {}, threading.Lock()
def acc(run, h, k):
    """total since the start of the run (mm)"""
    if h <= 0: return np.zeros((1801, 3600), np.float32)
    v = field(run, h, index(run, h), k); return None if v is None else v * 1000
def blocks(b):
    a = b.astype(np.float32); s = sum(np.roll(np.roll(a, i, 0), j, 1) for i in (-1, 0, 1) for j in (-1, 0, 1)); return (b & (s >= 4)).astype(np.float32)
def freezing(run, h):
    """1 where at this moment the rain freezes on the ground: freezing rain or drizzle (codes 3 and 12, not ice pellets) with the air at 2 m below zero, on at least four of the nine cells around: a lone cell is noise"""
    if ('fz', run, h) not in _FZ:
        I = index(run, h); p, t = field(run, h, I, 'ptype'), field(run, h, I, '2t'); _FZ[('fz', run, h)] = None if p is None or t is None else blocks(np.isin(np.round(np.nan_to_num(p)), (3, 12)) & (t < 273.15))
        while len(_FZ) > 8: _FZ.pop(next(iter(_FZ)))
    return _FZ[('fz', run, h)]
_FZ = {}
def iced(run, h, k):
    """mm fallen as freezing rain in the last k hours: window by window (3 or 6 hours) the rain that is not snow, counted only where the rain was freezing at BOTH ends: a night just below zero followed by a mild noon is not freezing rain. A flag of the last moment alone would paint a whole day"""
    d = 3 if k == 3 or h <= 90 else 6; o = np.zeros((1801, 3600), np.float32); a = [acc(run, h, 'tp'), acc(run, h, 'sf'), freezing(run, h)]
    for e in range(h - d, h - k - 1, -d):
        b = [acc(run, e, 'tp'), acc(run, e, 'sf'), freezing(run, e) if e > 0 else a[2]]
        if any(x is None for x in a + b): return None
        w = a[2] * b[2]
        if w.any(): o += w * np.clip((a[0] - b[0]) - np.clip(a[1] - b[1], 0, None), 0, None)
        a = b
    return o
def step(a):
    """all the pictures of one moment; a = (run, h, time name, kinds of sums, first 3 days?, fog run)"""
    global OUT
    run, h, n, sums, three, frun, OUT, clim = a; t0 = time.time(); has, hi = [], []
    try:
        S, P, W = index(run, h), index(run, h, 'pl'), index(run, h, 'sfc', 'wave'); need = [('2t',), ('2d',), ('10u',), ('10v',), ('10fg',), ('msl',), ('sd',), ('rsn',), ('tp',), ('sf',), ('ptype',), ('tcc',), ] + ([('lcc',), ('mcc',), ('hcc',)])
        jobs = {**{k: (S, 'sfc', 'oper') for k in need}, **{(k, l): (P, 'pl', 'oper') for k, l in [('t', 925), ('t', 850), ('t', 700), ('t', 500), ('gh', 925), ('gh', 850), ('gh', 700), ('gh', 500), ('r', 925), ('r', 850), ('r', 700), ('u', 250), ('v', 250)]}, ('swh',): (W, 'sfc', 'wave'), ('mwd',): (W, 'sfc', 'wave')}
        only = 'Z' in sums      # a moment between two of the 6-hourly ones: just rain and snow and what can lie on them
        if only: jobs = {k: v for k, v in jobs.items() if k[0] in ('2t', '2d', 't', 'gh', 'r', 'tp', 'sf', 'ptype', 'msl', '10u', '10v', 'tcc')}
        with cf.ThreadPoolExecutor(4) as ex: F = dict(zip(jobs, ex.map(lambda q: field(run, h, jobs[q][0], q[0], q[1] if len(q) > 1 else None, *jobs[q][1:]), jobs)))
        g = lambda k, l=None: F.get((k, l) if l else (k,)); t = g('2t')
        if t is None: log('manca', n); return n, [], ''
        t = t - 273.15; q = 96
        def do(l, A, enc, **kw):
            if any(x is None for x in A) or (only and l not in 'zsrnRNtvqG'): return
            if (l in 'lmkhi' and not three) or h > 240: kw['hi'] = False
            put(l, n, (A, enc), **kw); has.append(l); hi.append(l) if kw.get('hi', True) else None
        do('t', [t], lambda v: np.floor((v + 60) * 2)); do('v', [g('10u'), g('10v')], lambda u, v: np.concatenate([u * 2 + 128, v * 2 + 128]), q=98); do('g', [None if g('10fg') is None or g('10u') is None or g('10v') is None else np.fmax(g('10fg'), np.hypot(g('10u'), g('10v')))], lambda v: v * 3.6, q=88)
        do('8', [g('t', 850)], lambda v: np.floor((v - 213.15) * 2), hi=False); do('5', [g('t', 500)], lambda v: np.floor((v - 193.15) * 3), hi=False); do('j', [g('u', 250), g('v', 250)], lambda u, v: np.concatenate([u + 128, v + 128]), q=98, hi=False)
        for l, k in (('q', 'tcc'), ('L', 'lcc'), ('M', 'mcc'), ('H', 'hcc')):
            if g(k) is not None and (l == 'q' or three): l_ = {'L': 'l', 'M': 'm', 'H': 'k'}.get(l, l); do(l_, [g(k)], lambda v: v * 254, q=60)
        if three and g('lcc') is not None and g('mcc') is not None: do('Y', [sole(g('lcc'), g('mcc'), None, 90 - .1 * np.arange(1801), -180 + .1 * np.arange(3600), run + dt.timedelta(hours=h))], lambda v: v, q=72)
        if g('sd') is not None: rs = g('rsn') if g('rsn') is not None else 250.; sn = g('sd') * 1e5 / np.clip(rs, 60, 500); do('d', [np.where(np.nan_to_num(sn) < .5, 0, sn)], lambda v: np.round(lg(v, 600) / 2) * 2)
        if g('swh') is not None and g('mwd') is not None:
            hs = g('swh'); d = np.radians(g('mwd')); sea = np.isfinite(hs); near = lambda x: np.where(sea, x, 0); do('o', [near(hs), near(-np.sin(d)), near(-np.cos(d)), sea.astype(np.float32)], lambda v, x, y, s: stack(np.where(s > .3, np.clip(v / np.maximum(s, .3) * 15, 1, 254), 0), np.where(s > .3, np.round(x / np.maximum(s, .3) * 15) * 8 + 128, 128), np.where(s > .3, np.round(y / np.maximum(s, .3) * 15) * 8 + 128, 128)), hi=False); fo = lambda v, x, y, s: np.where(s > .3, np.clip(np.round(v / np.maximum(s, .3) * 7.5) * 2, 2, 254), 0); pieces('o', n, [near(hs), 0 * hs, 0 * hs, sea.astype(np.float32)], fo, None); hi.append('o')
        ws = None if g('10u') is None or g('10v') is None else np.hypot(g('10u'), g('10v')); rh = None if g('2d') is None else rhum(t, np.minimum(g('2d') - 273.15, t))
        if rh is not None: do('x', [np.clip(rh, 0, 100)], lambda v: v * 2, q=88)
        if rh is not None: do('h', [heat(t, rh)], lambda v: np.floor((v + 80) * 2))
        if ws is not None: do('i', [chill(t, ws)], lambda v: np.floor((v + 80) * 2))
        zs = np.load(f'{OUT}/_z.npy')
        if rh is not None and all(g(k, l) is not None for k in ('t', 'gh') for l in (925, 850, 700, 500)) and all(g('r', l) is not None for l in (925, 850, 700)):
            up = lambda a, b, l: np.where(g('gh', l) > zs + 20, a, b)      # the levels under the ground are the ground
            Z = [zs] + [up(g('gh', l), zs, l) for l in (925, 850, 700, 500)]; T = [t] + [up(g('t', l) - 273.15, t, l) for l in (925, 850, 700, 500)]; B = [wetb(t, rh)]; B += [up(wetb(g('t', l) - 273.15, g('r', l)), B[0], l) for l in (925, 850, 700)] + [T[4] - 1]
            do('G', [gradient(T, Z)], lambda v: (v + 12) * 10, q=90, hi=False); do('z', [level(T, Z, 0, zs)], lambda v: v / 24, q=q); do('s', [level(B, Z, 1.0, zs)], lambda v: v / 24, q=q)
        tp, sf, pt = g('tp'), g('sf'), g('ptype')
        if tp is not None and sf is not None:
            for l, m, k, top in (('r', 'n', 3, 150), ('R', 'N', 6, 150)):
                if l not in sums or h < k: continue
                a0, b0 = acc(run, h - k, 'tp'), acc(run, h - k, 'sf')
                if a0 is None or b0 is None: continue
                mm = np.clip(tp * 1000 - a0, 0, None); fz = iced(run, h, k) if pt is not None else None; fz = np.zeros_like(t) if fz is None else np.where(mm > .1, fz / np.maximum(mm, .1), 0); sn = np.clip(sf * 1000 - b0, 0, mm); do(l, [mm, sn, fz, (t < .8).astype(np.float32)], rgbr(top), peak=.4); cm = fresh(sn, np.minimum(t, 0)); do(m, [np.where(cm < .1, 0, cm)], lambda v: np.round(lg(v, 150) / 3) * 3, peak=.3)
        if g('gh', 500) is not None and g('msl') is not None:
            import fc3
            la, lo = 90 - .2 * np.arange(901), -180 + .2 * np.arange(1800); z5, p = g('gh', 500)[::2, ::2][::-1] / 10, g('msl')[::2, ::2][::-1] / 100; J = {'z': fc3.lines(z5, 4, la[::-1], lo, 2.2), 'p': fc3.lines(p, 4, la[::-1], lo, 3)}; pc = coarse(g('msl'))[::-1] / 100
            J['x'] = fc3.centres(pc, -90 + .3 * np.arange(601), -180 + .3 * np.arange(1200)); json.dump(J, open(f'{OUT}/c{n}.json', 'w'), separators=(',', ':')); has.append('c')
            if g('gh', 850) is not None and not only:      # height of 850 hPa, one line every 2 decametres, in a file of its own: finer than the lines of 500 hPa
                json.dump({'e': fc3.lines(g('gh', 850)[::2, ::2][::-1] / 10, 2, la[::-1], lo, 1.8, 1, .04)}, open(f'{OUT}/e{n}.json', 'w'), separators=(',', ':')); has.append('e')
        if clim is not None: do_a = np.load(clim); pack('wa' + n, np.floor(do_a * 4 + 128)); has.append('a')
        if frun:
            fr, fh = frun; k = fog(fr, fh, rh)
            if k is not None: do('f', [k if rh is None else k * np.clip((rh - 76) / 10, 0, 1)], lambda v: v * 254, q=82)      # the fog is of another model: none where the air of this one is dry
    except Exception as e: import traceback; traceback.print_exc(); log('errore', n, repr(e)[:120])
    log(n, 'h', h, len(has), 'strati', round(time.time() - t0), 's'); return n, has, ''.join(hi)
def anomaly(run, TM):
    """anomaly of the mean of the 24 hours around each time, 0.3 degrees; also writes the height of the ground"""
    import fc3
    z = field(run, 0, index(run, 0), 'z'); zs = (z if z is not None else 0 * np.zeros((1801, 3600), np.float32)) / 9.80665; np.save(f'{OUT}/_z.npy', zs.astype(np.float32)); la, lo = -90 + .3 * np.arange(601), -180 + .3 * np.arange(1200); C = fc3.Clim(la, lo, coarse(zs)[::-1])
    hm = max(TM.values()); K = sorted(range(0, hm + 1, 6)); 
    def one(h): v = field(run, h, index(run, h), '2t'); return h, None if v is None else coarse(v)[::-1] - 273.15
    with cf.ThreadPoolExecutor(5) as ex: T = {h: v for h, v in ex.map(one, K) if v is not None}
    o = {}
    for n, h in TM.items():
        a = min(max(0, 6 * round((h - 12) / 6)), hm - 24); S = [(k, .5 if k in (a, a + 24) else 1) for k in range(a, a + 25, 6) if k in T]
        if len(S) < 5: continue
        m = sum(w * T[k] for k, w in S) / 4; p = f'{OUT}/_a{n}.npy'; np.save(p, (m - C.at(run + dt.timedelta(hours=h)))[::-1].astype(np.float32)); o[n] = p
    return o
def newest(now, prev):
    for bk in range(4, 30):
        r = (now - dt.timedelta(hours=bk)).replace(minute=0, second=0, microsecond=0)
        if r.hour % 12: continue      # two runs a day are enough: the regional grids are renewed four times
        for last in (360, 240):
            if index(r, last, 'pl') and (last == 360 or bk >= 10) and index(r, 240, 'sfc', 'wave'): return r, last
    return None, 0
def main():
    os.makedirs(OUT, exist_ok=True); now = dt.datetime.now(UTC); old = {}; T0 = time.time()
    try: old = json.load(open(f'{OUT}/index.json'))
    except Exception: pass
    run, last = newest(now, old)
    if not run: log('nessuna corsa'); return False
    if old.get('run') == f'{run:%Y%m%d%H}' and not os.environ.get('RIFAI'): log('corsa già fatta', run); return None
    a = now.replace(minute=0, second=0, microsecond=0); a = a.replace(hour=a.hour // 3 * 3); hh = lambda t: int((t - run).total_seconds() // 3600); nm = lambda t: f'{t:%Y%m%d%H}'; T3 = [a + dt.timedelta(hours=3 * k) for k in range(26)]; T10 = [t for t in (a + dt.timedelta(hours=3 * k) for k in range(123)) if t.hour % 6 == 0]
    todo = {}
    for t in T3: todo.setdefault(t, set()).update('r')
    for t in T10:
        if hh(t) <= last: todo.setdefault(t, set()).update('R')
    for t in (a + dt.timedelta(hours=3 * k) for k in range(60)):
        if hh(t) <= 144: todo.setdefault(t, {'Z'}).add('r')      # as long as the model gives every 3 hours (six days) the rain of 3 hours; between two of the 6-hourly moments only what the map of the rain needs
    if last == 90: todo = {t: s for t, s in todo.items() if t in T3}
    todo = {t: s for t, s in todo.items() if 0 <= hh(t) <= last}; N = os.environ.get('SOLO'); todo = dict(list(sorted(todo.items()))[:int(N)]) if N else todo; TM = {nm(t): hh(t) for t in todo}; log('ECMWF', run, len(todo), 'momenti, fino a +', max(TM.values())); A = anomaly(run, {nm(t): hh(t) for t, s in todo.items() if 'Z' not in s}); fr = None
    for bk in range(4, 30):
        r = (now - dt.timedelta(hours=bk)).replace(minute=0, second=0, microsecond=0)
        if r.hour % 12 == 0 and mo(r, 120, 'fog_fraction_at_screen_level') is not None: fr = r; break
    J = [(run, hh(t), nm(t), s, t in T3, (fr, int((t - fr).total_seconds() // 3600)) if fr and 'Z' not in s and int((t - fr).total_seconds() // 3600) >= 0 else None, OUT, A.get(nm(t))) for t, s in sorted(todo.items())]; has, HH = {}, {}
    with mp.get_context('spawn').Pool(4, maxtasksperchild=6) as p:
        for n, L, h_ in p.imap_unordered(step, J):
            if 't' in L or 'z' in L: has[n] = L; HH[n] = h_
    lim = nm(a); H = {n: L for n, L in (old.get('has') or {}).items() if n >= lim}; 
    for n, L in has.items(): H[n] = sorted(set(L) | {x for x in H.get(n, []) if os.path.exists(f'{OUT}/w{x}{n}.webp')})
    keep3, keep10, keepz = {nm(t) for t in T3}, {nm(t) for t in T10}, {nm(t) for t, s in todo.items() if 'Z' in s}; H = {n: L for n, L in H.items() if n in keep3 or n in keep10 or n in keepz}
    ok = lambda f: (m := re.match(r'(?:w(.)|h(.)|([ce]))(\d{10})(?:_\d)?\.', f)) and m[4] in H and (m[1] or m[2] or m[3]) in H[m[4]]
    for f in os.listdir(OUT):
        if f not in ('index.json', 'strat.json') and not ok(f): os.remove(f'{OUT}/{f}')
    HH = {n: HH.get(n, (old.get('hh') or {}).get(n, '')) for n in H}
    if len(has) < len(J) * .7: log('troppo poco', len(has), len(J)); return False
    json.dump({'v': 1, 'fz': 3, 'made': int(time.time() * 1000), 'run': f'{run:%Y%m%d%H}', 'src': 'ECMWF IFS', 't3': sorted(n for n in H if n in keep3), 't10': sorted(n for n in H if n in keep10 and ('R' in H[n])), 'th': sorted(n for n in H if 'r' in H[n]), 'tz': sorted(n for n in H if 'z' in H[n] and (n in keepz or n in keep10 or n in keep3)), 'w': {'g': [-180.15, 360, 90.15, 180.3], 'w': 1200, 'h': 601}, 'h': tiles(), 'hh': HH, 'has': H}, open(f'{OUT}/index.json', 'w'), separators=(',', ':'))
    by = {}
    for f in os.listdir(OUT): k = f[:2] if f[0] != 'c' else 'c'; s = os.path.getsize(f'{OUT}/{f}'); by[k] = by.get(k, 0) + s
    log('MB per strato', {k: round(v / 1e6, 1) for k, v in sorted(by.items(), key=lambda q: -q[1])}); log('fatto', len(H), 'momenti', round(sum(by.values()) / 1e6), 'MB', len(os.listdir(OUT)), 'file', round(time.time() - T0), 's'); return True
def test():
    ok = []; c = lambda t, x: (ok.append(bool(x)), print('ok ' if x else 'NO ', t))
    c('heat index 32 °C 70 %: 41', abs(float(heat(np.array([32.]), np.array([70.]))[0]) - 40.5) < 1.2); c('chill -10 °C 30 km/h: -20', abs(float(chill(np.array([-10.]), np.array([30 / 3.6]))[0]) + 19.5) < .8); c('wet bulb 20 °C 50 %: 13.7', abs(float(wetb(20., 50.)) - 13.7) < .3)
    Z = [np.array([100.]), np.array([750.]), np.array([1500.]), np.array([3000.]), np.array([5500.])]; T = [np.array([10.]), np.array([5.]), np.array([0.5]), np.array([-9.]), np.array([-25.])]; z = level(T, Z, 0, Z[0])[0]; c(f'freezing level {z:.0f}', 1500 < z < 1650); g_ = gradient([np.array([x]) for x in (2., 6., 1., -8., -25.)], Z)[0]; c(f'inversion {g_:.1f} °C each 1000 m', 5 < g_ < 7); c('normal air', abs(gradient(T, Z)[0] + 7.7) < .3); c('all frozen', level([x - 20 for x in T], Z, 0, Z[0])[0] == 0)
    g = tiles(); c('pieces cover the world', g[0]['g'][0] < -180 and abs(g[4]['g'][0] + g[4]['g'][1] - 180.15) < .01 and abs(g[7]['g'][3] - g[7]['h'] * .1) < 1e-6); e = rgbr(150)(np.array([[0, 5., 5.]]), np.array([[0, 5., 0]]), np.array([[0, 0, 1.]]), np.array([[0, 0, 0.]])); c('codes of the rain', e[0, 0].sum() == 0 and e[0, 1, 1] == 252 and e[0, 2, 2] == 252)
    global acc, freezing; A_, F_ = acc, freezing; I_ = np.zeros((1801, 3600), np.float32); acc = lambda r, h, k: I_ + (h if k == 'tp' else 0); freezing = lambda r, h: I_ + (h == 24); c('freezing rain only between two freezing moments', float(iced(0, 24, 24).max()) == 0); freezing = lambda r, h: I_ + (h >= 18); c('freezing rain of one window', abs(float(iced(0, 24, 24).max()) - 6) < 1e-6); b_ = np.zeros((9, 9), bool); b_[2, 2] = b_[5:7, 5:7] = True; c('lone cell dropped', blocks(b_).sum() == 4); acc, freezing = A_, F_
    x = np.zeros((1801, 3600), np.float32); x[900, 0] = 9; c('mean of 3 x 3 across the date line', abs(coarse(x)[300, 0] - 1) < 1e-6 and coarse(x).shape == (601, 1200)); print(sum(ok), 'su', len(ok)); return all(ok)
if __name__ == '__main__':
    if sys.argv[1] == 'test': sys.exit(0 if test() else 1)
    OUT = sys.argv[1]; r = main(); open('/tmp/fcw_new', 'w').write('1' if r else ''); sys.exit(0 if r is not False else 1)

"""Sea maps: sea-surface temperature and its anomaly (NOAA OISST v2.1, via ERDDAP) and wave forecast for the next
7 days (Open-Meteo Marine API: ECMWF WAM and other wave models). Writes grid/sea_<layer>_<region>_<i>.png and data/sea.json."""
import os, json, csv, io, math, datetime as dt, urllib.parse, numpy as np
from PIL import Image
import fetch as F
import core as C
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
GRID = os.path.join(ROOT, 'grid'); OUT = os.path.join(ROOT, 'data', 'sea.json')
MARINE = 'https://marine-api.open-meteo.com/v1/marine'
ERDDAP = 'https://coastwatch.pfeg.noaa.gov/erddap/griddap/ncdcOisst21Agg_LonPM180.csv'
LAY = {'sst': (0.0, 32.0), 'ssta': (-5.0, 5.0), 'wave': (0.0, 9.0), 'wper': (0.0, 16.0), 'wind': (0.0, 100.0)}
def log(*a): print('[sea]', *a, flush=True)

def sea_points():
    pts = []
    def add(x0, x1, y0, y1, s):
        for x in np.arange(x0, x1 + 1e-6, s):
            for y in np.arange(y0, y1 + 1e-6, s):
                i, j = C.cell(y, x)
                if 0 <= i < C.LAND.shape[0] and 0 <= j < C.LAND.shape[1] and not C.LAND[i, j]: pts.append((round(float(x), 2), round(float(y), 2)))
    add(6.5, 19.5, 36.5, 45.5, 0.5)                                  # Italian seas
    add(-6, 37, 30.5, 46, 1.0)                                       # Mediterranean
    add(-25, 45, 33, 72, 5.0)                                        # rest of Europe (coarse)
    return sorted(set(pts))

def field(xs, ys, v):
    """sea fields: linear interpolation between the sea points, nearest point beyond them, light smoothing.
    (The thin-plate spline used for the weather anomalies overshoots near sharp coastal gradients: negative wave heights, empty patches.)"""
    from scipy.interpolate import griddata
    from scipy import ndimage
    ok = np.isfinite(v)
    if ok.sum() < 10: return None
    xy = np.c_[np.array(xs)[ok] * np.cos(np.radians(45)), np.array(ys)[ok]]; val = np.array(v, float)[ok]
    sub = (slice(None, None, 3), slice(None, None, 3)); q = np.c_[C.LO[sub].ravel() * np.cos(np.radians(45)), C.LA[sub].ravel()]
    shp = C.LO[sub].shape; g = griddata(xy, val, q, method='linear').reshape(shp); nn = ndimage.gaussian_filter(griddata(xy, val, q, method='nearest').reshape(shp), 8)
    g = ndimage.gaussian_filter(np.where(np.isfinite(g), g, nn), 1.0)   # beyond the outer points: nearest value, strongly smoothed (no blocks)
    f = ndimage.zoom(g, (C.NY / g.shape[0], C.NX / g.shape[1]), order=1)[:C.NY, :C.NX].astype(np.float32)
    f = np.maximum(f, 0) if np.nanmin(val) >= 0 else f
    f[C.LAND] = np.nan; return f
def save(f, layer, idx):
    lo, hi = LAY[layer]
    for r in C.REG:
        m = C.crop(np.isfinite(f).astype(float), r); a = C.crop(np.nan_to_num(f), r) / np.maximum(m, 1e-6)
        e = (1 + np.round((np.clip(a, lo, hi) - lo) / (hi - lo) * 253)).astype(np.uint8); e[m < 0.5] = 0
        Image.fromarray(e, 'L').save(os.path.join(GRID, f'sea_{layer}_{r}_{idx}.png'))

ERDB = 'https://coastwatch.pfeg.noaa.gov/erddap/griddap/'
def _rows(ds, lon0, lon1):
    q = '{v}[(last)][(0.0)][(30.0):2:(72.0)][(%s):2:(%s)]' % (lon0, lon1)
    txt = F.get(ERDB + ds + '.csv?' + ','.join(q.format(v=v) for v in ('sst', 'anom')), tries=2, timeout=180).decode()
    return list(csv.reader(io.StringIO(txt)))[2:]
def oisst():
    """observed SST anomaly (NOAA OISST v2.1); several ERDDAP servers are tried because some refuse cloud IP addresses"""
    rows = None
    for base, ds, zl in (('https://upwell.pfeg.noaa.gov/erddap/griddap/', 'ncdcOisst21NrtAgg_LonPM180', True), ('https://coastwatch.pfeg.noaa.gov/erddap/griddap/', 'ncdcOisst21NrtAgg_LonPM180', True),
                         ('https://erddap.aoml.noaa.gov/hdb/erddap/griddap/', 'SST_OI_DAILY_1981_PRESENT_ML', False)):
        q = 'anom[(last)]' + ('[(0.0)]' if zl else '') + '[(30.0):2:(72.0)][(-25.0):2:(45.0)]'
        try:
            txt = F.get(base + ds + '.csv?' + q, tries=2, timeout=180).decode(); rr = list(csv.reader(io.StringIO(txt))); hdr = rr[0]; rr = rr[2:]
            if (dt.date.today() - dt.date.fromisoformat(rr[0][0][:10])).days > 10: log('OISST', base.split('/')[2], 'fermo al', rr[0][0][:10]); continue
            rows = rr; log('OISST da', base.split('/')[2]); break
        except Exception as e: log('OISST', base.split('/')[2], 'non disponibile:', str(e)[:100])
    if not rows: raise RuntimeError('nessun server OISST raggiungibile')
    il, io_, ia = hdr.index('latitude'), hdr.index('longitude'), hdr.index('anom')
    t = rows[0][0][:10]; xs, ys, an = [], [], []
    for r in rows:
        try:
            y, x = float(r[il]), float(r[io_]); x = x - 360 if x > 180 else x; a_ = float(r[ia])
        except Exception: continue
        if np.isfinite(a_) and abs(a_) < 9: xs.append(x); ys.append(y); an.append(a_)
    log('OISST', t, len(xs), 'punti'); return t, xs, ys, np.array(an)

# ---------------- coastal comuni: offshore point, exposure to each direction (fetch) ----------------
COAST = os.path.join(ROOT, 'data', 'geo', 'coast_pts.json')
def is_sea(x, y):
    i, j = C.cell(y, x)
    return 0 <= i < C.LAND.shape[0] and 0 <= j < C.LAND.shape[1] and not C.LAND[i, j]
def fetch_len(x, y, deg, maxkm=400):
    """distance over the sea (km) from the coastal point towards the direction the waves come from"""
    a = math.radians(deg); dx, dy = math.sin(a) / (111 * math.cos(math.radians(y))), math.cos(a) / 111; started = False
    for k in range(1, maxkm // 2 + 1):
        xx, yy = x + dx * 2 * k, y + dy * 2 * k
        if is_sea(xx, yy): started = True
        elif started: return 2 * k
        elif k > 6: return 2 * k        # still on land after 12 km: sheltered from this side
    return maxkm
def near_sea(x, y):
    i, j = C.cell(y, x)
    return bool((~C.LAND[max(0, i - 1):i + 2, max(0, j - 1):j + 2]).any())
def near_sea2(x, y):   # wider: the land mask is ~5 km, the real coast test is the point-in-comune check
    i, j = C.cell(y, x)
    return bool((~C.LAND[max(0, i - 3):i + 4, max(0, j - 3):j + 4]).any())
def coast_points():
    """coastal comuni: boundary arcs used by one comune only (coast or national border) that lie next to the sea"""
    if os.path.exists(COAST): return json.load(open(COAST))
    T = json.load(open(os.path.join(ROOT, 'data', 'geo', 'comuni.topo.json'))); tr = T['transform']
    arcs = []
    for a in T['arcs']:
        x = y = 0; pts = []
        for dx, dy in a: x += dx; y += dy; pts.append((x * tr['scale'][0] + tr['translate'][0], y * tr['scale'][1] + tr['translate'][1]))
        arcs.append(pts)
    obj = next(iter(T['objects'].values())); use = {}
    def arcids(g):
        if 'arcs' not in g: return []
        return [i if i >= 0 else ~i for r in (g['arcs'] if g['type'] == 'Polygon' else [r for poly in g['arcs'] for r in poly]) for i in r]
    for g in obj['geometries']:
        for i in arcids(g): use[i] = use.get(i, 0) + 1
    # polygons for the point-in-comune test: an arc used once is coast only if, a few hundred metres to one side, there is no comune
    # (the simplified topology also has small gaps between neighbours, which are not coast)
    rings = []
    def ring(idx):
        out = []
        for i in idx: a = arcs[i] if i >= 0 else arcs[~i][::-1]; out += a if not out else a[1:]
        return np.array(out)
    for g in obj['geometries']:
        for poly in ([g['arcs']] if g['type'] == 'Polygon' else g.get('arcs', []) if g['type'] == 'MultiPolygon' else []):
            r = ring(poly[0]); rings.append((r[:, 0].min(), r[:, 0].max(), r[:, 1].min(), r[:, 1].max(), r))
    def inside(x, y):
        for x0, x1, y0, y1, r in rings:
            if x < x0 or x > x1 or y < y0 or y > y1: continue
            xs, ys = r[:, 0], r[:, 1]; c = ((ys > y) != (np.roll(ys, 1) > y)) & (x < (np.roll(xs, 1) - xs) * (y - ys) / (np.roll(ys, 1) - ys + 1e-12) + xs)
            if c.sum() % 2: return True
        return False
    L50 = []
    for r in json.load(open(os.path.join(ROOT, 'data', 'geo', 'land50.json'))):
        r = np.array(r, float)
        if r[:, 0].max() < 5 or r[:, 0].min() > 20 or r[:, 1].max() < 35 or r[:, 1].min() > 48: continue
        L50.append((r[:, 0].min(), r[:, 0].max(), r[:, 1].min(), r[:, 1].max(), r))
    def on_land50(x, y):
        for x0, x1, y0, y1, r in L50:
            if x < x0 or x > x1 or y < y0 or y > y1: continue
            xs, ys = r[:, 0], r[:, 1]; c = ((ys > y) != (np.roll(ys, 1) > y)) & (x < (np.roll(xs, 1) - xs) * (y - ys) / (np.roll(ys, 1) - ys + 1e-12) + xs)
            if c.sum() % 2: return True
        return False
    coast = {}
    def is_coast(i):
        if i in coast: return coast[i]
        a = arcs[i]; ok = 0; n = 0
        for (x0, y0), (x1, y1) in zip(a[:-1], a[1:]):
            mx, my, L = (x0 + x1) / 2, (y0 + y1) / 2, math.hypot(x1 - x0, y1 - y0) or 1e-9
            nx, ny = -(y1 - y0) / L * 0.006, (x1 - x0) / L * 0.006; n += 1
            if near_sea2(mx, my) and any(not inside(mx + k * nx, my + k * ny) and (any(not on_land50(mx + d * k * nx, my + d * k * ny) for d in (3, 6, 10)) or near_sea(mx + 4 * k * nx, my + 4 * k * ny)) for k in (1, -1)): ok += 1   # outside every comune, and sea beyond (Natural Earth or the land mask): not a gap, not a foreign border
        coast[i] = n > 0 and ok / n >= 0.5
        return coast[i]
    out = []
    for g in obj['geometries']:
        if g['type'] not in ('Polygon', 'MultiPolygon'): continue
        cv = [p for i in arcids(g) if use[i] == 1 and is_coast(i) for p in arcs[i]]
        if len(cv) < 2: continue
        # coastal point: the coast vertex closest to the open sea (most sea cells around it)
        def seaness(p):
            i, j = C.cell(p[1], p[0]); return float((~C.LAND[max(0, i - 2):i + 3, max(0, j - 2):j + 3]).mean())
        px, py = max(cv[::max(1, len(cv) // 40)], key=seaness)
        fet = [fetch_len(px, py, d) for d in np.arange(0, 360, 22.5)]                 # 16 directions
        if py > 45.5 and px < 12.2: continue          # northern lake shores (Maggiore, Lugano): no sea
        out.append([g['properties']['name'], g['properties']['prov_acr'], round(px, 4), round(py, 4), fet])
    json.dump(out, open(COAST, 'w'), ensure_ascii=False, separators=(',', ':')); log('comuni costieri', len(out)); return out
def shelter(fet, deg):
    """reduction of the offshore wave height for a short fetch in the direction the waves come from (gulfs, headlands)"""
    k = int(round((deg % 360) / 22.5)) % 16; f = (fet[k] + 0.5 * fet[(k - 1) % 16] + 0.5 * fet[(k + 1) % 16]) / 2
    return float(np.clip((f / 180.0) ** 0.35, 0.25, 1.0))

def frames(hr, key, how):
    """12 frames of 6 hours (3 days) from hourly values"""
    v = [np.nan if x is None else x for x in (hr.get(key) or [])][:72]; out = []
    for f in range(12):
        seg = np.array(v[f * 6:(f + 1) * 6], float)
        out.append(np.nan if not np.isfinite(seg).any() else float(np.nanmax(seg) if how == 'max' else seg[np.isfinite(seg)][len(seg[np.isfinite(seg)]) // 2]))
    return out

def run(today):
    out = {'updated': today.isoformat(), 'ver': dt.datetime.utcnow().strftime('%Y%m%d%H%M'), 'layers': {}, 'arrows': [], 'credits': []}
    HV = 'wave_height,wave_direction,wave_period,sea_surface_temperature'
    try:
        pts = sea_points(); log('punti mare', len(pts))
        res = F.om_points(MARINE, pts, {'hourly': HV, 'forecast_days': 3, 'timezone': 'Europe/Rome'}, weight=1.0)
        times = res[0]['hourly']['time'][:72:6]; n = len(times)
        H, Dd, Pp, T = (np.full((len(pts), n), np.nan) for _ in range(4))
        for i, r in enumerate(res):
            hr = r.get('hourly', {})
            H[i] = frames(hr, 'wave_height', 'max')[:n]; Dd[i] = frames(hr, 'wave_direction', 'mid')[:n]; Pp[i] = frames(hr, 'wave_period', 'max')[:n]; T[i] = frames(hr, 'sea_surface_temperature', 'mid')[:n]
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        for k in range(n):
            save(field(xs, ys, H[:, k]), 'wave', k); save(field(xs, ys, Pp[:, k]), 'wper', k)
        out['layers']['wave'] = {'n': n, 'labels': times, 'lo': LAY['wave'][0], 'hi': LAY['wave'][1]}
        out['layers']['wper'] = {'n': n, 'labels': times, 'lo': LAY['wper'][0], 'hi': LAY['wper'][1]}
        if np.isfinite(T).sum() > 50:
            for k in range(n): save(field(xs, ys, T[:, k]), 'sst', k)
            out['layers']['sst'] = {'n': n, 'labels': times, 'lo': LAY['sst'][0], 'hi': LAY['sst'][1]}
        out['arrows'] = [[p[0], p[1], [None if not np.isfinite(Dd[i, k]) else int(Dd[i, k]) for k in range(n)], [None if not np.isfinite(H[i, k]) else round(float(H[i, k]), 1) for k in range(n)]]
                         for i, p in enumerate(pts) if (abs(p[0] - round(p[0])) < 1e-6 and abs(p[1] - round(p[1])) < 1e-6) or abs(p[0] / 2.5 - round(p[0] / 2.5)) < 1e-6]
        out['credits'].append('Onde e temperatura del mare: Open-Meteo Marine API (ECMWF WAM, Météo-France MFWAM, DWD EWAM; CC BY 4.0)')
        log('mare ok', times[0], '…', times[-1])
    except Exception as e: log('onde non disponibili:', str(e)[:200])
    # ---- wind at 10 m over the Italian seas (every 0.5°), for the coastal close-ups: mean speed and direction per 6-hour frame
    try:
        wp = []                                                        # 0.25° over the Italian seas (denser arrows); open sea only
        for x_ in np.arange(6.5, 19.5 + 1e-6, 0.25):
            for y_ in np.arange(36.5, 45.5 + 1e-6, 0.25):
                i, j = C.cell(y_, x_)
                if 0 <= i < C.LAND.shape[0] and 0 <= j < C.LAND.shape[1] and not C.LAND[i, j]: wp.append((round(float(x_), 2), round(float(y_), 2)))
        res = F.om_points('https://api.open-meteo.com/v1/forecast', wp, {'hourly': 'wind_speed_10m,wind_direction_10m,wind_gusts_10m', 'forecast_days': 3, 'timezone': 'Europe/Rome'}, weight=1.0)
        times = res[0]['hourly']['time'][:72:6]; n = len(times); W = np.full((len(wp), n), np.nan); Wd = np.full((len(wp), n), np.nan); G = np.full((len(wp), n), np.nan)
        for i, r in enumerate(res):
            hr = r.get('hourly', {})
            W[i] = frames(hr, 'wind_speed_10m', 'max')[:n]; Wd[i] = frames(hr, 'wind_direction_10m', 'mid')[:n]; G[i] = frames(hr, 'wind_gusts_10m', 'max')[:n]
        xs, ys = [p[0] for p in wp], [p[1] for p in wp]
        for k in range(n): save(field(xs, ys, W[:, k]), 'wind', k)
        out['layers']['wind'] = {'n': n, 'labels': times, 'lo': LAY['wind'][0], 'hi': LAY['wind'][1]}
        out['warrows'] = [[p[0], p[1], [None if not np.isfinite(Wd[i, k]) else int(Wd[i, k]) for k in range(n)], [None if not np.isfinite(W[i, k]) else int(W[i, k]) for k in range(n)],
                           [None if not np.isfinite(G[i, k]) else int(G[i, k]) for k in range(n)]] for i, p in enumerate(wp)]
        out['credits'].append('Vento: Open-Meteo (modelli ICON, ECMWF; CC BY 4.0)')
        log('vento sul mare:', len(wp), 'punti')
    except Exception as e: log('vento non disponibile:', str(e)[:200])
    # ---- beaches: wave height at the coast of every coastal comune, with the shelter of gulfs and headlands
    try:
        cp = coast_points()
        res = F.om_points(MARINE, [(c[2], c[3]) for c in cp], {'hourly': 'wave_height,wave_direction,wave_period,sea_level_height_msl', 'forecast_days': 3, 'timezone': 'Europe/Rome', 'cell_selection': 'sea'}, weight=1.0)
        times = res[0]['hourly']['time'][:72:6]; rows = []
        for c, r in zip(cp, res):
            hr = r.get('hourly', {}); h, d, pp = frames(hr, 'wave_height', 'max'), frames(hr, 'wave_direction', 'mid'), frames(hr, 'wave_period', 'max')
            hs = [None if not np.isfinite(h[k]) else round(h[k] * (shelter(c[4], d[k]) if np.isfinite(d[k]) else 1.0), 1) for k in range(len(times))]
            rows.append([c[0], c[1], c[2], c[3], hs, [None if not np.isfinite(x) else int(x) for x in d[:len(times)]], [None if not np.isfinite(x) else round(x) for x in pp[:len(times)]],
                         [None if not np.isfinite(x) else round(x, 1) for x in h[:len(times)]],
                         [None if x is None else int(round(x * 100)) for x in (hr.get('sea_level_height_msl') or [])[:72]]])   # sea level (tide + surge), cm, hourly
        json.dump({'updated': today.isoformat(), 'times': times, 'comuni': rows}, open(os.path.join(ROOT, 'data', 'coast.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
        log('spiagge ok:', len(rows), 'comuni costieri')
    except Exception as e: log('spiagge non disponibili:', str(e)[:200])
    try:
        t, xs, ys, an = oisst(); save(field(xs, ys, an), 'ssta', 0)
        out['layers']['ssta'] = {'n': 1, 'labels': [t], 'lo': LAY['ssta'][0], 'hi': LAY['ssta'][1]}
        out['credits'].append('Anomalia del mare: NOAA OISST v2.1 (dominio pubblico), via ERDDAP')
    except Exception as e: log('anomalia del mare non disponibile:', str(e)[:200])
    if out['layers']: json.dump(out, open(OUT, 'w'), ensure_ascii=False, separators=(',', ':'))
    return out

"""The finest open model of a country as numbers, for the box "Alta risoluzione" of the 3-day map (app: fc3.js). Same letters and codes as tools/fc3.py (regional grids, v = 2), one branch per model: hd_<g>
  i  Italy, ICON-2I 2.2 km (ItaliaMeteo-ARPAE, CC BY 4.0), 72 h          c  Germany, Austria, Switzerland, Benelux, ICON-D2 2.2 km (Deutscher Wetterdienst, CC BY 4.0), 48 h
  b  United Kingdom and Ireland, UKV 2 km (Met Office, British Crown copyright, CC BY-SA 4.0), 54 h      h  Canada to 60 N, HRDPS 2.5 km (Environment and Climate Change Canada, Open Government Licence), 48 h
  s  Argentina, Chile, Uruguay, Paraguay, WRF 4 km (Servicio Meteorologico Nacional, CC BY 2.5 AR), 72 h
python tools/fchd.py <g> OUT"""
import os, sys, re, bz2, json, time, datetime as dt, concurrent.futures as cf, threading
import numpy as np
from PIL import Image
from scipy import ndimage
from scipy.spatial import cKDTree
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import adx, fcw, fc3
from adx import get, UTC
LK = threading.Lock(); log = lambda *a: print('[alta risoluzione]', *a, flush=True)
xyz = lambda a, o: np.c_[np.cos(np.radians(a)) * np.cos(np.radians(o)), np.cos(np.radians(a)) * np.sin(np.radians(o)), np.sin(np.radians(a))]
class Base:
    """a model: want = {letter: values at an hour}. Letters: t td (K) rh (%) u v g (m/s) d (m) l m k q (0-1 or %) z sl (m) vis (m) ww; r3 s3 = rain (all) and snow of the 3 hours, mm of water; hs ground (m)"""
    step = 6; ix = None
    def __init__(s): s.LAT = np.arange(s.box[2], s.box[3], s.st); s.LON = np.arange(s.box[0], s.box[1], s.st); s.C = {}
    def grid(s, la, lo, lim):
        lo = np.where(lo > 180, lo - 360, lo); GO, GA = np.meshgrid(s.LON, s.LAT); d, ix = cKDTree(xyz(la.ravel(), lo.ravel())).query(xyz(GA.ravel(), GO.ravel()), workers=-1); s.ix = ix.reshape(GA.shape); s.ok = d.reshape(GA.shape) < lim; log('griglia', la.size, '->', GA.shape, 'coperto', round(float(s.ok.mean()), 3))
    def on(s, v): o = v.ravel()[s.ix].astype(np.float32); o[~s.ok] = np.nan; return o
    def prep(s, H): pass
    def msgs(s, raw):
        import eccodes
        p = f'/tmp/hd_{threading.get_ident()}.grb'; open(p, 'wb').write(bz2.decompress(raw) if raw[:3] == b'BZh' else raw); o = []
        with open(p, 'rb') as fh:
            while True:
                g = eccodes.codes_grib_new_from_file(fh)
                if g is None: break
                eccodes.codes_set(g, 'missingValue', 1e20); v = eccodes.codes_get_values(g).astype(np.float32); v[v > 1e19] = np.nan
                if s.ix is None and s.ll:
                    with LK:
                        if s.ix is None: s.grid(eccodes.codes_get_array(g, 'latitudes'), eccodes.codes_get_array(g, 'longitudes'), s.lim)
                o.append((int(eccodes.codes_get(g, 'endStep', ktype=int)), v)); eccodes.codes_release(g)
        os.remove(p); return o
    ll = True
    def acc3(s, k, h):
        a = s.f(k, h)
        if a is None: return None
        if h <= 3: return np.clip(a, 0, None)
        b = s.f(k, h - 3); return None if b is None else np.clip(a - b, 0, None)
class Italy(Base):
    src, step, hours, st, box, lim = 'ICON-2I · ItaliaMeteo-ARPAE', 12, 72, .02, (3.02, 21.98, 33.72, 48.86), .0006
    U = 'https://meteohub.agenziaitaliameteo.it/nwp/ICON-2I_SURFACE_PRESSURE_LEVELS/'; V = {'t': 'T_2M', 'td': 'TD_2M', 'u': 'U_10M', 'v': 'V_10M', 'g': 'VMAX_10M', 'd': 'H_SNOW', 'l': 'CLCL', 'm': 'CLCM', 'k': 'CLCH', 'q': 'CLCT', 'z': 'HZEROCL', 'sl': 'SNOWLMT', 'ww': 'WW', 'r': 'TOT_PREC', 's': 'SNOW_GSP', 's2': 'SNOW_CON', 'gr': 'GRAU_GSP', 'cp': 'CAPE_ML', 'li': 'LPI', 'hs': 'HSURF'}
    def run_ok(s, r): return bool(re.search(r'href="[^"]+\.grib2?"', (get(f'{s.U}{r:%Y%m%d%H}/TOT_PREC/', 40, 1) or b'').decode('utf8', 'replace'))) and bool(re.search(r'href="[^"]+\.grib2?"', (get(f'{s.U}{r:%Y%m%d%H}/VMAX_10M/', 40, 1) or b'').decode('utf8', 'replace')))
    def prep(s, H):
        def one(k):
            u = f'{s.U}{s.run:%Y%m%d%H}/{s.V[k]}/'; f = re.findall(r'href="([^"]+\.grib2?)"', (get(u, 60) or b'').decode('utf8', 'replace')); raw = get(u + f[0], 400) if f else None
            if not raw: log('manca', k); return
            for h, v in s.msgs(raw):
                if h in H or k == 'hs' or (k in ('g', 'li') and any(q - 2 <= h <= q for q in H)): s.C[k, h] = v
        with cf.ThreadPoolExecutor(3) as ex: list(ex.map(one, s.V))
        for h in [q for k, q in list(s.C) if k == 's2']:
            if ('s', h) in s.C: s.C['s', h] = s.C['s', h] + s.C['s2', h]
        for h in H:
            G = [s.C['g', q] for q in (h - 2, h - 1, h) if ('g', q) in s.C]
            if G: s.C['gm', h] = np.max(G, 0)
    def f(s, k, h):
        if k == 'hs': return next((s.on(v) for (a, _), v in s.C.items() if a == 'hs'), None)
        v = s.C.get(('gm' if k == 'g' else k, h)); return None if v is None else s.on(v)
class Dach(Base):
    src, step, hours, st, box, lim, ll = 'ICON-D2 · DWD', 3, 48, .02, (-3.4, 19.8, 43.4, 57.8), .0006, False
    U = 'https://opendata.dwd.de/weather/nwp/v1/m/icon-d2/p/'; V = {'t': 'T_2M', 'td': 'TD_2M', 'u': 'U_10M', 'v': 'V_10M', 'g': 'VMAX_10M', 'd': 'H_SNOW', 'l': 'CLCL', 'm': 'CLCM', 'k': 'CLCH', 'q': 'CLCT', 'z': 'HZEROCL', 'sl': 'SNOWLMT', 'ww': 'WW', 'r': 'TOT_PREC', 's': 'SNOW_GSP', 'gr': 'GRAU_GSP', 'cp': 'CAPE_ML', 'li': 'LPI_MAX', 'hs': 'HSURF'}
    def url(s, r, k, h): return f'{s.U}{k}/r/{r:%Y-%m-%dT%H}%3A00/s/PT{h:03d}H00M.grib2'
    def run_ok(s, r): return get(s.url(r, 'TOT_PREC', 48), 40, 1) is not None and get(s.url(r, 'VMAX_10M', 48), 40, 1) is not None
    def prep(s, H): q = lambda k: s.msgs(get(s.url(s.run, k, 0), 120))[-1][1]; s.grid(q('CLAT'), q('CLON'), s.lim)
    def one(s, k, h):
        if (k, h) not in s.C: raw = get(s.url(s.run, s.V[k], h), 90); s.C[k, h] = s.on(s.msgs(raw)[-1][1]) if raw else None
        return s.C[k, h]
    def f(s, k, h):
        if k == 'hs': return s.one('hs', 0)
        if k not in s.V: return None
        if k != 'g': return s.one(k, h)
        G = [x for x in (s.one('g', q) for q in (h - 2, h - 1, h) if q > 0) if x is not None]; return np.fmax.reduce(G) if G else None
class Britain(Base):
    src, step, hours, st, box = 'UKV · Met Office', 6, 54, .02, (-14., 5.5, 48.6, 61.5)
    U = 'https://met-office-atmospheric-model-data.s3.eu-west-2.amazonaws.com/uk-deterministic-2km/'; V = {'t': 'temperature_at_screen_level', 'td': 'temperature_of_dew_point_at_screen_level', 'ws': 'wind_speed_at_10m', 'wd': 'wind_direction_at_10m', 'l': 'cloud_amount_of_low_cloud', 'm': 'cloud_amount_of_medium_cloud', 'k': 'cloud_amount_of_high_cloud', 'q': 'cloud_amount_of_total_cloud', 'z': 'height_AGL_at_freezing_level', 'vis': 'visibility_at_screen_level', 'hs': 'height_of_orography', 'zw': 'height_AGL_at_wet_bulb_freezing_level'}
    def url(s, r, k, h): return f'{s.U}{r:%Y%m%dT%H%MZ}/{r + dt.timedelta(hours=h):%Y%m%dT%H%MZ}-PT{h:04d}H00M-{k}.nc'
    def run_ok(s, r): return get(s.url(r, 'precipitation_accumulation-PT01H', 54), 40, 1) is not None
    def nc(s, k, h):
        if (k, h) in s.C: return s.C[k, h]
        raw = get(s.url(s.run, k, h), 90); s.C[k, h] = None
        if raw:
            import netCDF4
            with LK:
                d = netCDF4.Dataset('m', memory=raw); v = next(n for n in d.variables if d[n].dimensions[-2:] == ('projection_y_coordinate', 'projection_x_coordinate')); a = np.ma.filled(np.ma.squeeze(d[v][:]).astype(np.float32), np.nan)
                if s.ix is None:
                    from pyproj import CRS, Transformer
                    g = d['lambert_azimuthal_equal_area']; crs = CRS.from_cf({q: g.getncattr(q) for q in g.ncattrs()}); x, y = d['projection_x_coordinate'][:], d['projection_y_coordinate'][:]; GO, GA = np.meshgrid(s.LON, s.LAT); X, Y = Transformer.from_crs('EPSG:4326', crs, always_xy=True).transform(GO, GA)
                    i, j = np.rint((Y - y[0]) / (y[1] - y[0])).astype(int), np.rint((X - x[0]) / (x[1] - x[0])).astype(int); s.ok = (i >= 0) & (j >= 0) & (i < y.size) & (j < x.size); s.ix = np.clip(i, 0, y.size - 1) * x.size + np.clip(j, 0, x.size - 1); log('griglia UKV', a.shape, 'coperto', round(float(s.ok.mean()), 3))
                d.close()
            s.C[k, h] = s.on(a)
        return s.C[k, h]
    def f(s, k, h):
        n = lambda q: s.nc(s.V[q], h)
        if k in 'uv':
            a, b = n('ws'), n('wd'); return None if a is None or b is None else -a * (np.sin if k == 'u' else np.cos)(np.radians(b))
        if k == 'g': G = [x for x in (s.nc('wind_gust_at_10m_max-PT01H', q) for q in (h - 2, h - 1, h) if q > 0) if x is not None]; return np.fmax.reduce(G) if G else None
        if k == 'hs': return s.nc(s.V['hs'], s.h0)
        if k in ('z', 'sl'): a, b = n('z' if k == 'z' else 'zw'), s.f('hs', 0); return None if a is None or b is None else np.nan_to_num(a) + np.clip(b, 0, None)
        return n(k) if k in s.V else None
    def acc3(s, k, h): G = [s.nc({'r': 'precipitation', 's': 'snowfall'}[k] + '_accumulation-PT01H', q) for q in range(max(1, h - 2), h + 1)]; return None if any(x is None for x in G) else sum(G) * 1000
class Canada(Base):
    src, step, hours, st, box, lim = 'HRDPS · ECCC', 6, 48, .03, (-141., -51.5, 41., 61.), .0006
    U = 'https://dd.weather.gc.ca/today/model_hrdps/continental/2.5km/'; V = {'t': 'TMP_AGL-2m', 'td': 'DPT_AGL-2m', 'u': 'UGRD_AGL-10m', 'v': 'VGRD_AGL-10m', 'g': 'GUST-Max_AGL-10m', 'd': 'SNOD_Sfc', 'q': 'TCDC_Sfc', 'r': 'APCP_Sfc', 's': 'WEASN_Sfc', 'fz': 'WEAFR_Sfc', 'hs': 'HGT_Sfc'}
    def url(s, r, k, h): return f'{s.U}{r:%H}/{h:03d}/{r:%Y%m%dT%H}Z_MSC_HRDPS_{k}_RLatLon0.0225_PT{h:03d}H.grib2'
    def run_ok(s, r): return get(s.url(r, 'APCP_Sfc', 48), 40, 1) is not None
    def one(s, k, h):
        if (k, h) not in s.C: raw = get(s.url(s.run, s.V[k], h), 120); s.C[k, h] = s.on(s.msgs(raw)[-1][1]) if raw else None
        return s.C[k, h]
    def f(s, k, h): return s.one('hs', 0) if k == 'hs' else s.one(k, h) if k in s.V else None
class Plata(Base):
    src, step, hours, st, box, lim = 'WRF · SMN Argentina', 6, 72, .04, (-76., -52., -56., -18.5), .001
    U = 'https://smn-ar-wrf.s3.us-west-2.amazonaws.com/DATA/WRF/DET/'
    def url(s, r, h): return f'{s.U}{r:%Y/%m/%d/%H}/WRFDETAR_01H_{r:%Y%m%d_%H}_{h:03d}.nc'
    def run_ok(s, r): return get(s.url(r, 72), 200, 1) is not None
    def nc(s, h):
        if h in s.C: return s.C[h]
        raw = get(s.url(s.run, h), 300); s.C[h] = {}
        if raw:
            import netCDF4
            with LK:
                d = netCDF4.Dataset('m', memory=raw); q = lambda n: np.ma.filled(d[n][0].astype(np.float32), np.nan)
                if s.ix is None: s.grid(np.asarray(d['lat'][:]), np.asarray(d['lon'][:]), s.lim)
                s.C[h] = {k: s.on(q(n)) for k, n in (('pp', 'PP'), ('t', 'T2'), ('rh', 'HR2'), ('ws', 'magViento10'), ('wd', 'dirViento10'), ('z', 'Freezing_level'))}; d.close()
        return s.C[h]
    def f(s, k, h):
        D = s.nc(h)
        if not D: return None
        if k in 'uv': return -D['ws'] * (np.sin if k == 'u' else np.cos)(np.radians(D['wd']))
        return D['t'] + 273.15 if k == 't' else D.get(k)
    def acc3(s, k, h):
        G = [s.nc(q) for q in range(max(1, h - 2), h + 1)]
        return None if not all(G) else sum(np.nan_to_num(g['pp']) * (1 if k == 'r' else np.clip((2 - g['t']) / 1.5, 0, 1)) for g in G)
def pellets(gr, r, cape, st):
    """graupel that a person would call so. The one-moment microphysics of ICON calls graupel also the flakes that collect cloud droplets inside steady snow against the mountains (1 Jan 2027 on the Alps: CAPE 0 J/kg, 5-30 % of a snowfall of 10-20 mm).
    Snow pellets fall from showers: we ask for some convective energy within about 12 km (none under 30 J/kg, full from 80: the cold showers of winter have little) and for graupel to be a real part of what falls (none under 15 %, full from 35 %)"""
    c = ndimage.maximum_filter(np.nan_to_num(cape), max(3, 2 * round(12 / (st * 111)) + 1)); gr, r = np.nan_to_num(gr), np.nan_to_num(r)
    return gr * np.clip((c - 30) / 50, 0, 1) * np.clip((gr / np.maximum(r, .1) - .15) / .2, 0, 1)
def hailrisk(cape, lpi, z, st):
    """0-3 = none, possible, likely, strong: energy of the storms and lightning potential (strong ascent through the layer where hail grows) together, the weaker of the two decides; less with the freezing level very low or very high.
    The limits are a first choice, to be checked on the reports of the coming summer"""
    n = max(3, 2 * round(10 / (st * 111)) + 1); a = np.interp(np.nan_to_num(ndimage.maximum_filter(np.nan_to_num(cape), n)), [250, 600, 1200, 2000], [0, 1, 2, 3]); b = np.interp(ndimage.maximum_filter(np.nan_to_num(lpi), n), [.5, 2, 10, 25], [0, 1, 2, 3]); f = np.interp(np.nan_to_num(z, nan=3000.), [1300, 2000, 4300, 5000], [.3, 1, 1, .5]) if z is not None else 1
    return ndimage.gaussian_filter(np.minimum(a, b) * f, n / 4)
M = {'i': Italy, 'c': Dach, 'b': Britain, 'h': Canada, 's': Plata}
def main(g, out):
    os.makedirs(out, exist_ok=True); fc3.OUT = fcw.OUT = out; t0 = time.time(); now = dt.datetime.now(UTC); m = M[g](); a = now.replace(minute=0, second=0, microsecond=0); a = a.replace(hour=a.hour // 3 * 3) + dt.timedelta(hours=3); run = None
    for bk in range(2, 37):
        r = (now - dt.timedelta(hours=bk)).replace(minute=0, second=0, microsecond=0)
        if r.hour % m.step == 0 and m.run_ok(r): run = r; break
    if not run: log(g, 'nessuna corsa'); return False
    old = {}
    try: old = json.load(open(f'{out}/index.json'))
    except Exception: pass
    if old.get('run') == f'{run:%Y%m%d%H}' and not os.environ.get('FORCE'): log('gia fatta', run); return True
    # rain of the runs before, for the same hours: showers at 2 km look true but are often some kilometres away, so the app says how many of the last runs have rain nearby. p = rain of the run before (kept for the next time), y = 10 x runs compared + runs with at least 0.5 mm within 15 km
    past = {}; red = lambda p: np.asarray(Image.open(p).convert('RGB'))[..., 0].copy()
    for e in os.listdir(out):
        if re.match(r'[rp]\d{10}\.webp$', e):
            try: past.setdefault(e[1:11], {})[e[0]] = red(f'{out}/{e}')
            except Exception as x: log('corsa prima', e, repr(x)[:80])
    m.run = run; T = [a + dt.timedelta(hours=3 * k) for k in range(25)]; hs = {t: int((t - run).total_seconds() // 3600) for t in T}; hs = {t: h for t, h in hs.items() if 3 <= h <= m.hours}; hm = max(hs.values()); m.h0 = min(hs.values()); H = sorted(set(hs.values()) | {h - 3 for h in hs.values()} | set(range(hm % 3, hm + 1, 3))); log(g, run, 'ore', m.h0, hm); m.prep(set(H)); has, TT = {}, {}
    with cf.ThreadPoolExecutor(4) as ex: TT = {h: v - 273.15 for h, v in ex.map(lambda h: (h, m.f('t', h)), H) if v is not None}
    z = m.f('hs', 0); C = fc3.Clim(m.LAT, m.LON, z); ok = ndimage.binary_erosion(m.ok, iterations=10, border_value=0); fcw.pack('mask', ndimage.gaussian_filter(ok.astype(np.float32), 5)[::-1] * 254)
    def one(q):
        t, h = q; n = f'{t:%Y%m%d%H}'
        if h not in TT: log('manca', h); return n, None
        t2 = TT[h]; f = lambda k: m.f(k, h); u, v = f('u'), f('v')
        if u is None or v is None: log('manca il vento', h); return n, None
        L, X = {'t': t2}, {}; r, sn = m.acc3('r', h), m.acc3('s', h); ww = f('ww'); w0 = np.round(np.nan_to_num(ww)) if ww is not None else None
        if r is not None:
            sn = np.zeros_like(t2) if sn is None else np.clip(sn, 0, None); fz = m.acc3('fz', h) if g == 'h' else None; ice = (fz > .2 * r) & (r > .1) if fz is not None else np.isin(w0, (56, 57, 66, 67)) if w0 is not None else np.zeros(t2.shape, bool)
            X['r'] = fcw.rgbr(150)(r, np.clip(sn, 0, r), ndimage.maximum_filter(ice.astype(np.float32), 3), (t2 < .8).astype(np.float32)); L['n'] = fc3.fresh(np.nan_to_num(sn), np.minimum(np.nan_to_num(t2), 0))
        gp = m.acc3('gr', h) if g in 'ic' else None      # graupel (snow pellets) of the model, mm of water in the 3 hours
        cp = [x for x in (m.f('cp', q) for q in (h, h - 3) if q > 0) if x is not None] if gp is not None and r is not None else []
        if cp: X['u'] = fc3.ENC['r'](pellets(gp, r, np.fmax.reduce(cp), m.st))      # without the energy we cannot tell showers from steady snow: no map rather than a wrong one
        if g in 'ic':
            cq = [x for x in (m.f('cp', w) for w in (h, h - 3) if w > 0) if x is not None]; lq = [x for x in (m.f('li', w) for w in (h - 2, h - 1, h) if w > 0) if x is not None]
            if cq and lq: X['e'] = hailrisk(np.fmax.reduce(cq), np.fmax.reduce(lq), f('z'), m.st) * 80
        d = f('d')
        if d is not None: L['d'] = d * 100
        gu = f('g')
        if gu is not None: L['g'] = gu * 3.6
        A = fc3.mean24({k - hm % 3: x for k, x in TT.items() if k % 3 == hm % 3}, h - hm % 3, hm - hm % 3) if hm >= 24 else None
        if A is not None: L['a'] = A - C.at(t)
        for k in 'lmkq':
            c = f(k)
            if c is not None: X[k] = np.clip(c, 0, 1) * 254 if g == 'b' else c * 2.54
        ws = np.hypot(u, v); X['i'] = (fcw.chill(t2, ws) + 80) * 2; td, rh = f('td'), f('rh')
        if td is not None: rh = fcw.rhum(t2, np.minimum(td - 273.15, t2))
        if rh is not None:
            rh = np.clip(rh, 1, 100); X['h'] = (fcw.heat(t2, rh) + 80) * 2; X['x'] = rh * 2; mist = np.clip((rh - 94) / 4, 0, 1) * .45 * (np.nan_to_num(r if r is not None else 0 * t2) < .2); vis = f('vis')
            if vis is not None: X['f'] = np.clip(1 - vis / 5000, 0, 1) * np.clip((rh - 85) / 6, 0, 1) * np.clip((2 - np.nan_to_num(r)) / 1.5, 0, 1) * 254
            elif w0 is not None: X['f'] = np.maximum(ndimage.gaussian_filter(np.isin(w0, (45, 48)).astype(np.float32), .8) * .93, ndimage.gaussian_filter(np.nan_to_num(mist), .8)) * 254
        if 'l' in X and 'm' in X: X['Y'] = fcw.sole(X['l'] / 254, X['m'] / 254, X['f'] / 254 if 'f' in X else None, m.LAT, m.LON, t)
        zt, sl = f('z'), f('sl'); gr = np.clip(np.nan_to_num(z), 0, None) if z is not None else 0 * t2
        if zt is not None:
            zt = np.nan_to_num(zt); X['z'] = np.clip(fcw.below(zt, gr, t2, 0, m.st), 0, 6000) / 24; tw = fcw.wetbulb(t2, rh if rh is not None else 80)
            if sl is not None and g != 'b': w = np.nan_to_num(sl, nan=9999); X['s'] = np.clip(fcw.below(np.where(w > 9000, np.where(zt > gr + 700, zt - 300, gr), np.where(w < 0, gr, w)), gr, tw, 1.3, m.st), 0, 6000) / 24
            elif sl is not None: X['s'] = np.clip(fcw.below(np.nan_to_num(sl) - 100, gr, tw, 1.3, m.st), 0, 6000) / 24
        X['v'] = np.concatenate([v * 2 + 128, u * 2 + 128]); has_ = fc3.regional('', n, L, X); q = past.get(n, {})
        if r is not None and 'r' in q and os.path.exists(f'{out}/r{n}.webp'):
            now_ = red(f'{out}/r{n}.webp')
            if q['r'].shape == now_.shape:
                w = max(3, 2 * round(15 / (m.st * 111)) + 1); lim = 1 + 253 * np.log1p(.5) / np.log1p(150); L_ = [now_, q['r']] + ([q['p']] if q.get('p') is not None and q['p'].shape == now_.shape else [])
                fcw.pack('y' + n, 10 * len(L_) + sum((ndimage.maximum_filter(z, w) >= lim).astype(np.float32) for z in L_)); fcw.pack('p' + n, q['r'].astype(np.float32)); has_ = has_ + 'yp' if isinstance(has_, str) else list(has_) + ['y', 'p']
        return n, has_
    with cf.ThreadPoolExecutor(2) as ex: has = {n: x for n, x in ex.map(one, sorted(hs.items())) if x}
    for e in os.listdir(out):
        k = re.match(r'(\w)(\d{10})\.webp', e)
        if k and (k[2] not in has or k[1] not in has[k[2]]): os.remove(f'{out}/{e}')
    st = m.st; json.dump({'v': 2, 'made': int(time.time() * 1000), 'msk': 'mask', 'run': f'{run:%Y%m%d%H}', 'src': m.src, 'g': [round(float(m.LON[0]) - st / 2, 4), round(m.LON.size * st, 4), round(float(m.LAT[-1]) + st / 2, 4), round(m.LAT.size * st, 4)], 'w': m.LON.size, 'h': m.LAT.size, 'has': has}, open(f'{out}/index.json', 'w'), separators=(',', ':'))
    log(g, 'fatto', len(has), 'momenti', sorted(next(iter(has.values()))), round(sum(os.path.getsize(f'{out}/{e}') for e in os.listdir(out)) / 1e6, 1), 'MB,', round(time.time() - t0), 's'); return len(has) > 4
if __name__ == '__main__': sys.exit(0 if main(sys.argv[1], sys.argv[2]) else 1)

"""High-resolution fields for three Premium maps, one picture every 3 hours for the next 72 hours (branch 'premhd', no history):
  egeo   (Meltemi)              ICON-EU, about 6.5 km (Deutscher Wetterdienst, CC BY 4.0): gusts and wind over the Aegean, with room around it
  foehn  (north-westerly föhn)  ICON-2I, 2.2 km (ItaliaMeteo-ARPAE, CC BY 4.0): wind, temperature, dryness and the three cloud layers over the whole Alps,
                                so that the clouds banked against the northern side and the clear dry air of the southern one are both seen
  jp     (sea-effect snow)      ICON global, 13 km (Deutscher Wetterdienst, CC BY 4.0): snow and rain of every 3 hours, clouds, wind
Each area: OUT/<area>_a_<k>.png  R = strongest gust of the 3 hours (km/h, 0-250), G, B = 10 m wind towards east / north (m/s x 3 + 128)
           OUT/<area>_b_<k>.png  R, G, B = low, middle, high clouds (0-250 = 0-100 %, mean of the 3 hours)
           OUT/<area>_c_<k>.png  R = temperature ((°C + 60) x 2), G = snow of the 3 hours, B = rain of the 3 hours (mm of water, log scale of tools/rain_grid.py)
           foehn only: _d_<k>.png R = föhn intensity 0-250, G = relative humidity %
k = 0 first 3 hours. OUT/<area>.json = {run, box [west, north, east, south], w, h, times [UTC start of each step], credit}. Nothing is computed for Japan: only the
fields of the model as they are, summed over 3 hours. Usage: python tools/prem_hd.py OUT [area ...]"""
import os, sys, re, json, datetime as dt
import numpy as np
from PIL import Image
OUT = sys.argv[1]; WANT = sys.argv[2:] or ['egeo', 'foehn', 'jp']; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); N = 24
def log(*a): print('[prem_hd]', *a, flush=True)
AREA = {'egeo': (20.6, 41.6, 29.6, 33.8, .0625), 'foehn': (5.0, 48.4, 14.0, 43.2, .02), 'jp': (122.0, 47.5, 149.0, 31.0, .125)}
def enc(v): v = np.nan_to_num(v); return np.where(v < .05, 0, np.clip(np.round(1 + 253 * np.log1p(np.clip(v, 0, 150)) / np.log1p(150)), 1, 254))
u8 = lambda a, hi=255: np.clip(np.round(np.nan_to_num(a)), 0, hi).astype(np.uint8)
def grid(k): w, n, e, s, st = AREA[k]; return np.arange(n - st / 2, s, -st), np.arange(w + st / 2, e, st)
def save(k, i, let, *ch):
    a = [u8(c) for c in ch]; a += [np.zeros_like(a[0])] * (3 - len(a)); Image.fromarray(np.stack(a, -1)).save(f'{OUT}/{k}_{let}_{i}.png', compress_level=9)
def done(k, run, credit): la, lo = grid(k); w, n, e, s, st = AREA[k]; json.dump({'v': 1, 'run': f'{run:%Y-%m-%dT%H}:00Z', 'box': [w, round(n, 4), round(float(lo[-1] + st / 2), 4), round(float(la[-1] - st / 2), 4)], 'w': len(lo), 'h': len(la), 'times': [int((run + dt.timedelta(hours=3 * i)).replace(tzinfo=dt.timezone.utc).timestamp() * 1000) for i in range(N)], 'credit': credit}, open(f'{OUT}/{k}.json', 'w')); log(k, 'pronta, corsa', run)
def fresh(k, run):
    try: return json.load(open(f'{OUT}/{k}.json'))['run'] == f'{run:%Y-%m-%dT%H}:00Z' and not os.environ.get('FORCE')
    except Exception: return False
def cl(x): return np.clip(x, 0, 1)
def dirin(D, a, b):
    """1 where the direction is inside the sector a-b (clockwise), falling to 0 in 25 degrees outside it"""
    m = (a + ((b - a) % 360) / 2) % 360; h = ((b - a) % 360) / 2; d = np.abs((D - m + 180) % 360 - 180); return cl(1 - (d - h) / 25)
def wind(U, V): return np.hypot(U, V) * 3.6, (np.degrees(np.arctan2(-U, -V)) + 360) % 360

# ---------------- the DWD models (reader of tools/icon_d2.py: native triangular grid, nearest cell)
_M = []
def dwd(k, path):
    from concurrent.futures import ThreadPoolExecutor
    if not _M:
        os.environ['MODEL'] = 'eu'; av = sys.argv; sys.argv = [av[0], '/tmp/ph_unused']
        try: import icon_d2 as D2
        finally: sys.argv = av
        _M.append((D2, D2.B))
    D2, B0 = _M[0]; D2.B = B0.replace('icon-eu', path); D2.LAT, D2.LON = grid(k); D2._IDX = None
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None, minute=0, second=0, microsecond=0); run = None
    for h in range(2, 30):
        r = now - dt.timedelta(hours=h)
        if r.hour % (6 if k == 'egeo' else 12) == 0 and D2.get(D2.url(r, 'v_10m', 72), 60) is not None: run = r; break
    if not run: log(k, 'nessuna corsa completa'); return
    if fresh(k, run): log(k, 'già alla corsa', run); return
    D2.RUN = run; f0 = D2.field(run, 'u_10m', 3); assert f0 is not None      # the first one builds the index of the grid, then several at a time
    def F(v, s):
        try: q = D2.field(run, v, s); return None if q is None else q[2]
        except Exception as e: log(k, v, s, repr(e)[:80]); return None
    ex = ThreadPoolExecutor(4); get = lambda v, S: dict(zip(S, ex.map(lambda s: F(v, s), S))); T3 = list(range(3, 73, 3)); jp = k == 'jp'
    U, V, TT = get('u_10m', T3), get('v_10m', T3), get('t_2m', T3); X = get('vmax_10m', T3 if jp else list(range(1, 73))); C = {v: get(v, T3) for v in ('clcl', 'clcm', 'clch')}; z = np.zeros_like(f0[2])
    P = {v: get(v, [0] + T3) for v in (('snow_gsp', 'snow_con', 'rain_gsp', 'rain_con') if jp else ('tot_prec',))}
    dif = lambda v, i: np.clip((P[v][T3[i]] if P[v].get(T3[i]) is not None else z) - (P[v][([0] + T3)[i]] if P[v].get(([0] + T3)[i]) is not None else z), 0, None)
    for i, s in enumerate(T3):
        u, v = U[s], V[s]; g = [X[q] for q in ((s,) if jp else (s - 2, s - 1, s)) if X.get(q) is not None]
        if u is None or v is None or not g: raise SystemExit(f'{k}: passo {s} incompleto, restano i dati di prima')
        save(k, i, 'a', np.max(g, 0) * 3.6, u * 3 + 128, v * 3 + 128); save(k, i, 'b', *[(C[c][s] if C[c][s] is not None else z) * 2.5 for c in ('clcl', 'clcm', 'clch')])
        t = TT[s] if TT[s] is not None else z + 213.15; save(k, i, 'c', (t - 273.15 + 60) * 2, enc(dif('snow_gsp', i) + dif('snow_con', i)) if jp else z, enc(dif('rain_gsp', i) + dif('rain_con', i) if jp else dif('tot_prec', i)))
    done(k, run, ('ICON' if jp else 'ICON-EU') + ' · Deutscher Wetterdienst (CC BY 4.0)'); log(k, 'raffica massima', round(float(max(np.nanmax(X[s]) for s in X if X[s] is not None) * 3.6)), 'km/h', 'neve max 3 h', round(float(max((dif('snow_gsp', i) + dif('snow_con', i)).max() for i in range(N))), 1) if jp else '')

# ---------------- ICON-2I over the Alps
def foehn():
    from scipy import ndimage
    import mvdeep as MVD
    I2, DS, k = MVD.I2, 'ICON-2I_SURFACE_PRESSURE_LEVELS', 'foehn'; la, lo = grid(k); GO, GA = np.meshgrid(lo, la); ix = {}
    def one(r, var, acc=False):
        fl = re.findall(r'href="([^"]+\.grib2?)"', I2.get(f'{MVD.NWP}{DS}/{r}/{var}/').decode('utf8', 'replace')); p = f'/tmp/ph_{var}.grib'; open(p, 'wb').write(I2.get(f'{MVD.NWP}{DS}/{r}/{var}/{fl[0]}'))
        try: lat, lon, F = MVD.read_acc(p) if acc else MVD.read_inst(p, set(range(0, 73)))
        finally: os.remove(p)
        s = next(iter(F.values())).shape
        if s not in ix:
            if lat.ndim == 1: ix[s] = ('r', (GA - lat[0]) / (lat[1] - lat[0]), (GO - lon[0]) / (lon[1] - lon[0]))
            else:
                from scipy.spatial import cKDTree
                d, q = cKDTree(np.c_[lon.ravel() * .69, lat.ravel()]).query(np.c_[GO.ravel() * .69, GA.ravel()]); ix[s] = ('k', q.reshape(GA.shape), (d > .05).reshape(GA.shape))
            log('griglia ICON-2I', s, 'lat', round(float(lat.min()), 2), round(float(lat.max()), 2), 'lon', round(float(lon.min()), 2), round(float(lon.max()), 2))
        m, a, b = ix[s]; bad = (lambda A: np.where(A > 1e6, np.nan, A)); return {h: (ndimage.map_coordinates(bad(A).astype(np.float32), [a, b], order=1, mode='constant', cval=np.nan) if m == 'r' else np.where(b, np.nan, A.ravel()[a])).astype(np.float32) for h, A in F.items()}
    for r in reversed(MVD.runs_of(DS)[-3:]):
        run = dt.datetime.strptime(r, '%Y%m%d%H')
        if fresh(k, run): log(k, 'già alla corsa', run); return
        try:
            D = {'P': one(r, 'TOT_PREC', True)}
            if max(D['P']) < 72: log(k, 'corsa', r, 'incompleta'); continue
            for n, v in (('U', 'U_10M'), ('V', 'V_10M'), ('T', 'T_2M'), ('L', 'CLCL'), ('M', 'CLCM'), ('H', 'CLCH')): D[n] = one(r, v)
            for n, v in (('G', 'VMAX_10M'), ('TD', 'TD_2M'), ('RH', 'RELHUM_2M'), ('S', 'PMSL')):
                try: D[n] = one(r, v)
                except Exception as e: log(v, 'non c’è:', repr(e)[:80])
        except Exception as e: log(k, 'corsa', r, 'non leggibile', repr(e)[:160]); continue
        mean = lambda n, i: np.nanmean([D[n][h] for h in (3 * i + 1, 3 * i + 2, 3 * i + 3) if h in D[n]], 0); at = lambda A, x, y: float(A[np.abs(la - y).argmin(), np.abs(lo - x).argmin()])
        for i in range(N):
            U, V, T = mean('U', i), mean('V', i), mean('T', i) - 273.15; sp, dr = wind(U, V)
            g = np.nanmax([D['G'][h] for h in (3 * i + 1, 3 * i + 2, 3 * i + 3) if h in D['G']], 0) * 3.6 if 'G' in D else sp * 1.6
            if 'RH' in D: RH = mean('RH', i)
            elif 'TD' in D: e = lambda t: np.exp(17.62 * t / (243.12 + t)); RH = 100 * e(mean('TD', i) - 273.15) / e(T)
            else: RH = np.full_like(T, 60)
            dP = 0
            if 'S' in D: p = mean('S', i); dP = (at(p, 8.55, 47.4) - at(p, 9.2, 45.45)) / (100 if at(p, 9.2, 45.45) > 2e4 else 1)
            # the same rule of the old map (sector from WNW to NE, gusts, dryness, pressure push from the north), on every cell; north of the main ridge the air is moist and it stays off by itself
            f = dirin(dr, 290, 40) * (RH < 62) * (g > 25) * (.35 * cl((g - 20) / 45) + .35 * cl((55 - RH) / 35) + .3 * cl((dP - 2) / 6)); f = ndimage.gaussian_filter(np.nan_to_num(f), .8)
            save(k, i, 'a', g, U * 3 + 128, V * 3 + 128); save(k, i, 'b', *[mean(n, i) * (2.5 if np.nanmax(D[n][3]) > 1.5 else 250) for n in 'LMH']); save(k, i, 'c', (T + 60) * 2, T * 0, enc(np.clip(D['P'][3 * i + 3] - (D['P'][3 * i] if i else 0), 0, None))); save(k, i, 'd', f * 250, RH)
            if i % 6 == 0: log(k, i, 'raffica', round(float(np.nanmax(g))), 'dP', round(float(dP), 1), 'föhn su', round(float((f > .35).mean()), 3), 'umidità minima', round(float(np.nanmin(RH))))
        done(k, run, 'ICON-2I · ItaliaMeteo-ARPAE (CC BY 4.0)'); return
os.makedirs(OUT, exist_ok=True)
for a in WANT:
    try: foehn() if a == 'foehn' else dwd(a, 'icon-eu' if a == 'egeo' else 'icon')
    except (Exception, SystemExit) as e: log(a, 'NON FATTA', repr(e)[:300])

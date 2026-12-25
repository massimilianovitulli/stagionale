"""High-resolution fields for the Premium maps of wind and snow, one picture every 3 hours for the next 72 hours (branch 'premhd', no history):
  ovest  (mistral, cierzo, levante)   ICON-EU;  ita (maestrale, scirocco, snow of the North-West and of Emilia)   ICON-2I;  laghi (Great Lakes snow)   ICON global
  egeo   (Meltemi)              ICON-EU, about 6.5 km (Deutscher Wetterdienst, CC BY 4.0): gusts and wind over the Aegean, with room around it
  foehn  (north-westerly föhn)  ICON-2I, 2.2 km (ItaliaMeteo-ARPAE, CC BY 4.0): wind, temperature, dryness and the three cloud layers over the whole Alps,
                                so that the clouds banked against the northern side and the clear dry air of the southern one are both seen
  jp     (sea-effect snow)      ICON global, 13 km (Deutscher Wetterdienst, CC BY 4.0): snow and rain of every 3 hours, clouds, wind
Each area: OUT/<area>_a_<k>.png  R = strongest gust of the 3 hours (km/h, 0-250), G, B = 10 m wind towards east / north (m/s x 3 + 128)
           OUT/<area>_b_<k>.png  R, G, B = low, middle, high clouds (0-250 = 0-100 %, mean of the 3 hours)
           OUT/<area>_c_<k>.png  R = temperature ((°C + 60) x 2), G = snow of the 3 hours, B = rain of the 3 hours (mm of water, log scale of tools/rain_grid.py)
           foehn only: _d_<k>.png R = föhn intensity 0-250, G = relative humidity %
k = 0 first 3 hours; the steps start at 0, 3, 6 ... of the LOCAL time of the area, like those of the old maps. OUT/<area>.json = {run, box [west, north, east, south], w, h, times [UTC start of each step], credit}. Nothing is computed for Japan: only the
fields of the model as they are, summed over 3 hours. Usage: python tools/prem_hd.py OUT [area ...]"""
import os, sys, re, json, datetime as dt
import numpy as np
from PIL import Image
OUT = sys.argv[1]; WANT = sys.argv[2:] or ['egeo', 'ovest', 'foehn', 'ita', 'jp', 'laghi']; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
def log(*a): print('[prem_hd]', *a, flush=True)
AREA = {'egeo': (20.6, 41.6, 29.6, 33.8, .0625), 'foehn': (5.0, 48.4, 14.0, 43.2, .02), 'jp': (122.0, 47.5, 149.0, 31.0, .125), 'ovest': (-10.5, 46.6, 9.6, 34.8, .0625), 'ita': (6.0, 47.4, 19.6, 35.6, .025), 'laghi': (-94.0, 50.0, -73.0, 40.0, .125)}
TZ = {'egeo': 'Europe/Athens', 'jp': 'Asia/Tokyo', 'laghi': 'America/New_York'}
def off(k, run): 
    from zoneinfo import ZoneInfo
    h = run.replace(tzinfo=dt.timezone.utc).astimezone(ZoneInfo(TZ.get(k, 'Europe/Rome'))).hour; return -h % 3
def enc(v): v = np.nan_to_num(v); return np.where(v < .05, 0, np.clip(np.round(1 + 253 * np.log1p(np.clip(v, 0, 150)) / np.log1p(150)), 1, 254))
u8 = lambda a, hi=255: np.clip(np.round(np.nan_to_num(a)), 0, hi).astype(np.uint8)
def grid(k): w, n, e, s, st = AREA[k]; return np.arange(n - st / 2, s, -st), np.arange(w + st / 2, e, st)
def save(k, i, let, *ch):
    a = [u8(c) for c in ch]; a += [np.zeros_like(a[0])] * (3 - len(a)); Image.fromarray(np.stack(a, -1)).save(f'{OUT}/{k}_{let}_{i}.png', compress_level=9)
def done(k, run, credit, o, steps): la, lo = grid(k); w, n, e, s, st = AREA[k]; json.dump({'v': 1, 'run': f'{run:%Y-%m-%dT%H}:00Z', 'box': [w, round(n, 4), round(float(lo[-1] + st / 2), 4), round(float(la[-1] - st / 2), 4)], 'w': len(lo), 'h': len(la), 'times': [int((run + dt.timedelta(hours=o + 3 * i)).replace(tzinfo=dt.timezone.utc).timestamp() * 1000) for i in range(steps)], 'credit': credit}, open(f'{OUT}/{k}.json', 'w')); log(k, 'pronta, corsa', run)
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
def dwd(keys, path):
    from concurrent.futures import ThreadPoolExecutor
    if not _M:
        os.environ['MODEL'] = 'eu'; av = sys.argv; sys.argv = [av[0], '/tmp/ph_unused']
        try: import icon_d2 as D2
        finally: sys.argv = av
        _M.append((D2, D2.B, D2.regrid_index))
    D2, B0, RI = _M[0]; D2.B = B0.replace('icon-eu', path); glob_ = path == 'icon'
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None, minute=0, second=0, microsecond=0); run = None
    for h in range(2, 30):
        r = now - dt.timedelta(hours=h)
        if r.hour % (12 if glob_ else 6) == 0 and D2.get(D2.url(r, 'v_10m', 72), 60) is not None: run = r; break
    if not run: log(keys, 'nessuna corsa completa'); return
    keys = [k for k in keys if not fresh(k, run)]
    if not keys: log(path, 'già alla corsa', run); return
    D2.RUN = run; D2.regrid_index = lambda n: slice(None); n = D2.field(run, 'u_10m', 3)[2].size; IX = {}
    for k in keys: D2.LAT, D2.LON = grid(k); D2._IDX = None; IX[k] = RI(n)
    def F(v, s):
        try: q = D2.field(run, v, s); return None if q is None else {k: q[2][IX[k]] for k in keys}
        except Exception as e: log(path, v, s, repr(e)[:80]); return None
    O = {k: off(k, run) for k in keys}; ex = ThreadPoolExecutor(4); C = {}
    def need(v, S): S = [q for q in sorted(set(S)) if (v, q) not in C and 0 <= q <= 72]; C.update(zip([(v, q) for q in S], ex.map(lambda q: F(v, q), S)))
    ends = sorted({O[k] + 3 * i for k in keys for i in range(1, 25) if O[k] + 3 * i <= 72})
    for v in ('u_10m', 'v_10m', 't_2m', 'clcl', 'clcm', 'clch'): need(v, ends)
    need('vmax_10m', ends if glob_ else range(1, 73)); A = ('snow_gsp', 'snow_con', 'rain_gsp', 'rain_con') if glob_ else ('tot_prec',)
    for v in A: need(v, ends + [min(ends) - 3, 0])
    for k in keys:
        E = [q for q in ends if (q - O[k]) % 3 == 0]; g1 = lambda v, q: C[(v, q)][k] if C.get((v, q)) else None; z = np.zeros_like(IX[k], np.float32); sm = 0
        def acc(v, a, b): x, y = g1(v, a), g1(v, b); return np.clip((y if y is not None else z) - (x if x is not None else z), 0, None)
        ok = 0
        for i, q in enumerate(E):
            u, v = g1('u_10m', q), g1('v_10m', q); g = [w for w in (g1('vmax_10m', h) for h in ((q,) if glob_ else (q - 2, q - 1, q))) if w is not None]
            if u is None or v is None or not g: log(k, 'passo', q, 'incompleto: restano i dati di prima'); break
            save(k, i, 'a', np.max(g, 0) * 3.6, u * 3 + 128, v * 3 + 128); save(k, i, 'b', *[(g1(c, q) if g1(c, q) is not None else z) * 2.5 for c in ('clcl', 'clcm', 'clch')])
            t = g1('t_2m', q); t = z + 213.15 if t is None else t; sn = acc('snow_gsp', q - 3, q) + acc('snow_con', q - 3, q) if glob_ else z; ra = acc('rain_gsp', q - 3, q) + acc('rain_con', q - 3, q) if glob_ else acc('tot_prec', q - 3, q)
            save(k, i, 'c', (t - 273.15 + 60) * 2, enc(sn), enc(ra)); sm = max(sm, float(sn.max())); ok += 1
        if ok == len(E): done(k, run, ('ICON' if glob_ else 'ICON-EU') + ' · Deutscher Wetterdienst (CC BY 4.0)', O[k], ok); log(k, ok, 'passi, neve massima in 3 ore', round(sm, 1))

# ---------------- ICON-2I over the Alps
def alps(keys):
    from scipy import ndimage
    import mvdeep as MVD
    I2, DS = MVD.I2, 'ICON-2I_SURFACE_PRESSURE_LEVELS'
    def one(r, var, acc=False):
        fl = re.findall(r'href="([^"]+\.grib2?)"', I2.get(f'{MVD.NWP}{DS}/{r}/{var}/').decode('utf8', 'replace')); p = f'/tmp/ph_{var}.grib'; open(p, 'wb').write(I2.get(f'{MVD.NWP}{DS}/{r}/{var}/{fl[0]}'))
        try: lat, lon, F = MVD.read_acc(p) if acc else MVD.read_inst(p, set(range(0, 73)))
        finally: os.remove(p)
        if lat.ndim != 1: raise SystemExit('griglia ICON-2I non regolare')
        o = {}
        for k in keys: la, lo = grid(k); GO, GA = np.meshgrid(lo, la); ij = [(GA - lat[0]) / (lat[1] - lat[0]), (GO - lon[0]) / (lon[1] - lon[0])]; o[k] = {h: ndimage.map_coordinates(np.where(A > 1e6, np.nan, A).astype(np.float32), ij, order=1, mode='constant', cval=np.nan) for h, A in F.items()}
        return o
    for r in reversed(MVD.runs_of(DS)[-3:]):
        run = dt.datetime.strptime(r, '%Y%m%d%H')
        if all(fresh(k, run) for k in keys): log('ICON-2I già alla corsa', run); return
        try:
            DD = {'P': one(r, 'TOT_PREC', True)}
            if max(DD['P'][keys[0]]) < 72: log('corsa', r, 'incompleta'); continue
            for n, v in (('U', 'U_10M'), ('V', 'V_10M'), ('T', 'T_2M'), ('L', 'CLCL'), ('M', 'CLCM'), ('H', 'CLCH')): DD[n] = one(r, v)
            for n, v in (('G', 'VMAX_10M'), ('TD', 'TD_2M'), ('S', 'PMSL'), ('S1', 'SNOW_GSP'), ('S2', 'SNOW_CON')):
                try: DD[n] = one(r, v, v[:4] == 'SNOW')
                except Exception as e: log(v, 'non c’è:', repr(e)[:80])
        except Exception as e: log('corsa', r, 'non leggibile', repr(e)[:160]); continue
        for k in keys:
            D = {n: DD[n][k] for n in DD}; la, lo = grid(k); o = off(k, run); n = (72 - o) // 3; H = lambda i: [h for h in (o + 3 * i + 1, o + 3 * i + 2, o + 3 * i + 3)]
            mean = lambda v, i: np.nanmean([D[v][h] for h in H(i) if h in D[v]], 0); at = lambda A, x, y: float(A[np.abs(la - y).argmin(), np.abs(lo - x).argmin()]); acc = lambda v, i: np.clip(D[v][o + 3 * i + 3] - (D[v][o + 3 * i] if o + 3 * i in D[v] else 0), 0, None) if v in D else 0
            for i in range(n):
                U, V, T = mean('U', i), mean('V', i), mean('T', i) - 273.15; sp, dr = wind(U, V); g = np.nanmax([D['G'][h] for h in H(i) if h in D['G']], 0) * 3.6 if 'G' in D else sp * 1.6
                sn = acc('S1', i) + acc('S2', i) + T * 0; save(k, i, 'a', g, U * 3 + 128, V * 3 + 128); save(k, i, 'b', *[mean(v, i) * (2.5 if max(np.nanmax(D[v][h]) for h in H(0) if h in D[v]) > 1.5 else 250) for v in 'LMH']); save(k, i, 'c', (T + 60) * 2, enc(sn), enc(np.clip(acc('P', i) - sn, 0, None)))
                if k != 'foehn': continue
                es = lambda t: np.exp(17.62 * t / (243.12 + t)); RH = 100 * es(mean('TD', i) - 273.15) / es(T); p = mean('S', i); dP = (at(p, 8.55, 47.4) - at(p, 9.2, 45.45)) / (100 if at(p, 9.2, 45.45) > 2e4 else 1)
                # the same rule of the old map (sector from WNW to NE, gusts, dryness, pressure push from the north), on every cell; north of the main ridge the air is moist and it stays off by itself
                f = dirin(dr, 290, 40) * (RH < 62) * (g > 25) * (.35 * cl((g - 20) / 45) + .35 * cl((55 - RH) / 35) + .3 * cl((dP - 2) / 6)); f = ndimage.gaussian_filter(np.nan_to_num(f), .8); save(k, i, 'd', f * 250, RH)
                if i % 6 == 0: log(k, i, 'raffica', round(float(np.nanmax(g))), 'dP', round(float(dP), 1), 'föhn su', round(float((f > .35).mean()), 3), 'umidità minima', round(float(np.nanmin(RH))))
            done(k, run, 'ICON-2I · ItaliaMeteo-ARPAE (CC BY 4.0)', o, n)
        return
os.makedirs(OUT, exist_ok=True)
for ks, fn in ((('foehn', 'ita'), alps), (('egeo', 'ovest'), lambda k: dwd(k, 'icon-eu')), (('jp', 'laghi'), lambda k: dwd(k, 'icon'))):
    ks = [k for k in ks if k in WANT]
    try: ks and fn(ks)
    except (Exception, SystemExit) as e: log(ks, 'NON FATTE', repr(e)[:300])

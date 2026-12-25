"""The next 3 days as numbers, for the one full-screen forecast map of the app (branch 'fc3', no history): every 3 hours, two grids laid one over the other by the app.
  e  Europe, 0.0625 degrees (7 km), ICON-EU (Deutscher Wetterdienst, CC BY 4.0): rain, fresh snow, snow on the ground, temperature at 2 m and its anomaly, wind, gusts; waves of EWAM (DWD)
  w  the whole world, 0.25 degrees, GFS and GFS-Wave (NOAA, public domain): the same, plus temperature at 850 and 500 hPa, and the lines of the 500 hPa height and of the pressure
Files  <grid><layer><time>.webp, lossless grey (wind: red = eastward, green = northward), the first row is the north; <time> = yyyymmddHH UTC, the end of the 3 hours
  r precipitation of the 3 hours, mm: 0 dry, else 1 + 253 log(1+v)/log(151)      n fresh snow of the 3 hours, cm, same scale      d snow on the ground, cm: 1 + 253 log(1+v)/log(601)
  t 2 m temperature (°C + 60) x 2      a anomaly of the mean of the 24 hours around, against ERA5 1991-2020: °C x 4 + 128      v 10 m wind, m/s x 2 + 128      g gust, km/h      8, 5 temperature at 850 hPa
  (°C + 60) x 2 and 500 hPa (°C + 80) x 3      o significant wave height, m x 20 (0 = land or no data)      c<time>.json lines: z = 500 hPa height every 4 dam, p = pressure every 4 hPa, x = highs and lows
python tools/fc3.py OUT      python tools/fc3.py test"""
import os, sys, io, re, json, bz2, time, datetime as dt, concurrent.futures as cf
import numpy as np
from PIL import Image
from scipy import ndimage
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import adx
from adx import get, UTC
NH = 24; OUT = '/tmp/fc3'
def log(*a): print('[3 giorni]', *a, flush=True)
lg = lambda v, top: np.where(np.nan_to_num(v) < .05, 0, np.clip(np.round(1 + 253 * np.log1p(np.clip(np.nan_to_num(v), 0, top)) / np.log1p(top)), 1, 254))
ENC = {'r': lambda v: lg(v, 150), 'n': lambda v: lg(v, 150), 'd': lambda v: lg(np.where(v < .5, 0, v), 600), 't': lambda v: (v + 60) * 2, 'a': lambda v: v * 4 + 128, 'g': lambda v: v, '8': lambda v: (v + 60) * 2, '5': lambda v: (v + 80) * 3, 'o': lambda v: np.where(np.isfinite(v), np.clip(v * 20, 1, 254), 0)}
def save(name, v, w=None):
    """south-first field(s) -> picture with the north in the first row"""
    q = lambda a: np.clip(np.round(np.nan_to_num(a)), 0, 254).astype(np.uint8)[::-1]; A = Image.fromarray(q(v)) if w is None else Image.fromarray(np.stack([q(v), q(w), 0 * q(v)], -1)); A.save(f'{OUT}/{name}.webp', lossless=True, quality=60, method=4)
def fresh(mm, t2):
    """centimetres of fresh snow from the millimetres of water: wet snow about 0.6 cm per mm, 1 at -1 °C, up to 1.8 in the cold"""
    return mm * np.clip(1 - .07 * (t2 + 1), .6, 1.8) * np.clip((3 - t2) / 1.5, 0, 1)
class Clim:
    def __init__(s, lat, lon, z):
        C = np.load(os.path.join(HERE, '..', 'pipeline', 'static', 't2m_clim05.npz')); la, lo = C['lat'].astype(float), C['lon'].astype(float); s.T = C['t']; i = np.interp(lat, la[::-1], np.arange(la.size)[::-1]); j = (np.asarray(lon) % 360) / (lo[1] - lo[0]); G = np.meshgrid(i, j, indexing='ij')
        s.f = lambda F: ndimage.map_coordinates(np.asarray(F, np.float32), G, order=1, mode='grid-wrap'); s.dz = .0065 * (z - s.f(C['z'])) if z is not None else 0
    def at(s, t):
        m = t.month - 1; x = (t.day - 15) / 30.4; m2 = (m + (1 if x > 0 else -1)) % 12; w = min(abs(x), .5); return s.f((1 - w) * s.T[m] + w * s.T[m2]) - s.dz
def mean24(T, h, hmax):
    """mean of the 24 hours around h (moved inside the run where it would go out of it): the night and the day weigh the same"""
    a = min(max(0, h - 12), hmax - 24); S = [(k, .5 if k in (a, a + 24) else 1) for k in range(a, a + 25, 3) if k in T]; return sum(w * T[k] for k, w in S) / sum(w for _, w in S) if len(S) >= 7 else None
# ------------------------------------------------------------------ GFS
FIELDS = {('2t', 'heightAboveGround', 2): 't', ('10u', 'heightAboveGround', 10): 'u', ('10v', 'heightAboveGround', 10): 'v', ('gust', 'surface', 0): 'g', ('t', 'isobaricInhPa', 850): 't8', ('t', 'isobaricInhPa', 500): 't5', ('gh', 'isobaricInhPa', 500): 'z5', ('prmsl', 'meanSea', 0): 'p',
          ('sde', 'surface', 0): 'd', ('csnow', 'surface', 0): 'cs', ('orog', 'surface', 0): 'z', ('tp', 'surface', 0): 'r', ('swh', 'surface', 1): 'o', ('swh', 'surface', 0): 'o'}
def grib(raw, tag):
    import eccodes
    p = f'/tmp/fc3_{tag}.grb'; open(p, 'wb').write(raw); o = {}
    with open(p, 'rb') as fh:
        while True:
            g = eccodes.codes_grib_new_from_file(fh)
            if g is None: break
            k = FIELDS.get((eccodes.codes_get(g, 'shortName'), eccodes.codes_get(g, 'typeOfLevel'), eccodes.codes_get(g, 'level')))
            if k == 'r' and int(eccodes.codes_get(g, 'startStep')) != 0: k = None                # the total since the start of the run
            if k == 'cs' and eccodes.codes_get(g, 'stepType') != 'instant': k = None
            if k and k not in o: eccodes.codes_set(g, 'missingValue', 1e20); v = eccodes.codes_get_values(g).reshape(eccodes.codes_get(g, 'Nj'), eccodes.codes_get(g, 'Ni')).astype(np.float32); v[v > 1e19] = np.nan; o[k] = np.roll(v[::-1], 720, 1)      # south first, from -180
            eccodes.codes_release(g)
    os.remove(p); return o
def gfs_url(run, h): return f'https://nomads.ncep.noaa.gov/cgi-bin/filter_gfs_0p25.pl?dir=%2Fgfs.{run:%Y%m%d}%2F{run:%H}%2Fatmos&file=gfs.t{run:%H}z.pgrb2.0p25.f{h:03d}&var_TMP=on&var_HGT=on&var_PRMSL=on&var_UGRD=on&var_VGRD=on&var_GUST=on&var_APCP=on&var_SNOD=on&var_CSNOW=on&lev_2_m_above_ground=on&lev_10_m_above_ground=on&lev_850_mb=on&lev_500_mb=on&lev_surface=on&lev_mean_sea_level=on'
def wave_url(run, h): return f'https://nomads.ncep.noaa.gov/cgi-bin/filter_gfswave.pl?dir=%2Fgfs.{run:%Y%m%d}%2F{run:%H}%2Fwave%2Fgridded&file=gfswave.t{run:%H}z.global.0p25.f{h:03d}.grib2&var_HTSGW=on'
def lines(F, step, lat, lon, s=2.0):
    """isolines of a field on a coarser grid (0.5 degrees), smoothed: [[level, [lon, lat, lon, lat ...]] ...]"""
    import contourpy
    A = ndimage.gaussian_filter(F, s, mode=('nearest', 'wrap'))[::2, ::2]; A = np.concatenate([A, A[:, :1]], 1); x = np.append(lon[::2], 180.); C = contourpy.contour_generator(x, lat[::2], A, line_type='Separate'); o = []
    for lv in np.arange(np.ceil(A.min() / step) * step, A.max(), step):
        for L in C.lines(float(lv)):
            if len(L) < 6 or np.abs(L[:, 1]).max() < 15 and step == 4 and len(L) < 30: continue
            K = [0]; 
            for i in range(1, len(L) - 1):                       # a point is kept when the line has moved away from the straight one
                a, b = L[K[-1]], L[i + 1]; d = np.hypot(*(b - a)); m = L[(K[-1] + i + 1) // 2]; u, w = b - a, m - a; h = abs(u[0] * w[1] - u[1] * w[0]) / d if d else 0
                if h > .06 or d > 6: K.append(i)
            K.append(len(L) - 1); o.append([int(lv), np.round(L[K], 2).ravel().tolist()])
    return o
def centres(p, lat, lon):
    q = ndimage.gaussian_filter(p, 4, mode=('nearest', 'wrap')); o = []
    for sg, f in ((-1, ndimage.minimum_filter), (1, ndimage.maximum_filter)):
        e = f(q, (41, 61), mode=('nearest', 'wrap')); amb = ndimage.uniform_filter(q, (81, 121), mode=('nearest', 'wrap')); I, J = np.where((q == e) & (np.abs(lat[:, None]) < 80) & (np.abs(lat[:, None]) > 12) & (sg * (q - amb) > 3)); o += [[round(float(lon[j]), 1), round(float(lat[i]), 1), int(round(float(q[i, j]))), sg] for i, j in zip(I, J)]
    return o
def world(now, T):
    lat, lon = -90 + .25 * np.arange(721), -180 + .25 * np.arange(1440); run = None
    for bk in range(3, 16):
        r = (now - dt.timedelta(hours=bk)); r = r.replace(minute=0, second=0, microsecond=0)
        if r.hour % 6: continue
        h = int((T[-1] - r).total_seconds() // 3600); raw = get(gfs_url(r, h), 120, 1)
        if raw and raw[:4] == b'GRIB': run = r; break
    if not run: log('GFS non disponibile'); return None
    H = sorted({int((t - run).total_seconds() // 3600) for t in T} | {0} | set(range(0, 25, 3))); H = [h for h in H if h >= 0]; hm = max(H); H = list(range(0, hm + 1, 3)); log('GFS', run, 'passi', len(H)); F = {}
    def one(h):
        for k in range(3):
            raw = get(gfs_url(run, h), 150)
            if raw and raw[:4] == b'GRIB': return h, grib(raw, f'g{h}')
            time.sleep(6)
        return h, {}
    def wav(h): raw = get(wave_url(run, h), 100); return h, (grib(raw, f'o{h}').get('o') if raw and raw[:4] == b'GRIB' else None)
    with cf.ThreadPoolExecutor(3) as ex: F = dict(ex.map(one, H)); O = dict(ex.map(wav, [h for h in H if run + dt.timedelta(hours=h) in set(T)]))
    z = F[0].get('z'); C = Clim(lat, lon, z); TT = {h: F[h]['t'] - 273.15 for h in H if 't' in F[h]}; has = {}
    for t in T:
        h = int((t - run).total_seconds() // 3600); f, p = F.get(h, {}), F.get(h - 3, {}); n = f'{t:%Y%m%d%H}'
        if not all(k in f for k in ('t', 'u', 'v', 't8', 't5', 'z5', 'p')): log('GFS incompleto a', h, sorted(f)); continue
        t2 = f['t'] - 273.15; r = np.clip(f['r'] - (p['r'] if 'r' in p else 0), 0, None) if 'r' in f else None; L = {'t': t2, '8': f['t8'] - 273.15, '5': f['t5'] - 273.15, 'g': f.get('g', 0 * t2) * 3.6}
        if r is not None: cs = np.maximum(f.get('cs', 0 * t2), p.get('cs', 0 * t2)); L['r'] = r; L['n'] = fresh(r, t2) * cs
        if 'd' in f: L['d'] = np.nan_to_num(f['d']) * 100
        m = mean24(TT, h, hm)
        if m is not None: L['a'] = m - C.at(t)
        if O.get(h) is not None: L['o'] = O[h]
        for k, v in L.items(): save('w' + k + n, ENC[k](v))
        save('wv' + n, f['u'] * 2 + 128, f['v'] * 2 + 128); P = f['p'] / 100; json.dump({'z': lines(f['z5'] / 10, 4, lat, lon), 'p': lines(P, 4, lat, lon, 2.5), 'x': centres(P, lat, lon)}, open(f'{OUT}/c{n}.json', 'w'), separators=(',', ':')); has[n] = sorted(L) + ['v', 'c']
    return {'run': f'{run:%Y%m%d%H}', 'src': 'NOAA GFS', 'g': [-180.125, 360, 90.125, 180.25], 'w': 1440, 'h': 721, 'has': has}
# ------------------------------------------------------------------ ICON-EU
def ewam(T):
    """waves of the European seas (0.05 x 0.1 degrees) {time: (field south first, first lat, first lon, dlat, dlon)}"""
    B = 'https://opendata.dwd.de/weather/maritime/wave_models/ewam/grib/'; K = {}
    for hh in ('00', '12'):
        L = re.findall(r'href="([^"]*)"', (get(B + hh + '/', 40) or b'').decode('utf8', 'replace')); d = next((x for x in L if x.lower().strip('/') == 'swh'), None)
        if not d: log('EWAM', hh, L[:20]); continue
        for f in re.findall(r'href="([^"]*bz2)"', (get(f'{B}{hh}/{d}', 40) or b'').decode('utf8', 'replace')):
            m = re.search(r'(\d{10})_(\d{3})', f)
            if m: r = dt.datetime.strptime(m.group(1), '%Y%m%d%H').replace(tzinfo=UTC); t = r + dt.timedelta(hours=int(m.group(2))); (t in T) and (t not in K or K[t][0] < r) and K.__setitem__(t, (r, f'{B}{hh}/{d}{f}'))
    log('EWAM', len(K), 'passi', sorted(K)[:1]); import eccodes
    def one(t):
        raw = get(K[t][1], 60)
        if not raw: return t, None
        p = f'/tmp/ew_{t:%d%H}.grb'; open(p, 'wb').write(bz2.decompress(raw))
        with open(p, 'rb') as fh: g = eccodes.codes_grib_new_from_file(fh); eccodes.codes_set(g, 'missingValue', 1e20); q = lambda k: eccodes.codes_get(g, k); v = eccodes.codes_get_values(g).reshape(q('Nj'), q('Ni')).astype(np.float32); v[v > 1e19] = np.nan; a, b, o0 = q('latitudeOfFirstGridPointInDegrees'), q('latitudeOfLastGridPointInDegrees'), q('longitudeOfFirstGridPointInDegrees'); o1 = q('longitudeOfLastGridPointInDegrees')
        v = v if a < b else v[::-1]; o0 = o0 - 360 if o0 > 180 else o0; o1 = o1 - 360 if o1 > 180 else o1; return t, (v, min(a, b), o0, abs(b - a) / (v.shape[0] - 1), (o1 - o0) / (v.shape[1] - 1))
    with cf.ThreadPoolExecutor(4) as ex: return {t: x for t, x in ex.map(one, sorted(K)) if x is not None}
def europe(now, T):
    run = None
    for bk in range(3, 16):
        r = (now - dt.timedelta(hours=bk)).replace(minute=0, second=0, microsecond=0)
        if r.hour % 6: continue
        h = int((T[-1] - r).total_seconds() // 3600)
        if 'v_10m' in adx.icon(r, h, ['v_10m']) and 'h_snow' in adx.icon(r, h, ['h_snow']): run = r; break
    if not run: log('ICON-EU non disponibile'); return None
    D2 = adx._D2[0]; lat, lon = D2.LAT.astype(float), D2.LON.astype(float); hs = {t: int((t - run).total_seconds() // 3600) for t in T}; hm = max(hs.values()); g = lambda n, h: (adx.icon(run, h, [n]).get(n) or [None])[0]
    V = {}; S = sorted(h for h in set(hs.values()) if h >= 0); jobs = [(n, h) for h in S for n in ('u_10m', 'v_10m', 'h_snow')] + [('vmax_10m', k) for h in S for k in (h - 2, h - 1, h) if k > 0] + [(n, k) for h in sorted(set(S) | {h - 3 for h in S}) if h > 0 for n in ('tot_prec', 'snow_gsp', 'snow_con') for k in (h,)] + [('t_2m', h) for h in range(0, hm + 1, 3)] + [('hsurf', 0)]; jobs = sorted(set(jobs)); log('ICON-EU', run, len(jobs), 'campi'); t0 = time.time()
    with cf.ThreadPoolExecutor(6) as ex: V = dict(zip(jobs, ex.map(lambda q: g(*q), jobs)))
    log('scaricati in', round(time.time() - t0), 's; mancanti', [q for q in jobs if V[q] is None][:8]); W = ewam(set(T)); C = Clim(lat, lon, V[('hsurf', 0)]); TT = {h: V[('t_2m', h)] - 273.15 for h in range(0, hm + 1, 3) if V[('t_2m', h)] is not None}; has = {}
    for t in T:
        h = hs[t]; n = f'{t:%Y%m%d%H}'; x = lambda k, q=None: V.get((k, h if q is None else q))
        if h not in TT or x('u_10m') is None or x('v_10m') is None: log('ICON-EU incompleto a', h); continue
        t2 = TT[h]; acc = lambda k: None if x(k) is None or (h > 3 and x(k, h - 3) is None) else np.clip(x(k) - (x(k, h - 3) if h > 3 else 0), 0, None); L = {'t': t2}; r, s1, s2 = acc('tot_prec'), acc('snow_gsp'), acc('snow_con'); gu = [x('vmax_10m', k) for k in (h - 2, h - 1, h) if x('vmax_10m', k) is not None]
        if r is not None: L['r'] = r
        if s1 is not None: L['n'] = fresh(s1 + (s2 if s2 is not None else 0), t2)
        if x('h_snow') is not None: L['d'] = x('h_snow') * 100
        if gu: L['g'] = np.max(gu, 0) * 3.6
        m = mean24(TT, h, hm)
        if m is not None: L['a'] = m - C.at(t)
        if t in W: v, a0, o0, da, do = W[t]; I = np.meshgrid((lat - a0) / da, (lon - o0) / do, indexing='ij'); k = np.isfinite(v).astype(np.float32); d = ndimage.map_coordinates(k, I, order=1, cval=0); L['o'] = np.where(d > .35, ndimage.map_coordinates(np.nan_to_num(v), I, order=1, cval=0) / np.maximum(d, .01), np.nan)
        for k, v in L.items(): save('e' + k + n, ENC[k](v))
        save('ev' + n, x('u_10m') * 2 + 128, x('v_10m') * 2 + 128); has[n] = sorted(L) + ['v']
    st = .0625; return {'run': f'{run:%Y%m%d%H}', 'src': 'DWD ICON-EU', 'g': [float(lon[0]) - st / 2, lon.size * st, float(lat[-1]) + st / 2, lat.size * st], 'w': lon.size, 'h': lat.size, 'has': has}
def main():
    os.makedirs(OUT, exist_ok=True); now = dt.datetime.now(UTC); T0 = time.time(); a = now.replace(minute=0, second=0, microsecond=0); a = a.replace(hour=a.hour // 3 * 3) + dt.timedelta(hours=3); T = [a + dt.timedelta(hours=3 * k) for k in range(NH + 1)]; J = {}
    old = {}
    try: old = json.load(open(f'{OUT}/index.json'))
    except Exception: pass
    for k, f in (('w', world), ('e', europe)):
        try: J[k] = f(now, T)
        except Exception as e: import traceback; traceback.print_exc(); J[k] = None
        if not J[k] and old.get(k): J[k] = old[k]; log(k, 'resta la corsa di prima')
    J = {k: v for k, v in J.items() if v}; use = {(k, l, n) for k, v in J.items() for n, L in v['has'].items() for l in L}; keep = {f'c{n}.json' if l == 'c' else f'{k}{l}{n}.webp' for k, l, n in use}
    for f in os.listdir(OUT):
        if re.match(r'[ewc]', f) and f not in keep: os.remove(f'{OUT}/{f}')
    N = sorted({n for v in J.values() for n in v['has']}); json.dump({'v': 1, 'made': int(time.time() * 1000), 't': N, **J}, open(f'{OUT}/index.json', 'w'), separators=(',', ':')); log('fatto', len(N), 'momenti,', len(keep), 'file,', round(sum(os.path.getsize(f'{OUT}/{f}') for f in keep if os.path.exists(f'{OUT}/{f}')) / 1e6, 1), 'MB,', round(time.time() - T0), 's'); return bool(J)
def test():
    ok = []; c = lambda t, x: (ok.append(bool(x)), print('ok ' if x else 'NO ', t)); lat, lon = -90 + .25 * np.arange(721), -180 + .25 * np.arange(1440); X, Y = np.meshgrid(lon, lat); p = 1013 - 40 * np.exp(-((X - 10) ** 2 + (Y - 45) ** 2) / 60) + 25 * np.exp(-((X + 60) ** 2 + (Y - 30) ** 2) / 200)
    L = lines(p, 4, lat, lon); q = [np.array(l[1]).reshape(-1, 2) for l in L if l[0] == 996]; c(f'isobars, {sum(len(l[1]) // 2 for l in L)} points', len(q) == 1 and abs(q[0][:, 0].mean() - 10) < .6 and abs(q[0][:, 1].mean() - 45) < .6); x = centres(p, lat, lon); c(f'one low, one high {x}', sorted(k[3] for k in x) == [-1, 1])
    c('fresh snow', abs(fresh(np.float32(10), np.float32(-1)) - 10) < .1 and fresh(np.float32(10), np.float32(4)) == 0 and 15 < fresh(np.float32(10), np.float32(-10)) < 18.1); C = Clim(lat, lon, None); v = C.at(dt.datetime(2026, 7, 15)); c('normal temperature of July: Sahara hot, Antarctica cold', v[(25 + 90) * 4, 185 * 4] > 28 and v[40, 720] < -30); T = {h: np.array([10 + 5 * np.sin(h / 24 * 2 * np.pi)]) for h in range(0, 76, 3)}; c('mean of 24 hours without the day cycle', abs(mean24(T, 30, 75)[0] - 10) < .05 and abs(mean24(T, 3, 75)[0] - 10) < .05)
    e = ENC['r'](np.array([0, 1, 10, 150.])); c('rain scale', e[0] == 0 and e[3] == 254); print(sum(ok), 'su', len(ok)); return all(ok)
if __name__ == '__main__':
    if sys.argv[1] == 'test': sys.exit(0 if test() else 1)
    OUT = sys.argv[1]; sys.exit(0 if main() else 1)

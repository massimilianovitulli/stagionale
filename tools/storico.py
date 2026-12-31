"""Archive of what fell, for the map "Storico" of the app (branch 'storico'): precipitation and fresh snow of every month and year from 2015, and their mean of 1991-2020, on all lands at 0.1 degrees (9 km).
Source: ERA5-Land monthly means (Copernicus Climate Change Service, C3S; CC BY 4.0): total_precipitation and snowfall, metres a day. Snow: 1 mm of water = 1 cm of fresh snow. In Europe, October-May, the snow is that of CERRA (class Cerra, from 31 Dec 2026).
  python tools/storico.py months FILE.npz 2023          the 12 months of one year (or of more years: their sum and count)
  python tools/storico.py build DIR OUT                  joins them and draws
Files as in tools/fcw.py (w = 0.3 degrees, h = 10 pieces at 0.1): <grid><layer><year><period>.webp, grey, lossless; period 00 = the year, 01-12 the months; year 0000 = the mean, with period 13 = the mean of the months that the current year already has
  p precipitation in mm (code 1 + 253 log(1+v)/log(10001))      s fresh snow in cm (top 3000)      0 = sea or no data"""
import os, sys, json, time, calendar, datetime as dt
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import fcw
def log(*a): print('[storico]', *a, flush=True)
def fetch(y):
    """{(variable, month): mm in the month, north first, from 180 W}"""
    import cdsapi, eccodes
    now = dt.date.today(); last = 12 if y < now.year else now.month - 1; c = cdsapi.Client(url='https://cds.climate.copernicus.eu/api', key=os.environ['CDSAPI_KEY'], quiet=True); o = {}
    if last < 1: log(y, 'ancora nessun mese'); return o
    while last > 0:
        p = f'/tmp/st_{y}.grib'; req = {'product_type': ['monthly_averaged_reanalysis'], 'variable': ['total_precipitation', 'snowfall'], 'year': [str(y)], 'month': [f'{m:02d}' for m in range(1, last + 1)], 'time': ['00:00'], 'data_format': 'grib', 'download_format': 'unarchived'}; ok = False
        for k in range(8):
            try: c.retrieve('reanalysis-era5-land-monthly-means', req, p); ok = True; break
            except Exception as e:
                s = str(e); log(y, 'tentativo', k, s[:200])
                if y == now.year and any(w in s.lower() for w in ('no data', 'not available', 'none of the data', 'no matching')): break
                time.sleep(90)
        if ok: break
        if y < now.year: raise SystemExit(f'{y}: non scaricato')
        last -= 1
    with open(p, 'rb') as fh:
        while True:
            g = eccodes.codes_grib_new_from_file(fh)
            if g is None: break
            q = lambda k: eccodes.codes_get(g, k); eccodes.codes_set(g, 'missingValue', 1e20); v = eccodes.codes_get_values(g).reshape(q('Nj'), q('Ni')).astype(np.float32); v[v > 1e19] = np.nan; lo = q('longitudeOfFirstGridPointInDegrees'); s = q('latitudeOfFirstGridPointInDegrees') < 0; d = str(q('dataDate')); n = q('shortName'); eccodes.codes_release(g); m = int(d[4:6])
            v = np.roll(v[::-1] if s else v, int(round(((lo + 180) % 360) * 10)), 1); o[('p' if n == 'tp' else 's', m)] = np.clip(v, 0, None) * 1000 * calendar.monthrange(y, m)[1]
    os.remove(p); log(y, 'mesi', sorted({m for _, m in o}), 'griglia', v.shape, 'pioggia media', round(float(np.nanmean(o[('p', 1)])), 1)); return o
def months(out, years):
    S = {}; n = 0
    for y in years:
        for k, v in fetch(y).items(): S[k] = S.get(k, 0) + v.astype(np.float64)
        n += 1
    np.savez_compressed(out, n=n, **{f'{a}{m:02d}': np.where(np.isfinite(v), np.round(v / n, 2), np.nan).astype(np.float32) for (a, m), v in S.items()}); log(out, round(os.path.getsize(out) / 1e6), 'MB')
# ---- finer than the reanalysis: its rain comes from a model of about 31 km. The climate of CHELSA (1 km, 1981-2010, CC0) says how it is spread inside, and the share of snow follows the height.
# Checked in Dec 2026 on the stations of GHCN-Daily, 2020 and 2022: rain, error -2 to -17 %; snow in the western United States -29 and -20 %, in the Appalachians -7 % (tools/storico_hd.py)
FG = [((-180., -60., 180., 85.), .05), ((-12., 34., 45., 72.), .025)]
def window(D, b, st, H, W):
    """a box of a CHELSA file on H x W squares. The files end at 84 N: a window that goes past the edge would be cut and stretched over the whole picture, moving the mountains by tens of km (it happened until 28 Dec 2026), so the rows above stay empty"""
    import rasterio, rasterio.windows
    i = max(0, int(np.ceil((b[3] - D.bounds.top) / st - .01))); a = np.full((H, W), np.nan, np.float32); assert b[1] >= D.bounds.bottom - .01 and D.bounds.left < b[0] + .01 and D.bounds.right > b[2] - .01
    a[i:] = (D.read(1, window=rasterio.windows.from_bounds(b[0], b[1], b[2], b[3] - i * st, D.transform), boundless=False, out_shape=(H - i, W), resampling=rasterio.enums.Resampling.average, masked=True).astype(np.float32) * (D.scales[0] or 1) + (D.offsets[0] or 0)).filled(np.nan); return a
def chelsa(k):
    """(ratio of the rain, difference of temperature) of the 12 months on the fine grid k: value inside / value smoothed over 40 km"""
    import rasterio, rasterio.windows; from scipy.ndimage import gaussian_filter
    b, st = FG[k]; W, H = round((b[2] - b[0]) / st), round((b[3] - b[1]) / st); o = {}
    for v in ('pr', 'tas'):
        for m in range(1, 13):
            for q in range(5):
                try:
                    with rasterio.open(f'/vsicurl/https://os.zhdk.cloud.switch.ch/chelsav2/GLOBAL/climatologies/1981-2010/{v}/CHELSA_{v}_{m:02d}_1981-2010_V.2.1.tif') as D:
                        a = window(D, b, st, H, W); break
                except Exception as e: log('CHELSA', v, m, repr(e)[:120]); time.sleep(20 * (q + 1)); a = None
            assert a is not None; ok = np.isfinite(a); s = 40 / 111.2 / st / 2.355; lat = b[3] - (np.arange(H) + .5) * st; n, z = np.zeros((H, W), np.float32), np.zeros((H, W), np.float32)
            for i in range(0, H, 200):      # the kilometres of a degree of longitude change with the latitude: strips
                i0, i1 = max(0, i - 40), min(H, i + 240); sg = (s, s / max(.15, np.cos(np.radians(lat[min(H - 1, i + 100)])))); f = gaussian_filter(np.where(ok[i0:i1], a[i0:i1], 0), sg); w = gaussian_filter(ok[i0:i1].astype(np.float32), sg); e = min(H, i + 200); n[i:e] = f[i - i0:e - i0]; z[i:e] = w[i - i0:e - i0]
            c = n / np.maximum(z, 1e-3); o[v, m] = np.where(ok, np.clip(a / np.maximum(c, 1), .25, 4) if v == 'pr' else a - c, 1 if v == 'pr' else 0).astype(np.float16)
    log('CHELSA griglia', k, (H, W)); return o
class Cerra:
    """the snow of CERRA (5.5 km, Europe, October-May; tools/neve_cerra.py) on the fine grids: s(year or 'c' = mean 1991-2020, month, k) in mm, w[k] weight 0-1 (soft towards the edge of its area)"""
    M = (1, 2, 3, 4, 5, 10, 11, 12)
    def __init__(s, d):
        import pyproj
        s.d = d; s.Y = {int(f[6:10]): np.load(f'{d}/{f}') for f in sorted(os.listdir(d)) if f.startswith('cerra_')}; z = next(q for q in s.Y.values() if 'la' in q.files); la, lo = z['la'], z['lo']; p = pyproj.Proj('+proj=lcc +lat_1=50 +lat_2=50 +lat_0=50 +lon_0=8 +R=6371229'); x, y = p(lo, la)
        n = la.shape[0]; dx, dy = (x[0, -1] - x[0, 0]) / (n - 1), (y[-1, 0] - y[0, 0]) / (n - 1); i, j = np.mgrid[0:n:89, 0:n:89]; assert np.abs(x[0, 0] + j * dx - x[i, j]).max() < 400 and np.abs(y[0, 0] + i * dy - y[i, j]).max() < 400, 'proiezione CERRA'
        s.ix, s.w = [], []
        for b, st in FG:
            H, W = round((b[3] - b[1]) / st), round((b[2] - b[0]) / st); u, v = p(*np.meshgrid(b[0] + (np.arange(W) + .5) * st, b[3] - (np.arange(H) + .5) * st)); a, c = (v - y[0, 0]) / dy, (u - x[0, 0]) / dx; bad = ~(np.isfinite(a) & np.isfinite(c)); a[bad] = c[bad] = -999; e = np.minimum(np.minimum(a, n - 1 - a), np.minimum(c, n - 1 - c)); s.w.append(np.clip((e - 3) / 40, 0, 1).astype(np.float32)); s.ix.append((np.clip(a, -9, n + 9).astype(np.float32), np.clip(c, -9, n + 9).astype(np.float32)))
        N = [y for y in range(1991, 2021)]; miss = [y for y in N if y not in s.Y or not all(f'm{m:02d}' in s.Y[y].files for m in s.M)]; assert not miss, f'mancano anni CERRA: {miss}'; s.C = {m: sum(s.Y[y][f'm{m:02d}'].astype(np.float32) for y in N) / 30 for m in s.M}; log('CERRA', min(s.Y), max(s.Y), 'fino a', {y: [int(f[1:]) for f in s.Y[y].files if f[0] == 'm'][-1] for y in list(s.Y)[-2:]})
    def has(s, y, m): return m in s.M and (y == 'c' or (int(y) in s.Y and f'm{m:02d}' in s.Y[int(y)].files))
    def s_(s, y, m, k):
        from scipy.ndimage import map_coordinates
        return map_coordinates(s.C[m] if y == 'c' else s.Y[int(y)][f'm{m:02d}'].astype(np.float32), s.ix[k], order=1, mode='nearest')
def build(d, out, cd=None):
    from PIL import Image
    os.makedirs(out, exist_ok=True); fcw.OUT = out; F = sorted(os.listdir(d)); Y = {y: z for y, z in ((f[1:5], np.load(f'{d}/{f}')) for f in F if f.startswith('y')) if 'p01' in z.files}; C = [np.load(f'{d}/{f}') for f in F if f.startswith('c')]; N = sum(int(c['n']) for c in C); log('anni', sorted(Y), 'media su', N, 'anni'); assert N == 30
    clim = {f'{a}{m:02d}': sum(c[f'{a}{m:02d}'] * int(c['n']) for c in C) / N for a in 'ps' for m in range(1, 13)}; has = {}; mon = {y: [m for m in range(1, 13) if f'p{m:02d}' in Y[y]] for y in Y}; cur = max(Y); TOP = {'p': 10000, 's': 3000}
    # the reanalysis gives zeros or tiny values on a belt of sea around the coasts: only the squares whose middle is on the land (Natural Earth 1:50 million) are kept; then the values reach three squares
    # into the sea, and the map cuts them on the true coast
    from scipy import ndimage
    from PIL import ImageDraw
    P0 = sum(clim[f'p{m:02d}'] for m in range(1, 13)); im = Image.new('L', (3600, 1801)); dr = ImageDraw.Draw(im)
    for R in json.load(open(os.path.join(HERE, '..', 'data', 'geo', 'land50.json'))):
        if len(R) > 2: dr.polygon([((x + 180) * 10, (90 - y) * 10) for x, y in R], fill=1)
    land0 = np.isfinite(P0) & (np.array(im) > 0) & (np.nan_to_num(P0) > .3); D, IX = ndimage.distance_transform_edt(~land0, return_indices=True); land = D <= 3; log('terra', round(float(land0.mean()), 3), 'con dati', round(float(np.isfinite(P0).mean()), 3))
    tl = fcw.tiles(); H5 = [{'g': q['g'], 'w': 2 * q['w'], 'h': 2 * q['h']} for q in tl]; b, st = FG[1]; H5.append({'g': [b[0], b[2] - b[0], b[3], b[3] - b[1]], 'w': round((b[2] - b[0]) / st), 'h': round((b[3] - b[1]) / st), 'o': 2}); CH = [chelsa(0), chelsa(1)]; GR = []
    lgt = lambda p: np.log(np.clip(p, .004, .996) / (1 - np.clip(p, .004, .996)))
    for (b, st) in FG:      # where every fine row and column falls on the grid of 0.1 degrees
        r = (90 - (b[3] - (np.arange(round((b[3] - b[1]) / st)) + .5) * st)) * 10; c = ((b[0] + (np.arange(round((b[2] - b[0]) / st)) + .5) * st) + 180) * 10; GR.append((np.floor(r).astype(int), (r % 1).astype(np.float32)[:, None], np.floor(c).astype(int), (c % 1).astype(np.float32)[None]))
    def up(A, k): r, fr, c, fc = GR[k]; r1 = np.minimum(r + 1, 1800); c0, c1 = c % 3600, (c + 1) % 3600; t = A[r][:, c0] * (1 - fc) + A[r][:, c1] * fc; u = A[r1][:, c0] * (1 - fc) + A[r1][:, c1] * fc; return t * (1 - fr) + u * fr
    fill = lambda v: np.where(land, np.nan_to_num(v)[IX[0], IX[1]], 0).astype(np.float32); lw = land.astype(np.float32); LW = [up(lw, k) > .3 for k in (0, 1)]
    LU = [np.maximum(up(lw, k), .05) for k in (0, 1)]      # near the edge of the data the mean of the four squares counts only the full ones (it was mixed with zeros: a pale edge along the coasts)
    def fine(p, s, m, k): P, S = up(p, k) / LU[k], up(s, k) / LU[k]; q = P * CH[k]['pr', m]; return q, q / (1 + np.exp(-(lgt(S / np.maximum(P, .1)) - .5 * CH[k]['tas', m].astype(np.float32)))) * (S > .02)
    CE = Cerra(cd) if cd else None; CLF = {}
    def snow(y, m, k, F):
        """the snow of the month: CERRA where it is. A month that CERRA has not yet (it comes some months later) keeps ERA5-Land, brought to its level with the ratio of the two means"""
        if not CE or m not in CE.M: return F
        w = CE.w[k]
        if CE.has(y, m): G = CE.s_(y, m, k)
        else:
            if (m, k) not in CLF: E_ = fine(fill(clim[f'p{m:02d}']), np.minimum(fill(clim[f's{m:02d}']), fill(clim[f'p{m:02d}'])), m, k)[1]; CLF[m, k] = np.clip((CE.s_('c', m, k) + 2) / (E_ + 2), .4, 4).astype(np.float32)
            G = F * CLF[m, k]
        return (w * G + (1 - w) * F).astype(np.float32)
    even = lambda v, l: np.where(v > 0, np.maximum(1, np.round(fcw.lg(v, TOP[l]) / 2) * 2), 1)      # codes two by two: steps of 2-3 %, files a third smaller
    def out_(l, n, F):
        w5 = np.zeros((3602, 7200), np.float32); k5 = np.zeros((3602, 7200), np.float32); w5[100:3000] = np.where(LW[0], F[0], 0); k5[100:3000] = LW[0]      # rows from 90 N, 0.05 degrees
        a = w5.reshape(1801, 2, 3600, 2).mean((1, 3)); kk = k5.reshape(1801, 2, 3600, 2).mean((1, 3)); enc = lambda x, k: np.where(k > .3, even(x / np.maximum(k, .01), l), 0); fcw.pack('w' + l + n, enc(fcw.coarse(a), fcw.coarse(kk)))
        P = np.where(k5 > .3, even(w5, l), 0).astype(np.uint8)
        for i, q in enumerate(tl):
            r0, c0 = round((90 - q['g'][2]) * 20), round((q['g'][0] + 180) * 20); R = np.clip(np.arange(r0, r0 + 2 * q['h']), 0, 3601); Cc = np.arange(c0, c0 + 2 * q['w']) % 7200; fcw.pack(f'h{l}{n}_{i}', P[R][:, Cc])
        fcw.pack(f'h{l}{n}_{len(tl)}', np.where(LW[1], even(F[1], l), 0)); has.setdefault(n, []).append(l)
    def year(Z, ms, name, extra=None):
        T = {(l, k): 0. for l in 'ps' for k in (0, 1)}; X = {(l, k): 0. for l in 'ps' for k in (0, 1)}
        for m in ms:
            p, s = fill(Z[f'p{m:02d}']), fill(Z[f's{m:02d}']); F = [fine(p, np.minimum(s, p), m, k) for k in (0, 1)]; F = [(q, snow('c' if name == '0000' else name, m, k, z)) for k, (q, z) in enumerate(F)]; F = [(np.maximum(q, z), z) for q, z in F]      # what falls as snow is part of what falls
            for i, l in enumerate('ps'):
                out_(l, f'{name}{m:02d}', [F[0][i], F[1][i]])
                for k in (0, 1):
                    T[l, k] = T[l, k] + F[k][i]
                    if extra and m in extra: X[l, k] = X[l, k] + F[k][i]
        for l in 'ps':
            out_(l, name + '00', [T[l, 0], T[l, 1]])
            if extra: out_(l, name + '13', [X[l, 0], X[l, 1]])
        log('anno', name, 'fatto')
    year(clim, range(1, 13), '0000', mon[cur]); [year(Y[y], mon[y], y) for y in sorted(Y)]
    t = 40.7, 16.6; i, j = int(round((90 - t[0]) * 10)), int(round((t[1] + 180) * 10)); log('Matera, mm l\'anno', {y: round(float(sum(Y[y][f'p{m:02d}'][i, j] for m in mon[y]))) for y in sorted(Y)}, 'media', round(float(sum(clim[f'p{m:02d}'][i, j] for m in range(1, 13)))))
    json.dump({'v': 3, 'made': int(time.time() * 1000), 'years': {y: mon[y] for y in sorted(Y)}, 'base': '1991-2020', 'src': 'ERA5-Land', 'fine': 'CHELSA', **({'neve': 'CERRA'} if CE else {}), 'w': {'g': [-180.15, 360, 90.15, 180.3], 'w': 1200, 'h': 601}, 'h': H5, 'has': has, 'hh': {n: ''.join(L) for n, L in has.items()}}, open(f'{out}/index.json', 'w'), separators=(',', ':')); log('MB', round(sum(os.path.getsize(f'{out}/{f}') for f in os.listdir(out)) / 1e6))
if __name__ == '__main__':
    if sys.argv[1] == 'months': months(sys.argv[2], [int(y) for y in sys.argv[3:]])
    else: build(*sys.argv[2:5])

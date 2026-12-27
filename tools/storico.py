"""Archive of what fell, for the map "Storico" of the app (branch 'storico'): precipitation and fresh snow of every month and year from 2020, and their mean of 1991-2020, on all lands at 0.1 degrees (9 km).
Source: ERA5-Land monthly means (Copernicus Climate Change Service, C3S; CC BY 4.0): total_precipitation and snowfall, metres a day. Snow: 1 mm of water = 1 cm of fresh snow.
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
def build(d, out):
    from PIL import Image
    os.makedirs(out, exist_ok=True); fcw.OUT = out; F = sorted(os.listdir(d)); Y = {f[1:5]: np.load(f'{d}/{f}') for f in F if f.startswith('y')}; C = [np.load(f'{d}/{f}') for f in F if f.startswith('c')]; N = sum(int(c['n']) for c in C); log('anni', sorted(Y), 'media su', N, 'anni'); assert N == 30
    clim = {f'{a}{m:02d}': sum(c[f'{a}{m:02d}'] * int(c['n']) for c in C) / N for a in 'ps' for m in range(1, 13)}; has = {}; mon = {y: [m for m in range(1, 13) if f'p{m:02d}' in Y[y]] for y in Y}; cur = max(Y); TOP = {'p': 10000, 's': 3000}
    # the reanalysis gives zeros or tiny values on a belt of sea around the coasts: only the squares whose middle is on the land (Natural Earth 1:50 million) are kept; then the values reach three squares
    # into the sea, and the map cuts them on the true coast
    from scipy import ndimage
    from PIL import ImageDraw
    P0 = sum(clim[f'p{m:02d}'] for m in range(1, 13)); im = Image.new('L', (3600, 1801)); dr = ImageDraw.Draw(im)
    for R in json.load(open(os.path.join(HERE, '..', 'data', 'geo', 'land50.json'))):
        if len(R) > 2: dr.polygon([((x + 180) * 10, (90 - y) * 10) for x, y in R], fill=1)
    land0 = np.isfinite(P0) & (np.array(im) > 0) & (np.nan_to_num(P0) > .3); D, IX = ndimage.distance_transform_edt(~land0, return_indices=True); land = D <= 3; log('terra', round(float(land0.mean()), 3), 'con dati', round(float(np.isfinite(P0).mean()), 3))
    def draw(l, n, v):
        a = np.where(land, np.nan_to_num(v)[IX[0], IX[1]], 0).astype(np.float32); w = land.astype(np.float32); enc = lambda x, k: np.where(k > .3, np.maximum(1, np.round(fcw.lg(x / np.maximum(k, .01), TOP[l]))), 0); fcw.pack('w' + l + n, enc(fcw.coarse(a), fcw.coarse(w))); fcw.pieces(l, n, [a, w], enc, None); has.setdefault(n, []).append(l)
    for l in 'ps':
        for m in range(1, 13): draw(l, f'0000{m:02d}', clim[f'{l}{m:02d}'])
        draw(l, '000000', sum(clim[f'{l}{m:02d}'] for m in range(1, 13))); draw(l, '000013', sum(clim[f'{l}{m:02d}'] for m in mon[cur]))
        for y in sorted(Y):
            for m in mon[y]: draw(l, f'{y}{m:02d}', Y[y][f'{l}{m:02d}'])
            draw(l, f'{y}00', sum(Y[y][f'{l}{m:02d}'] for m in mon[y]))
        log('strato', l)
    t = 40.7, 16.6; i, j = int(round((90 - t[0]) * 10)), int(round((t[1] + 180) * 10)); log('Matera, mm l\'anno', {y: round(float(sum(Y[y][f'p{m:02d}'][i, j] for m in mon[y]))) for y in sorted(Y)}, 'media', round(float(sum(clim[f'p{m:02d}'][i, j] for m in range(1, 13)))))
    json.dump({'v': 1, 'made': int(time.time() * 1000), 'years': {y: mon[y] for y in sorted(Y)}, 'base': '1991-2020', 'src': 'ERA5-Land', 'w': {'g': [-180.15, 360, 90.15, 180.3], 'w': 1200, 'h': 601}, 'h': fcw.tiles(), 'has': has, 'hh': {n: ''.join(L) for n, L in has.items()}}, open(f'{out}/index.json', 'w'), separators=(',', ':')); log('MB', round(sum(os.path.getsize(f'{out}/{f}') for f in os.listdir(out)) / 1e6))
if __name__ == '__main__':
    if sys.argv[1] == 'months': months(sys.argv[2], [int(y) for y in sys.argv[3:]])
    else: build(sys.argv[2], sys.argv[3])

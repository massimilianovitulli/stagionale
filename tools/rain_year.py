"""Rain fallen since 1 January over Europe (25°W-45°E, 34-72°N), day by day (for the "pioggia caduta" maps in Mappe -> Premium).
Source: ERA5-Land daily precipitation (Copernicus Climate Data Store, about 9 km, 0.1° grid), published with about 5 days of delay.
In ERA5-Land the total precipitation at 00 UTC of day D is the total of day D-1.
Working folder ry/ (the 'rainyear' branch):
  ry/index.json                 box of the grid and, per year, first and last day available
  ry/<year>/daily.npz           daily totals (int16, 0.1 mm; -1 = sea), the cache: each run asks CDS only for the missing days
  ry/<year>/<YYYY-MM-DD>.png    rain since 1 January up to the end of that day: R*256+G = mm, B = 255 on land
A period chosen in the app is the difference of two images (end day minus the day before the start).
Needs the secret CDS_API_KEY."""
import os, sys, json, time, datetime as dt, numpy as np, cdsapi, eccodes
from PIL import Image
RY = sys.argv[1] if len(sys.argv) > 1 else 'ry'
X0, X1, Y0, Y1, ST = -25.0, 45.0, 34.0, 72.0, 0.1   # all of Europe (the country maps are cut from it in the app)
NX, NY = int(round((X1 - X0) / ST)) + 1, int(round((Y1 - Y0) / ST)) + 1
c = cdsapi.Client(url='https://cds.climate.copernicus.eu/api', key=os.environ['CDSAPI_KEY'], quiet=True)
def log(*a): print('[pioggia anno]', *a, flush=True)
def get(req, path):
    for k in range(12):
        try: c.retrieve('reanalysis-era5-land', req, path); return path
        except Exception as e:
            s = str(e); log('errore', k, s[:300])
            if 'queued' in s.lower() or 'temporar' in s.lower(): time.sleep(240); continue
            if 'no data' in s.lower() or 'not available' in s.lower() or k >= 2: return None
            time.sleep(60)
    return None
def load(y):
    fn = f'{RY}/{y}/daily.npz'
    if os.path.exists(fn):
        z = np.load(fn)
        if z['p'].shape[1:] == (NY, NX): return z['p'].astype(np.int16)
        log('griglia cambiata', z['p'].shape[1:], '->', (NY, NX), ': rielaboro', y)
    n = 366 if (y % 4 == 0) else 365; return np.full((n, NY, NX), -2, np.int16)     # -2 = not downloaded yet
today = dt.date.today(); last_ok = today - dt.timedelta(days=5)
years = sorted({today.year, (today - dt.timedelta(days=10)).year})
DATA = {y: load(y) for y in years}
# months with missing days (up to 5 days ago); the 00 UTC field of day D+1 gives day D
need = {}
for y in years:
    P = DATA[y]
    for k in range(P.shape[0]):
        d = dt.date(y, 1, 1) + dt.timedelta(days=k)
        if d > last_ok: break
        if P[k, 0, 0] == -2 or (P[k] == -2).all(): need.setdefault((y, d.month), []).append(d)
log('giorni mancanti', sum(len(v) for v in need.values()), 'in', len(need), 'mesi')
for (y, m), days in sorted(need.items()):
    stamps = sorted({d + dt.timedelta(days=1) for d in days})          # 00 UTC of the next day
    by_month = {}
    for s in stamps: by_month.setdefault((s.year, s.month), []).append(s.day)
    for (yy, mm), dd in by_month.items():
        path = get({'variable': ['total_precipitation'], 'year': str(yy), 'month': f'{mm:02d}', 'day': [f'{x:02d}' for x in dd], 'time': ['00:00'],
                    'area': [Y1, X0, Y0, X1], 'data_format': 'grib', 'download_format': 'unarchived'}, f'/tmp/tp_{yy}{mm:02d}.grib')
        if not path: log('non ancora disponibili', yy, mm, dd[:3], '…'); continue
        with open(path, 'rb') as fh:
            while True:
                g = eccodes.codes_grib_new_from_file(fh)
                if g is None: break
                ds = str(eccodes.codes_get(g, 'dataDate')); ni, nj = eccodes.codes_get(g, 'Ni'), eccodes.codes_get(g, 'Nj')
                la0 = eccodes.codes_get(g, 'latitudeOfFirstGridPointInDegrees'); lo0 = eccodes.codes_get(g, 'longitudeOfFirstGridPointInDegrees')
                eccodes.codes_set(g, 'missingValue', 9999); v = eccodes.codes_get_values(g).reshape(nj, ni); eccodes.codes_release(g)
                if la0 < Y0 + 1: v = v[::-1]
                lo0 = lo0 - 360 if lo0 > 180 else lo0; j0 = int(round((lo0 - X0) / ST)); i0 = int(round((Y1 - max(la0, Y0 + (nj - 1) * ST)) / ST))
                day = dt.date(int(ds[:4]), int(ds[4:6]), int(ds[6:])) - dt.timedelta(days=1)
                if day.year not in DATA: continue
                G = np.full((NY, NX), -1, np.int16); sub = v[:NY, :NX]; ok = sub < 9000
                G[i0:i0 + sub.shape[0], j0:j0 + sub.shape[1]] = np.where(ok, np.round(np.clip(sub, 0, 3) * 10000), -1).astype(np.int16)   # m -> 0.1 mm
                DATA[day.year][(day - dt.date(day.year, 1, 1)).days] = G
        log('scaricati', yy, mm, len(dd), 'giorni')
idx = json.load(open(f'{RY}/index.json')) if os.path.exists(f'{RY}/index.json') else {}
idx.update(box={'x0': X0, 'y1': Y1, 'nx': NX, 'ny': NY, 'step': ST}, src='ERA5-Land (Copernicus Climate Change Service)', years=idx.get('years', {}))
for y, P in DATA.items():
    os.makedirs(f'{RY}/{y}', exist_ok=True); np.savez_compressed(f'{RY}/{y}/daily.npz', p=P)
    have = [k for k in range(P.shape[0]) if not (P[k] == -2).all()]
    if not have: continue
    lastk = max(k for k in range(P.shape[0]) if all(not (P[q] == -2).all() for q in range(k + 1)))   # last day of an unbroken run from 1 January
    land = P[have[0]] >= 0; cum = np.zeros((NY, NX), np.float64)
    for k in range(lastk + 1):
        cum += np.clip(P[k], 0, None) / 10.0; mm = np.clip(np.round(cum), 0, 65535).astype(np.uint32)
        d = dt.date(y, 1, 1) + dt.timedelta(days=k); fn = f'{RY}/{y}/{d.isoformat()}.png'
        Image.fromarray(np.dstack([(mm >> 8).astype(np.uint8), (mm & 255).astype(np.uint8), np.where(land, 255, 0).astype(np.uint8)]), 'RGB').save(fn, optimize=True)
    idx['years'][str(y)] = {'first': f'{y}-01-01', 'last': (dt.date(y, 1, 1) + dt.timedelta(days=lastk)).isoformat()}
    log(y, 'fino al', idx['years'][str(y)]['last'], '· massimo', int(cum[land].max()), 'mm')
idx['updated'] = dt.datetime.utcnow().strftime('%Y-%m-%dT%H:%MZ')
json.dump(idx, open(f'{RY}/index.json', 'w'))

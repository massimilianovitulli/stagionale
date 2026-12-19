"""Arctic and Antarctic sea ice from the NSIDC Sea Ice Index (G02135 v4, daily, public): concentration maps reprojected on the
0.5° world grid of the globe, and the extent with its anomaly from the 1991-2020 mean of the same days.
OUT/seaice.png: 720 x 361, row 0 = 90°N, column 0 = 0°E; v = concentration % + 1 where >= 15% (0 = open sea / no ice).
OUT/seaice.json: {date, north: {ext, clim, anom}, south: {...}} in millions of km². Skips the work if that day is already there."""
import os, sys, json, datetime as dt, urllib.request
import numpy as np
OUT = sys.argv[1] if len(sys.argv) > 1 else '/tmp/live'
B = 'https://noaadata.apps.nsidc.org/NOAA/G02135/'
MON = ['01_Jan', '02_Feb', '03_Mar', '04_Apr', '05_May', '06_Jun', '07_Jul', '08_Aug', '09_Sep', '10_Oct', '11_Nov', '12_Dec']
def log(*a): print('[banchisa]', *a, flush=True)
def get(u): return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'SeasonWeatherz/1.0'}), timeout=180).read()
meta_p = os.path.join(OUT, 'seaice.json'); old = json.load(open(meta_p)) if os.path.exists(meta_p) else {}
def extent(h):
    rows = []
    for l in get(B + f'{h}/daily/data/{h[0].upper()}_seaice_extent_daily_v4.0.csv').decode().splitlines()[2:]:
        p = [x.strip() for x in l.split(',')[:4]]
        try: rows.append((dt.date(int(p[0]), int(p[1]), int(p[2])), float(p[3])))
        except Exception: pass
    d, e = rows[-1]
    def doy(x): return x.timetuple().tm_yday
    ref = [v for (x, v) in rows if 1991 <= x.year <= 2020 and min(abs(doy(x) - doy(d)), 365 - abs(doy(x) - doy(d))) <= 2]
    c = float(np.mean(ref)); return d, {'ext': round(e, 2), 'clim': round(c, 2), 'anom': round(e - c, 2)}
dn, N = extent('north'); ds_, S = extent('south')
day = min(dn, ds_)
if old.get('date') == day.isoformat(): log('già aggiornata al', day); sys.exit(0)
import rasterio
from pyproj import Transformer
from PIL import Image
LAT = 90 - 0.5 * np.arange(361); LON = 0.5 * np.arange(720); LO, LA = np.meshgrid(np.where(LON > 180, LON - 360, LON), LAT)
V = np.zeros(LA.shape, np.uint8)
for h, d in (('north', dn), ('south', ds_)):
    raw = None
    for back in range(0, 6):
        x = d - dt.timedelta(days=back)
        try: raw = get(B + f'{h}/daily/geotiff/{x.year}/{MON[x.month - 1]}/{h[0].upper()}_{x:%Y%m%d}_concentration_v4.0.tif'); break
        except Exception as e: log('manca', h, x, str(e)[:60])
    if raw is None: continue
    sel = LA >= 30 if h == 'north' else LA <= -39
    with rasterio.MemoryFile(raw) as mf, mf.open() as src:
        A = src.read(1); tr = Transformer.from_crs('EPSG:4326', src.crs, always_xy=True)
        X, Y = tr.transform(LO[sel], LA[sel]); r, c = rasterio.transform.rowcol(src.transform, X, Y); r = np.array(r); c = np.array(c)
        ok = (r >= 0) & (r < src.height) & (c >= 0) & (c < src.width)
        v = np.zeros(r.shape, np.int32); v[ok] = A[r[ok], c[ok]]
    conc = np.where(v <= 1000, v / 10.0, np.where(v == 2510, 100.0, 0.0))      # 2510 = pole hole (always ice), 2530/2540 coast/land, 2550 missing
    out = np.where(conc >= 15, np.round(conc) + 1, 0).astype(np.uint8); V[sel] = out
    log(h, d, 'celle con ghiaccio', int((out > 0).sum()))
os.makedirs(OUT, exist_ok=True); Image.fromarray(V, 'L').save(os.path.join(OUT, 'seaice.png'))
json.dump({'date': day.isoformat(), 'north': N, 'south': S, 'w': 720, 'h': 361, 'st': 0.5, 'lat0': 90, 'lon0': 0, 'base': '1991-2020', 'src': 'NSIDC Sea Ice Index v4'}, open(meta_p, 'w'))
log('fatto', day, 'Artico', N, 'Antartide', S)

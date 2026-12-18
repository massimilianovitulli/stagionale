"""Snow on the ground in Italy from the NOAA IMS daily analysis (1 km, NSIDC G02156): satellites, microwave, stations and
analysts merged every day, so there are no holes under the clouds. Draws the snow on an equirectangular grid over Italy
(lon 6..19, lat 36..47.5, 0.01°) and writes OUT/snow_ims.png + OUT/snow_ims.json. Skips the work if that day is already there."""
import os, sys, json, gzip, io, datetime as dt, urllib.request
import numpy as np
OUT = sys.argv[1] if len(sys.argv) > 1 else '/tmp/live'
BOX = (6.0, 19.0, 36.0, 47.5); RES = 0.01
U = 'https://noaadata.apps.nsidc.org/NOAA/G02156/GIS/1km/{y}/ims{y}{j:03d}_1km_GIS_v1.3.tif.gz'
def log(*a): print('[neve IMS]', *a, flush=True)
meta_p = os.path.join(OUT, 'snow_ims.json'); old = json.load(open(meta_p)) if os.path.exists(meta_p) else {}
today = dt.date.today(); raw = None
for back in range(0, 7):
    d = today - dt.timedelta(days=back)
    if old.get('date') == d.isoformat(): log('già aggiornata al', d); sys.exit(0)
    try:
        raw = urllib.request.urlopen(urllib.request.Request(U.format(y=d.year, j=d.timetuple().tm_yday), headers={'User-Agent': 'SeasonWeatherz/1.0'}), timeout=180).read(); break
    except Exception as e: log('manca', d, str(e)[:60])
if raw is None: log('nessun file IMS recente'); sys.exit(0)
import rasterio
from pyproj import Transformer
from scipy import ndimage
from PIL import Image
with rasterio.MemoryFile(gzip.decompress(raw)) as mf, mf.open() as ds:
    lon = np.arange(BOX[0], BOX[1], RES) + RES / 2; lat = np.arange(BOX[3], BOX[2], -RES) - RES / 2
    LO, LA = np.meshgrid(lon, lat); tr = Transformer.from_crs('EPSG:4326', ds.crs, always_xy=True); X, Y = tr.transform(LO, LA)
    r, c = rasterio.transform.rowcol(ds.transform, X.ravel(), Y.ravel()); r = np.clip(np.array(r), 0, ds.height - 1); c = np.clip(np.array(c), 0, ds.width - 1)
    win = rasterio.windows.Window(c.min(), r.min(), c.max() - c.min() + 1, r.max() - r.min() + 1)
    A = ds.read(1, window=win); V = A[r - r.min(), c - c.min()].reshape(LO.shape)
snow = V == 4
edge = snow & ~ndimage.binary_erosion(snow, iterations=1)
img = np.zeros(snow.shape + (4,), np.uint8)
img[snow] = (250, 253, 255, 238); img[edge] = (70, 140, 215, 255)
os.makedirs(OUT, exist_ok=True); Image.fromarray(img, 'RGBA').save(os.path.join(OUT, 'snow_ims.png'), optimize=False)
land = (V == 2) | snow
json.dump({'date': d.isoformat(), 'box': BOX, 'snow_km2': int(snow.sum() * (RES * 111) ** 2 * np.cos(np.radians(42))), 'land_share': round(float(snow.sum() / max(1, land.sum())) * 100, 1)}, open(meta_p, 'w'))
log('fatto', d, int(snow.sum()), 'pixel di neve')

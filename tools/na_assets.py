"""One-off: base map, line overlay and static grid (land mask + elevation) for the North America view of 'Adesso'.
Same style and format as grid/base_eu.jpg, grid/lines_eu.png, grid/static_eu.png.
Relief: Copernicus DEM GLO-90 (read from the COG overviews, about 5 km); coasts, lakes and borders: Natural Earth 1:50m/1:10m.
Region (also hard-coded in index.html as NA_REG): lon -140..-52, lat 24..72, cells of 0.2° x 0.15°."""
import os, json, io, urllib.request, concurrent.futures as cf
import numpy as np
import rasterio, rasterio.features
from rasterio.transform import from_origin
from rasterio.enums import Resampling
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from PIL import Image

REG = os.environ.get('REG', 'na')     # na = North America; ca = Central America and the Caribbean; dach = Germany, Austria, Switzerland (index.html: NA_REG, CA_REG, DACH_REG)
if REG == 'ca': LON0, LAT0, DLON, DLAT, NX, NY = -118.0, 33.0, 0.1, 0.1, 600, 270   # southern Mexico to Panama, Caribbean down to Trinidad (6°N)
elif REG == 'dach': LON0, LAT0, DLON, DLAT, NX, NY = 5.5, 55.2, 0.05, 0.05, 240, 192   # Germany, Austria and Switzerland (radar view)
elif REG == 'hawaii': LON0, LAT0, DLON, DLAT, NX, NY = -160.8, 22.6, 0.1, 0.1, 60, 39   # Hawaiian islands (radar view, NOAA MRMS)
elif REG == 'europa': LON0, LAT0, DLON, DLAT, NX, NY = -12.0, 71.5, 0.1, 0.1, 480, 370   # the whole of Europe (OPERA radar view)
elif REG == 'ukie': LON0, LAT0, DLON, DLAT, NX, NY = -11.0, 61.0, 0.05, 0.05, 270, 232   # United Kingdom and Ireland (radar view)
elif REG == 'sa': LON0, LAT0, DLON, DLAT, NX, NY = -82.0, 13.5, 0.2, 0.2, 245, 350   # South America
elif REG == 'af': LON0, LAT0, DLON, DLAT, NX, NY = -18.5, 38.0, 0.2, 0.2, 355, 370   # Africa
elif REG == 'me': LON0, LAT0, DLON, DLAT, NX, NY = 24.5, 46.0, 0.15, 0.15, 360, 230   # Middle East, Caucasus, Iran and Pakistan
elif REG == 'as': LON0, LAT0, DLON, DLAT, NX, NY = 60.0, 55.0, 0.2, 0.2, 400, 300   # South, East and South-East Asia
elif REG == 'oc': LON0, LAT0, DLON, DLAT, NX, NY = 110.0, -9.0, 0.2, 0.2, 350, 200   # Australia and New Zealand
else: LON0, LAT0, DLON, DLAT, NX, NY = -140.0, 72.0, 0.2, 0.15, 440, 320        # Canada up to 72°N, south to 24°N
LON1, LAT1 = LON0 + NX * DLON, LAT0 - NY * DLAT
W = 1300; H = int(round(W / ((LON1 - LON0) * np.cos(np.radians((LAT0 + LAT1) / 2)) / (LAT0 - LAT1))))
OUT = 'grid'; NE = 'https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/'
def log(*a): print('[' + REG + ']', *a, flush=True)
def gj(name): return json.loads(urllib.request.urlopen(NE + name, timeout=300).read())

# ---- relief at 0.05° (20 x 20 cells per 1° tile)
F = 50 if REG == 'hawaii' else 20; ST = 1 / F   # small islands need a finer relief
Z = np.zeros((int(round((LAT0 - LAT1) * F)), int(round((LON1 - LON0) * F))), np.float32)
def tile(la, lo):
    n = f"Copernicus_DSM_COG_30_{'N' if la >= 0 else 'S'}{abs(la):02d}_00_{'E' if lo >= 0 else 'W'}{abs(lo):03d}_00_DEM"
    try:
        with rasterio.open(f'/vsicurl/https://copernicus-dem-90m.s3.amazonaws.com/{n}/{n}.tif') as src:
            a = src.read(1, out_shape=(F, F), resampling=Resampling.average).astype(np.float32)
        a[a < -500] = 0; return la, lo, a
    except Exception: return la, lo, None
os.environ.setdefault('GDAL_DISABLE_READDIR_ON_OPEN', 'EMPTY_DIR'); os.environ.setdefault('CPL_VSIL_CURL_ALLOWED_EXTENSIONS', '.tif')
jobs = [(la, lo) for la in range(int(np.floor(LAT1)), int(np.ceil(LAT0))) for lo in range(int(np.floor(LON0)), int(np.ceil(LON1)))]
n = 0
with cf.ThreadPoolExecutor(32) as ex:
    for la, lo, a in ex.map(lambda t: tile(*t), jobs):
        if a is None: continue
        i0 = int(round((LAT0 - (la + 1)) * F)); j0 = int(round((lo - LON0) * F))
        a0, b0_ = max(0, -i0), max(0, -j0); i1, j1 = min(Z.shape[0], i0 + F), min(Z.shape[1], j0 + F)   # tiles cut by a region edge off the whole degree
        if i1 > i0 + a0 and j1 > j0 + b0_: Z[i0 + a0:i1, j0 + b0_:j1] = a[a0:a0 + i1 - i0 - a0, b0_:b0_ + j1 - j0 - b0_]
        n += 1
log('tile', n, 'di', len(jobs), 'quota max', int(Z.max()))

# ---- land mask from Natural Earth 1:10m land minus lakes, rasterised on the 0.05° grid
tr = from_origin(LON0, LAT0, ST, ST)
land = gj('ne_10m_land.geojson'); lakes = gj('ne_10m_lakes.geojson' if REG in ('dach', 'ukie') else 'ne_50m_lakes.geojson')
L = rasterio.features.rasterize(((f['geometry'], 1) for f in land['features']), out_shape=Z.shape, transform=tr, fill=0, dtype='uint8')
LK = rasterio.features.rasterize(((f['geometry'], 1) for f in lakes['features']), out_shape=Z.shape, transform=tr, fill=0, dtype='uint8')
LAND = (L == 1) & (LK == 0)

# ---- static grid 0.2° x 0.15° (4 x 3 blocks of 0.05°): R = land (share > 0.5), G = elevation / 16
BY, BX = int(round(DLAT * F)), int(round(DLON * F)); lb = LAND.reshape(NY, BY, NX, BX).mean((1, 3)); zb = np.clip(Z, 0, 4080).reshape(NY, BY, NX, BX).mean((1, 3))
LT = 0.3 if REG == 'ca' else 0.5    # keep the small Caribbean islands
Image.fromarray(np.dstack([(lb > LT).astype(np.uint8) * 255, np.round(zb / 16).astype(np.uint8), np.zeros((NY, NX), np.uint8)]), 'RGB').save(f'{OUT}/static_{REG}.png', optimize=True)

# ---- base map: sea and land colours of the European map, land lightly shaded (sun from the north-west)
dy = ST * 111320.0; lat_c = LAT0 - (np.arange(Z.shape[0]) + 0.5) * ST; dx = dy * np.cos(np.radians(lat_c))[:, None]
gy, gx = np.gradient(Z); gy = -gy / dy; gx = gx / dx
slope = np.arctan(np.hypot(gx, gy)); asp = np.arctan2(-gx, gy); az, alt = np.radians(315), np.radians(45)
hs = np.sin(alt) * np.cos(slope) + np.cos(alt) * np.sin(slope) * np.cos(az - asp)
sh = np.clip(1 + 0.45 * (hs - np.sin(alt)), 0.75, 1.12)[..., None]
SEA = np.array([230, 237, 245], np.float32); LND = np.array([213, 210, 193], np.float32)
img = np.where(LAND[..., None], np.clip(LND * sh, 0, 255), SEA).astype(np.uint8)
Image.fromarray(img).resize((W, H), Image.LANCZOS).save(f'{OUT}/base_{REG}.jpg', quality=84)

# ---- line overlay: coasts, lakes, country borders, states and provinces
def lines(feats):
    out = []
    for f in feats:
        g = f['geometry']; t = g['type']; C = g['coordinates']
        parts = [C] if t == 'LineString' else C if t == 'MultiLineString' else [r for r in C] if t == 'Polygon' else [r for p in C for r in p]
        for p in parts:
            p = np.array(p)[:, :2]
            if p[:, 0].max() < LON0 - 1 or p[:, 0].min() > LON1 + 1 or p[:, 1].max() < LAT1 - 1 or p[:, 1].min() > LAT0 + 1: continue
            out.append(p)
    return out
coast = lines(land['features']); lk = lines(lakes['features'])      # coast = outline of the 1:10m land (the 1:50m coastline has gaps around Hudson Bay)
A1 = {'sa': ('BRA', 'ARG'), 'af': ('ZAF', 'NGA'), 'me': ('IRN', 'SAU', 'TUR'), 'as': ('CHN', 'IND'), 'oc': ('AUS',)}.get(REG) or (('MEX',) if REG == 'ca' else () if REG == 'hawaii' else ('DEU', 'AUT', 'CHE') if REG == 'dach' else ('GBR', 'IRL') if REG == 'ukie' else () if REG == 'europa' else ('USA', 'CAN', 'MEX'))
RES = '10m' if REG in ('dach', 'ukie') else '50m'
b0 = lines(gj(f'ne_{RES}_admin_0_boundary_lines_land.geojson')['features'])
b1 = lines([f for f in gj(f'ne_{RES}_admin_1_states_provinces_lines.geojson')['features'] if f['properties'].get('adm0_a3') in A1 or f['properties'].get('ADM0_A3') in A1])
fig = plt.figure(figsize=(W / 100, H / 100), dpi=100); ax = fig.add_axes([0, 0, 1, 1]); ax.axis('off')
ax.add_collection(LineCollection(b1, colors='#9aa0a8', linewidths=0.5))
ax.add_collection(LineCollection(coast, colors='#3d4752', linewidths=0.9)); ax.add_collection(LineCollection(lk, colors='#3d4752', linewidths=0.7))
ax.add_collection(LineCollection(b0, colors='#6d737b', linewidths=0.8))
ax.set_xlim(LON0, LON1); ax.set_ylim(LAT1, LAT0); ax.set_aspect('auto')
fig.savefig(f'{OUT}/lines_{REG}.png', dpi=100, transparent=True); plt.close(fig)
json.dump(dict(lon0=LON0, lat0=LAT0, dlon=DLON, dlat=DLAT, nx=NX, ny=NY, w=W, h=H), open(f'{OUT}/{REG}_region.json', 'w'))
log('scritte base, lines, static', REG, W, H)

"""Precipitation radar over Italy for the app: Radar-DPC (Dipartimento della Protezione Civile, CC BY-SA 4.0),
product SRI (surface rainfall intensity, mm/h, every 5 min). Keeps the last 2 hours at 10-minute steps as palette PNGs
on the app's Italy map grid (equirectangular, same bounds as grid/base_it.jpg) in LIVE/radar/, plus LIVE/radar.json."""
import os, sys, json, time, glob, datetime as dt, urllib.request
import numpy as np
from PIL import Image
LIVE = sys.argv[1] if len(sys.argv) > 1 else '/tmp/live'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B = json.load(open(os.path.join(ROOT, 'grid', 'meta.json')))['regions']['it']
W, H = B['w'] // 2, B['h'] // 2
API = 'https://radar-api.protezionecivile.it/'
HD = {'User-Agent': 'SeasonWeatherz/1.0 (github.com/massimilianovitulli/stagionale)', 'origin': 'https://radar.protezionecivile.it', 'content-type': 'application/json'}
def log(*a): print('[radar]', *a, flush=True)
def req(url, data=None, timeout=60):
    r = urllib.request.Request(url, data=json.dumps(data).encode() if data is not None else None, headers=HD, method='POST' if data is not None else 'GET')
    with urllib.request.urlopen(r, timeout=timeout) as f: return f.read()
def find_ms(o):
    if isinstance(o, (int, float)) and o > 1e12: return int(o)
    if isinstance(o, dict):
        for v in o.values():
            m = find_ms(v)
            if m: return m
    if isinstance(o, list):
        for v in o:
            m = find_ms(v)
            if m: return m
    return None
def find_url(o):
    if isinstance(o, str) and o.startswith('http'): return o
    if isinstance(o, dict):
        for v in o.values():
            u = find_url(v)
            if u: return u
    return None
# rain-rate colours (mm/h) with alpha
LEV = [0.2, 0.5, 1, 2, 4, 7, 10, 20, 40, 70]
COL = [(166, 216, 246, 150), (115, 186, 236, 185), (60, 140, 220, 210), (30, 100, 200, 225), (40, 170, 70, 230), (240, 220, 50, 235), (245, 150, 30, 240), (225, 50, 40, 245), (190, 20, 120, 250), (130, 20, 170, 255)]
def render(tif, out):
    import rasterio
    from rasterio.warp import reproject, Resampling
    from rasterio.transform import from_bounds
    with rasterio.open(tif) as src:
        a = src.read(1).astype('float32'); nod = src.nodata
        if nod is not None: a[a == nod] = np.nan
        a[a < 0] = np.nan
        dst = np.full((H, W), np.nan, dtype='float32')
        lon0, lat0 = B['lon0'], B['lat0']; lon1, lat1 = lon0 + B['nx'] * B['dlon'], lat0 - B['ny'] * B['dlat']
        reproject(a, dst, src_transform=src.transform, src_crs=src.crs, dst_transform=from_bounds(lon0, lat1, lon1, lat0, W, H), dst_crs='EPSG:4326', resampling=Resampling.bilinear, src_nodata=np.nan, dst_nodata=np.nan)
    idx = np.zeros((H, W), dtype=np.uint8)
    for i, l in enumerate(LEV): idx[np.nan_to_num(dst, nan=-1) >= l] = i + 1
    cov = np.isfinite(dst); idx[~cov] = len(COL) + 1
    im = Image.fromarray(idx, 'P'); pal = [0, 0, 0] + [c for col in COL for c in col[:3]] + [120, 120, 130]; im.putpalette(pal + [0] * (768 - len(pal)))
    im.save(out, transparency=bytes([0] + [c[3] for c in COL] + [55]))
    return float(np.nanmax(dst)) if cov.any() else 0.0, float(cov.mean())

os.makedirs(os.path.join(LIVE, 'radar'), exist_ok=True)
meta_p = os.path.join(LIVE, 'radar.json'); meta = json.load(open(meta_p)) if os.path.exists(meta_p) else {'frames': []}
try: last = find_ms(json.loads(req(API + 'findLastProductByType?type=SRI')))
except Exception as e: log('errore ultimo prodotto', e); last = None
if not last: log('nessun prodotto disponibile'); sys.exit(0)
log('ultimo SRI', dt.datetime.fromtimestamp(last / 1000, dt.timezone.utc))
step = 600_000; want = [last - k * step for k in range(12)][::-1]
have = {f['t']: f for f in meta['frames'] if os.path.exists(os.path.join(LIVE, 'radar', f['f'])) and meta.get('v') == 2}
frames = []
for t in want:
    if t in have: frames.append(have[t]); continue
    try:
        u = find_url(json.loads(req(API + 'downloadProduct', {'productType': 'SRI', 'productDate': t})))
        if not u: log('nessun URL', t); continue
        raw = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': HD['User-Agent']}), timeout=120).read()
        open('/tmp/sri.tif', 'wb').write(raw)
        name = dt.datetime.fromtimestamp(t / 1000, dt.timezone.utc).strftime('%Y%m%d%H%M') + '.png'
        mx, cov = render('/tmp/sri.tif', os.path.join(LIVE, 'radar', name))
        frames.append({'t': t, 'f': name, 'max': round(mx, 1)}); log('fotogramma', name, f'max {mx:.1f} mm/h, copertura {cov:.0%}', f'{len(raw) // 1024} kB')
    except Exception as e: log('errore fotogramma', t, repr(e)[:200])
keep = {f['f'] for f in frames}
for p in glob.glob(os.path.join(LIVE, 'radar', '*.png')):
    if os.path.basename(p) not in keep: os.remove(p)
json.dump({'v': 2, 'src': 'Radar-DPC, Dipartimento della Protezione Civile (CC BY-SA 4.0)', 'lev': LEV, 'col': ['#%02x%02x%02x' % c[:3] for c in COL], 'w': W, 'h': H, 'frames': frames}, open(meta_p, 'w'))
log('fotogrammi', len(frames))

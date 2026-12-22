"""Lightning seen from space: EUMETSAT MTG Lightning Imager, Accumulated Flash Area (EUMETView WMS, 5-minute steps).
Keeps the last 150 minutes in LIVE/lightning.json as points on a 0.05° grid: {"pts": {"<ms>": [[lon, lat], ...]}, "box": [...]}.
EUMETSAT data: free and unrestricted (essential data); credit "EUMETSAT". Run each radar round, before the radar scripts."""
import os, sys, io, json, time, urllib.request, datetime as dt
import numpy as np
from PIL import Image
LIVE = sys.argv[1] if len(sys.argv) > 1 else '/tmp/live'
OUT = os.path.join(LIVE, 'lightning.json'); os.makedirs(LIVE, exist_ok=True)
BOX = (-30.0, 20.0, 50.0, 72.0); RES = 0.05   # lon0, lat0, lon1, lat1: Europe, the Mediterranean and North Africa
W, H = int(round((BOX[2] - BOX[0]) / RES)), int(round((BOX[3] - BOX[1]) / RES))
UA = {'User-Agent': 'Foreclime/1.0 (github.com/massimilianovitulli/stagionale)'}
def log(*a): print('[fulmini]', *a, flush=True)
def get(u, t=60):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t) as r: return r.read()
    except Exception as e: log('errore', str(e)[:100]); return None
try: D = json.load(open(OUT))
except Exception: D = {'pts': {}}
now = dt.datetime.now(dt.timezone.utc); end = now.replace(second=0, microsecond=0); end -= dt.timedelta(minutes=end.minute % 5 + 5)   # the product of a step comes a few minutes later
want = [end - dt.timedelta(minutes=5 * k) for k in range(30)]
todo = [t for t in want if str(int(t.timestamp() * 1000)) not in D['pts']][:8]   # backfill a little at a time
for t in todo:
    u = (f'https://view.eumetsat.int/geoserver/ows?service=WMS&request=GetMap&version=1.3.0&layers=mtg_fd:li_afa&styles=&crs=EPSG:4326'
         f'&bbox={BOX[1]},{BOX[0]},{BOX[3]},{BOX[2]}&width={W}&height={H}&format=image/png&transparent=true&time={t:%Y-%m-%dT%H:%M:00Z}')
    b = get(u)
    if not b: continue
    try: a = np.array(Image.open(io.BytesIO(b)).convert('RGBA'))[:, :, 3]
    except Exception: log('immagine illeggibile', t); continue
    ys, xs = np.nonzero(a > 40)
    pts = sorted({(round(BOX[0] + (x + 0.5) * RES, 2), round(BOX[3] - (y + 0.5) * RES, 2)) for y, x in zip(ys, xs)})
    if len(pts) > 6000: pts = pts[:: len(pts) // 6000 + 1]
    D['pts'][str(int(t.timestamp() * 1000))] = [list(p) for p in pts]; log(f'{t:%H:%M}', len(pts), 'punti')
cut = int((now - dt.timedelta(minutes=150)).timestamp() * 1000)
D['pts'] = {k: v for k, v in D['pts'].items() if int(k) >= cut}; D['box'] = BOX; D['res'] = RES; D['src'] = 'EUMETSAT MTG Lightning Imager'
json.dump(D, open(OUT, 'w'), separators=(',', ':')); log('passi tenuti', len(D['pts']), 'kB', os.path.getsize(OUT) // 1024)

"""Precipitation radar over Italy for the app: Radar-DPC (Dipartimento della Protezione Civile, CC BY-SA 4.0),
product SRI (surface rainfall intensity, mm/h, every 5 min). Keeps the last 2 hours at 5-minute steps on the app's Italy map grid
(equirectangular, same bounds as grid/base_it.jpg) in LIVE/radar/, plus LIVE/radar.json. Each frame twice:
  <time>.png   palette image, one colour per class (the "original" look)
  v<time>.png  grey image with the rain rate on a log scale (0 = dry, 1-254 = rain, 255 = not covered), coloured and smoothed in the app
Plus a nowcast for the next hour (12 frames of 5 minutes, 'fc': 1): the motion of the rain areas is measured between the last frames
(block matching by cross-correlation on tiles, smoothed) and the last frame is moved along it (semi-Lagrangian extrapolation)."""
import os, sys, json, time, glob, datetime as dt, urllib.request
import numpy as np
from PIL import Image
LIVE = sys.argv[1] if len(sys.argv) > 1 else '/tmp/live'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B = json.load(open(os.path.join(ROOT, 'grid', 'meta.json')))['regions']['it']
W, H = B['w'], B['h'] // 2 * 2      # about 1 km, the resolution of the radar product (until 25 Dec 2026: half of it)
API = 'https://radar-api.protezionecivile.it/'
HD = {'User-Agent': 'Foreclime/1.0 (github.com/massimilianovitulli/stagionale)', 'origin': 'https://radar.protezionecivile.it', 'content-type': 'application/json'}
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
    cov = np.isfinite(dst); palette_png(dst, out)
    return float(np.nanmax(dst)) if cov.any() else 0.0, float(cov.mean())
RMAX = 150.0
def save_val(dst, out):
    v = np.where(np.isfinite(dst), np.round(1 + 253 * np.log1p(np.clip(np.nan_to_num(dst), 0, RMAX)) / np.log1p(RMAX)), 255)
    v = np.where(np.isfinite(dst) & (np.nan_to_num(dst) < 0.1), 0, v).astype(np.uint8); Image.fromarray(v, 'L').save(out, compress_level=9)
def load_val(out):
    v = np.array(Image.open(out)).astype(np.float32); r = np.expm1((v - 1) / 253 * np.log1p(RMAX)); r[v == 0] = 0; r[v == 255] = np.nan; return r
def palette_png(r, out):
    full = r; r = r[::max(1, r.shape[1] // 600), ::max(1, r.shape[1] // 600)]; idx = np.zeros(r.shape, dtype=np.uint8)      # the coloured picture is only a reserve: small
    for i, l in enumerate(LEV): idx[np.nan_to_num(r, nan=-1) >= l] = i + 1
    idx[~np.isfinite(r)] = len(COL) + 1
    im = Image.fromarray(idx, 'P'); pal = [0, 0, 0] + [c for col in COL for c in col[:3]] + [120, 120, 130]; im.putpalette(pal + [0] * (768 - len(pal)))
    im.save(out, transparency=bytes([0] + [c[3] for c in COL] + [55])); save_val(full, os.path.join(os.path.dirname(out), 'v' + os.path.basename(out)))
def motion(a, b, lag_steps):
    """displacement per 5 minutes (pixels) from frame a (older, lag_steps x 5 min before) to frame b:
    block matching on the half-resolution log rain rate (tiles of 64 px, every shift up to +-32 px, least squared difference), then a smooth field"""
    from scipy import ndimage
    A, Bv = np.log1p(np.nan_to_num(a)), np.log1p(np.nan_to_num(b)); H_, W_ = A.shape
    a2 = A[:H_ // 2 * 2, :W_ // 2 * 2].reshape(H_ // 2, 2, W_ // 2, 2).mean((1, 3)); b2 = Bv[:H_ // 2 * 2, :W_ // 2 * 2].reshape(H_ // 2, 2, W_ // 2, 2).mean((1, 3))
    h, w = a2.shape; T, M = 32, 16; ny_, nx_ = (h - 2 * M) // T, (w - 2 * M) // T
    if ny_ < 1 or nx_ < 1: return np.zeros(A.shape, np.float32), np.zeros(A.shape, np.float32), 0
    core = b2[M:M + ny_ * T, M:M + nx_ * T]; wet = (core > 0.2).reshape(ny_, T, nx_, T).mean((1, 3)) >= 0.05
    best = np.full((ny_, nx_), np.inf); by = np.zeros((ny_, nx_)); bx = np.zeros((ny_, nx_))
    for dy in range(-M, M + 1):
        for dx in range(-M, M + 1):
            src = a2[M - dy:M - dy + ny_ * T, M - dx:M - dx + nx_ * T]                      # where the rain at (y, x) now was before
            e = ((core - src) ** 2).reshape(ny_, T, nx_, T).sum((1, 3)) + 1e-3 * (dy * dy + dx * dx)
            upd = e < best; best[upd] = e[upd]; by[upd] = dy; bx[upd] = dx
    ys, xs = np.nonzero(wet)
    us = bx[ys, xs] * 2 / lag_steps; vs = by[ys, xs] * 2 / lag_steps; cy = (M + ys * T + T / 2) * 2; cx = (M + xs * T + T / 2) * 2
    U = np.zeros(A.shape, np.float32); V = np.zeros(A.shape, np.float32)
    if len(us) >= 2:
        mu, mv = np.median(us), np.median(vs); gy, gx = np.mgrid[0:H_:16, 0:W_:16]; wsum = np.full(gy.shape, 0.3); gu = wsum * mu; gv = wsum * mv
        for y, x, u, v in zip(cy, cx, us, vs):
            if abs(u - mu) > 5 or abs(v - mv) > 5: continue          # an odd tile (new or dying cells) is not a motion
            ww = np.exp(-((gy - y) ** 2 + (gx - x) ** 2) / (2 * 90 ** 2)); gu = gu + ww * u; gv = gv + ww * v; wsum = wsum + ww
        gu /= wsum; gv /= wsum
        U = ndimage.zoom(gu, (H_ / gu.shape[0], W_ / gu.shape[1]), order=1)[:H_, :W_]; V = ndimage.zoom(gv, (H_ / gv.shape[0], W_ / gv.shape[1]), order=1)[:H_, :W_]
        U = np.pad(U, ((0, H_ - U.shape[0]), (0, W_ - U.shape[1])), mode='edge'); V = np.pad(V, ((0, H_ - V.shape[0]), (0, W_ - V.shape[1])), mode='edge')
    return U, V, len(us)
def model_rain():
    """MV Deep consensus rain rate (mm/h) on the radar grid, 3-hour steps, from the mvdeep branch; returns a function time (ms) -> field or None"""
    try:
        import io
        raw = urllib.request.urlopen(urllib.request.Request('https://raw.githubusercontent.com/massimilianovitulli/stagionale/mvdeep/rain_now.npz', headers={'User-Agent': HD['User-Agent']}), timeout=60).read()
        z = np.load(io.BytesIO(raw)); r = z['r'].astype(np.float32) / 10; t0 = [dt.datetime.fromisoformat(x.replace('Z', '+00:00')).timestamp() * 1000 for x in z['t0']]
        log('pioggia MV Deep per la previsione:', len(t0), 'passi dal', z['t0'][0])
        def at(t):
            for i, a in enumerate(t0):
                if a <= t < a + 3 * 3600_000: return r[i]
            return None
        return at
    except Exception as e: log('pioggia MV Deep non disponibile', str(e)[:120]); return None
LT = {'st': 'none'}   # state of the lightning of this round (see lightning())
def lt_split(frames, folder):
    """The lightning leaves radar.json (Europe alone was 618 kB of points that every phone downloaded, wanted or not) and goes to radar_lt.json,
    which the app asks for only when the lightning layer is on. Each frame keeps 'ln', its number of strikes. Returns the fields for radar.json.
    radar_lt.json: {"lt": {frame file: [lon*100, lat*100, age, lon*100, lat*100, age, ...]}}, age 0 = last 5 minutes, 1 = 5-15, 2 = 15-30."""
    out = {}
    for f in frames:
        P = f.pop('lt', None) or []; f['ln'] = len(P)
        if P: out[f['f']] = [int(round(v * 100)) if i < 2 else int(v) for q in P for i, v in enumerate(q)]
    tmp = os.path.join(folder, 'radar_lt.json.tmp')
    with open(tmp, 'w') as fh: json.dump({'v': 1, 'st': LT['st'], 'lt': out}, fh, separators=(',', ':'))
    os.replace(tmp, os.path.join(folder, 'radar_lt.json')); log('fulmini:', LT['st'], sum(f['ln'] for f in frames), 'punti in', len(out), 'immagini,', os.path.getsize(os.path.join(folder, 'radar_lt.json')) // 1024, 'kB')
    return {'lt': LT['st']}
MOT = {}   # motion of the last nowcast (pixels per 5 minutes), for the lightning carried along
def lightning(frames, box):
    """lightning of the Lightning Imager (LIVE/../lightning.json) on the frames: each past frame gets the strikes of its 5 minutes,
    each forecast frame the strikes of the last 15 minutes moved along the rain motion (where storms are heading)"""
    lon0, lat0, lon1, lat1 = box; LT['st'] = 'none'
    for base in (LIVE, os.path.dirname(LIVE)):
        p_ = os.path.join(base, 'lightning.json')
        if os.path.exists(p_): break
    else: return
    try: J = json.load(open(p_)); L = {int(k): np.array(v, np.float32).reshape(-1, 2) for k, v in J['pts'].items()}
    except Exception as e: log('fulmini illeggibili', e); return
    # what the app may say: 'ok' = the satellite was read up to the last image (no dot then means no lightning); 'old' = its last step is more than
    # 40 minutes before our last image; 'nocover' = this area is outside what the satellite sees (the Americas, Hawaii); 'none' = not read
    bx = J.get('box')
    if bx and (lon1 < bx[0] or lon0 > bx[2] or lat0 < bx[1] or lat1 > bx[3]): LT['st'] = 'nocover'; return
    last = max((f['t'] for f in frames if not f.get('fc')), default=0)
    LT['st'] = 'ok' if L and last - max(L) <= 40 * 60000 else 'old'
    inb = lambda P: P[(P[:, 0] >= lon0) & (P[:, 0] <= lon1) & (P[:, 1] >= lat1) & (P[:, 1] <= lat0)] if len(P) else P
    past = [f for f in frames if not f.get('fc')]
    for f in past:   # the strikes of the last 30 minutes before the image, with their age: 0 = last 5 min, 1 = 5-15 min, 2 = 15-30 min
        out = {}
        for k, v in L.items():
            a = (f['t'] - k) / 60000
            if not 0 <= a < 30: continue
            age = 0 if a < 5 else 1 if a < 15 else 2
            for q in np.round(inb(v), 2).tolist():
                key = (q[0], q[1]); out[key] = min(out.get(key, 9), age)
        if out: f['lt'] = [[x, y, g] for (x, y), g in out.items()]
        else: f.pop('lt', None)
    if not past or 'uv' not in MOT: return
    t0 = past[-1]['t']; P = np.concatenate([inb(v) for k, v in L.items() if t0 - 15 * 60000 < k <= t0] or [np.zeros((0, 2), np.float32)])
    if not len(P): return
    U, V = MOT['uv']; h_, w_ = U.shape
    x = (P[:, 0] - lon0) / (lon1 - lon0) * w_ - 0.5; y = (lat0 - P[:, 1]) / (lat0 - lat1) * h_ - 0.5
    ix, iy = np.clip(x.round().astype(int), 0, w_ - 1), np.clip(y.round().astype(int), 0, h_ - 1); u, v = U[iy, ix], V[iy, ix]
    for f in frames:
        if not f.get('fc'): continue
        k = round((f['t'] - t0) / 300_000)
        if k > 9: f.pop('lt', None); continue   # beyond 45 minutes a storm cell may well be gone
        xs, ys = x + k * u, y + k * v
        Q = np.stack([lon0 + (xs + 0.5) / w_ * (lon1 - lon0), lat0 - (ys + 0.5) / h_ * (lat0 - lat1)], 1)
        Q = np.unique(np.round(Q, 2), axis=0); f['lt'] = [[x, y, 0] for x, y in Q.tolist()]
def nowcast(frames):
    """12 frames of 5 minutes after the last one, moved along the measured motion"""
    from scipy import ndimage
    past = [f for f in frames if not f.get('fc')]
    if len(past) < 4: return []
    R0 = load_val(os.path.join(LIVE, 'radar', 'v' + past[-1]['f'])); R3 = load_val(os.path.join(LIVE, 'radar', 'v' + past[-4]['f'])); K = max(1, round(R0.shape[1] / 600))      # the motion is measured on squares of about 2 km, as always: finer, fast showers would leave the search window
    lag = round((past[-1]['t'] - past[-4]['t']) / 300_000) or 3
    def small(a): h, w = a.shape[0] // K * K, a.shape[1] // K * K; return np.nan_to_num(a)[:h, :w].reshape(h // K, K, w // K, K).mean((1, 3))
    def big(a): return K * ndimage.zoom(a, (R0.shape[0] / a.shape[0], R0.shape[1] / a.shape[1]), order=1) if K > 1 else a
    U, V, n = motion(small(R3), small(R0), lag); U, V = big(U), big(V); MOT['uv'] = (U, V); log('moto delle piogge da', n, 'riquadri, medio', round(float(np.median(U)), 2), round(float(np.median(V)), 2), 'px / 5 min')
    cov = np.isfinite(R0); R = np.nan_to_num(R0); yy, xx = np.mgrid[0:R.shape[0], 0:R.shape[1]].astype(np.float32); out = []
    MOD = model_rain()
    for k in range(1, 13):
        t = past[-1]['t'] + k * 300_000; src = [yy - k * V, xx - k * U]
        F = ndimage.map_coordinates(R, src, order=1, mode='constant', cval=0.0) * (0.985 ** k)   # slow decay: cells don't live for ever
        M = MOD(t) if MOD else None
        if M is not None and M.shape != R.shape and abs(M.shape[0] / M.shape[1] - R.shape[0] / R.shape[1]) < .02: M = ndimage.zoom(M, (R.shape[0] / M.shape[0], R.shape[1] / M.shape[1]), order=1)
        if M is not None and M.shape == R.shape:
            # growth and decay along the path from the MV Deep consensus: rain moving up a slope or onto the windward side grows, on the lee side
            # of the Apennines or the Alps it dies out (ratio of the model rain where the rain is now and where it came from)
            Ms = ndimage.gaussian_filter(M, 3 * K); G = np.clip((Ms + 0.3) / (ndimage.map_coordinates(Ms, src, order=1, mode='nearest') + 0.3), 0.35, 2.5)
            F = F * G ** 0.7
            # and, as minutes go by, a growing share of the model's own rain (new cells the radar cannot see coming): 5% after 5 min, 35% after 1 hour
            w = 0.05 + 0.30 * (k - 1) / 11; F = (1 - w) * F + w * ndimage.gaussian_filter(M, 1.5 * K)
        F = np.where(cov, F, np.nan)
        name = 'fc' + dt.datetime.fromtimestamp(t / 1000, dt.timezone.utc).strftime('%Y%m%d%H%M') + '.png'; palette_png(F, os.path.join(LIVE, 'radar', name))
        out.append({'t': t, 'f': name, 'fc': 1, 'max': round(float(np.nanmax(F)) if cov.any() else 0, 1)})
    return out

os.makedirs(os.path.join(LIVE, 'radar'), exist_ok=True)
meta_p = os.path.join(LIVE, 'radar.json'); meta = json.load(open(meta_p)) if os.path.exists(meta_p) else {'frames': []}
try: last = find_ms(json.loads(req(API + 'findLastProductByType?type=SRI')))
except Exception as e: log('errore ultimo prodotto', e); last = None
NOW = int(time.time() * 1000); old = [f for f in meta['frames'] if not f.get('fc') and NOW - f['t'] < 3 * 3600_000 and meta.get('w') == W]
# The service sometimes names a product of days ago as the latest (24 Dec 2026, for an hour: 15 Dec). A latest that is old, or older than what we
# already have, is not believed: we ask for the times of the last half hour by the clock, and what is already published is never replaced by less.
if not last or NOW - last > 25 * 60_000 or (old and last < old[-1]['t']):
    log('ultimo prodotto non credibile', last and dt.datetime.fromtimestamp(last / 1000, dt.timezone.utc)); last = NOW // 300_000 * 300_000 - 300_000
log('ultimo SRI', dt.datetime.fromtimestamp(last / 1000, dt.timezone.utc))
step = 300_000; want = [last - k * step for k in range(24)][::-1]
have = {f['t']: f for f in meta['frames'] if not f.get('fc') and os.path.exists(os.path.join(LIVE, 'radar', f['f'])) and os.path.exists(os.path.join(LIVE, 'radar', 'v' + f['f'])) and meta.get('v') == 3 and meta.get('w') == W}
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
seen = {f['t']: f for f in old if os.path.exists(os.path.join(LIVE, 'radar', 'v' + f['f']))}; seen.update({f['t']: f for f in frames})
frames = [seen[t] for t in sorted(seen)][-24:]
if not frames: log('nessun fotogramma nuovo e nessuno recente: resta quello che è pubblicato'); sys.exit(0)
try: frames += nowcast(frames)
except Exception as e: log('previsione non fatta', repr(e)[:200])
try: lightning(frames, (B['lon0'], B['lat0'], B['lon0'] + B['nx'] * B['dlon'], B['lat0'] - B['ny'] * B['dlat']))
except Exception as e: log('fulmini non aggiunti', repr(e)[:200])
keep = {f['f'] for f in frames} | {'v' + f['f'] for f in frames}
for p in glob.glob(os.path.join(LIVE, 'radar', '*.png')):
    if os.path.basename(p) not in keep: os.remove(p)
json.dump({'v': 3, 'rmax': RMAX, 'src': 'Radar-DPC, Dipartimento della Protezione Civile (CC BY-SA 4.0)', 'lev': LEV, 'col': ['#%02x%02x%02x' % c[:3] for c in COL], 'w': W, 'h': H, **lt_split(frames, LIVE), 'frames': frames}, open(meta_p, 'w'))
log('fotogrammi', len(frames))

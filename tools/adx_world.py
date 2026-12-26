"""Rain and clouds of the whole world for the map "Adesso" (outside the detailed box of tools/adx.py): the last 3 hours and the next 2 every 30 minutes, plus the newest moment, renewed every 10 minutes; 0.0625 degrees (7 km at the equator).
The newest moment is drawn as soon as rain (NOAA, about 17 minutes late), GOES (12) and Himawari (15) are there. The two Meteosat pictures take minutes to be drawn by their server: a process of its own (python tools/adx_world.py meteo OUTDIR)
keeps the latest ones, and they are carried to the moment wanted along the motion of the clouds.
Own workflow (adxw.yml) and own branch adxw.   python tools/adx_world.py OUTDIR      python tools/adx_world.py test
Cloud tops: Meteosat at 0 and 45.5 E (EUMETSAT, CC BY 4.0), GOES-19 and GOES-18 (NOAA, public domain), Himawari-9 (JMA, open copy of NOAA). Every point takes the satellite that sees it best.
Rain: the NOAA blended satellite estimate (2 km), weighing more where it is warm, with ours: the amount of the GFS model (NOAA) put under the highest clouds seen now.
In the Meteosat disc also H SAF H40B. National radars are laid over it by the app where we have them. Poles: the model alone.
Files:  W<time>.webp grey, rain on the scale of adx.enc, half size     C<time>.webp RGB quarter size, low, middle, high cloud: the world seen from far
        w<time>_<row><col>.webp, c<time>_<row><col>.webp: the same in full size, 6 rows x 8 columns, for the zoom      mot.png motion      index.json"""
import os, sys, io, re, glob, math, time, json, datetime as dt
import numpy as np
from PIL import Image
from scipy import ndimage
import adx, flow
from adx import merc, inv, log, get, UTC, D2R, enc
LA = 84.0; W = 5760; H = int(round(2 * float(merc(LA)) / 360 * W / 2)) * 2; STEP = dt.timedelta(minutes=30); PAST = 6
lon = -180 + (np.arange(W) + .5) * 360 / W; 
ALG = 3      # raise it when the drawing changes: the moments already drawn are then drawn again
RO, CO = 6, 8; H = H // 24 * 24; lat = inv(float(merc(LA)) - (np.arange(H) + .5) * 2 * float(merc(LA)) / H)
_IX = {}
def geos(name, lon0, sweep, x, y, h=35786023.0):
    """for every point of our grid the row and column of a geostationary picture (x, y: scan angles in radians, regular) and the cosine of the angle under the satellite"""
    if name not in _IX:
        import pyproj
        P = pyproj.Proj(proj='geos', h=h, lon_0=lon0, sweep=sweep, ellps='GRS80'); X, Y = np.meshgrid(lon, lat); d = (X - lon0 + 180) % 360 - 180; c = np.cos(Y * D2R) * np.cos(d * D2R); ok = c > .2; u, v = P(np.where(ok, X, lon0), np.where(ok, Y, 0)); j = (np.asarray(u) / h - x[0]) / (x[-1] - x[0]) * (len(x) - 1); i = (np.asarray(v) / h - y[0]) / (y[-1] - y[0]) * (len(y) - 1); _IX[name] = (np.where(ok, i, -9).astype(np.float32), np.where(ok, j, -9).astype(np.float32), np.where(ok, c, 0).astype(np.float32))
    return _IX[name]
def take(a, i, j, cval=np.nan): return ndimage.map_coordinates(a, [i, j], order=0, mode='constant', cval=cval)
def s3(b, p):
    raw = get(f'https://{b}.s3.amazonaws.com/?list-type=2&prefix={p}', 60) or b''; return re.findall(r'<Key>([^<]*)</Key>', raw.decode())
def goes(b, name, lon0, t):
    """cloud top height in km (0 clear, NaN unknown)"""
    import h5py
    k = s3(b, f'ABI-L2-ACHA2KMF/{t:%Y/%j/%H}/') or s3(b, f'ABI-L2-ACHAF/{t:%Y/%j/%H}/'); T = lambda q: dt.datetime.strptime(re.search(r'_s(\d{11})', q).group(1), '%Y%j%H%M').replace(tzinfo=UTC); k = [q for q in k if abs((T(q) - t).total_seconds()) <= 660]
    if not k: return None
    q = min(k, key=lambda q: abs((T(q) - t).total_seconds())); f = h5py.File(io.BytesIO(get(f'https://{b}.s3.amazonaws.com/{q}', 120)), 'r'); v = f['HT']; a = v[()]; z = a.astype(np.float32) * float(np.ravel(v.attrs.get('scale_factor', 1))[0]) + float(np.ravel(v.attrs.get('add_offset', 0))[0]); z = np.where(a == np.ravel(v.attrs['_FillValue'])[0], 0, z / 1000)
    ax = lambda n: f[n][()].astype(float) * float(np.ravel(f[n].attrs['scale_factor'])[0]) + float(np.ravel(f[n].attrs['add_offset'])[0]); i, j, c = geos(name, lon0, 'x', ax('x'), ax('y')); return take(z, i, j), c
def himawari(t, T2):
    """cloud top height from the 10.4 micron temperature: how much colder than the ground, 6.5 degrees per km"""
    import h5py, concurrent.futures as cf
    K = [k for k in s3('noaa-himawari9', f'AHI-L2-FLDK-ISatSS/{t:%Y/%m/%d}/{t:%H%M}/OR_HFD-020-B14') ] or [k for k in s3('noaa-himawari9', f'AHI-L2-FLDK-ISatSS/{t:%Y/%m/%d}/{t:%H%M}/') if '-M1C13-' in k]
    if not K: return None
    k4 = 2; full = np.full((5500 // k4, 5500 // k4), np.nan, np.float32); ax0 = None; one = lambda k: get(f'https://noaa-himawari9.s3.amazonaws.com/{k}', 90)
    for raw in cf.ThreadPoolExecutor(8).map(one, K):
        if not raw: continue
        f = h5py.File(io.BytesIO(raw), 'r'); v = f['Sectorized_CMI']; a = v[()]; q = a.astype(np.float32) * float(np.ravel(v.attrs.get('scale_factor', 1))[0]) + float(np.ravel(v.attrs.get('add_offset', 0))[0]); q[a == np.ravel(v.attrs.get('_FillValue', [-1]))[0]] = np.nan; q[(q < 160) | (q > 340)] = np.nan
        ax = lambda n: f[n][()].astype(float) * float(np.ravel(f[n].attrs.get('scale_factor', 1))[0]) + float(np.ravel(f[n].attrs.get('add_offset', 0))[0]); x, y = ax('x'), ax('y')
        if ax0 is None: log('Himawari: tessera', q.shape, 'x', x[:2], x[-1], 'y', y[0], y[-1], str(f['x'].attrs.get('units')), 'temperatura', np.nanpercentile(q, [1, 50, 99]).round(1) if np.isfinite(q).any() else None); ax0 = 1e-6 if abs(x).max() > 1 else 1.0
        x, y = x * ax0, y * ax0; d = 5.6e-5; j, i = np.round((x[::k4] + 2750 * d) / (d * k4)).astype(int), np.round((2750 * d - y[::k4]) / (d * k4)).astype(int); m = q[::k4, ::k4]; I, J = np.clip(i, 0, full.shape[0] - 1), np.clip(j, 0, full.shape[1] - 1); full[np.ix_(I, J)] = np.where(np.isfinite(m), m, full[np.ix_(I, J)])
    n = full.shape[0]; d = 5.6e-5 * k4; ii, jj, c = geos('him', 140.7, 'y', (np.arange(n) - (n - 1) / 2) * d, -(np.arange(n) - (n - 1) / 2) * d); B = take(full, ii, jj); z = np.clip((T2 + 273.15 - B - 6) / 6.5, 0, 17); return np.where(np.isfinite(B), np.where(z < .8, 0, z + .9), np.nan), c
def wms(layer, t, lo0, lo1, k=1):
    """a picture of EUMETView on our columns; the satellites do not see beyond 75 degrees, so nothing is asked there"""
    j0, j1 = np.searchsorted(lon, lo0), np.searchsorted(lon, lo1); I = np.nonzero(np.abs(lat) < 75)[0]; i0, i1 = I[0], I[-1] + 1; d = 2 * float(merc(LA)) / H * adx.R_E; top = float(merc(LA)) * adx.R_E
    raw = get(adx.EV + 'GetMap&crs=EPSG:3857&styles=&transparent=true&format=image/png&tiled=false&layers=%s&time=%s&width=%d&height=%d&bbox=%.1f,%.1f,%.1f,%.1f' % (layer, adx.iso(t), (j1 - j0) // k, (i1 - i0) // k, lo0 * adx.R_E, top - i1 * d, lo1 * adx.R_E, top - i0 * d), 120); time.sleep(2)
    if not raw or raw[:4] != b'\x89PNG': return None
    q = Image.open(io.BytesIO(raw)).convert('RGBA'); a = np.zeros((H, j1 - j0, 4), np.uint8); a[i0:i1] = np.array(q if k == 1 else q.resize((j1 - j0, i1 - i0), Image.NEAREST)); return a, j0, j1
def meteosat(layer, lon0, t):
    r = wms(layer, t, max(-75 + lon0, -180), 75 + lon0, 2)      # 0.125 degrees: the product itself is made on blocks of 3 x 3 pixels, about 9 km
    if r is None: return None
    a, j0, j1 = r; z = np.full((H, W), np.nan, np.float32); z[:, j0:j1] = adx.cth_km(a); d = (lon - lon0 + 180) % 360 - 180; c = np.cos(lat * D2R)[:, None] * np.cos(d * D2R)[None]; c = np.where(np.abs(d)[None] < 74, c, 0).astype(np.float32); return (z, c) if (z[c > .4] > 0).mean() > .02 else None
def gfs(now, t):
    """rain (mm/h), 2 m temperature (°C), three cloud layers (0-1) at 0.25 degrees on our grid"""
    import eccodes
    for bk in (4, 10):
        run = now - dt.timedelta(hours=bk); run = run.replace(hour=run.hour // 6 * 6, minute=0, second=0, microsecond=0)
        while run > t - dt.timedelta(hours=1): run -= dt.timedelta(hours=6)
        h = int((t - run).total_seconds() // 3600); raw = get('https://nomads.ncep.noaa.gov/cgi-bin/filter_gfs_0p25.pl?dir=%2Fgfs.' + f'{run:%Y%m%d}%2F{run:%H}%2Fatmos&file=gfs.t{run:%H}z.pgrb2.0p25.f{h:03d}&var_TMP=on&var_PRATE=on&var_LCDC=on&var_MCDC=on&var_HCDC=on&lev_2_m_above_ground=on&lev_surface=on&lev_low_cloud_layer=on&lev_middle_cloud_layer=on&lev_high_cloud_layer=on', 180)
        if not raw or raw[:4] != b'GRIB': continue
        p = f'/tmp/adxg_{os.getpid()}.grb'; open(p, 'wb').write(raw); o = {}
        with open(p, 'rb') as fh:
            while True:
                g = eccodes.codes_grib_new_from_file(fh)
                if g is None: break
                s = eccodes.codes_get(g, 'shortName'); k = {'2t': 't', 'prate': 'r', 'lcc': 'l', 'mcc': 'm', 'hcc': 'h'}.get(s)
                if k and k not in o and (eccodes.codes_get(g, 'stepType') == 'instant'): a = np.roll(eccodes.codes_get_values(g).reshape(721, 1440).astype(np.float32), 720, 1); o[k] = a
                eccodes.codes_release(g)
        os.remove(p)
        if all(k in o for k in 'trlmh'): return np.stack([o['r'] * 3600, o['t'] - 273.15, o['l'] / 100, o['m'] / 100, o['h'] / 100]).astype(np.float16)
    return None
_GI = []
def ongrid(a):
    """a GFS field (721 x 1440, north at the top, from -180) on our grid"""
    if not _GI: _GI.append(np.meshgrid(((90 - lat) * 4).astype(np.float32), ((lon + 180) * 4).astype(np.float32), indexing='ij'))
    return ndimage.map_coordinates(a, _GI[0], order=1, mode='grid-wrap')
def wide(x, s):
    """a wide blur, on a grid four times coarser (the same result, much quicker)"""
    q = x[:, :].reshape(H // 2 // 2, 4, W // 4, 4).mean((1, 3)) if H % 4 == 0 else x[:H // 4 * 4].reshape(H // 4, 4, W // 4, 4).mean((1, 3)); return adx.grow(ndimage.gaussian_filter(q, s / 4, mode=('nearest', 'wrap')), H, W)
RRB = 'noaa-enterprise-rainrate-pds'
MET = {'fes': ('msg_fes:cth', 0), 'iodc': ('msg_iodc:cth', 45.5)}
def met_file(out, n, t): return f'{out}/met/{n}{t:%Y%m%d%H%M}.npz'
def meteo(out):
    """the latest picture of the two Meteosat satellites (every 15 minutes, there after about 14), one at a time from each, kept for an hour"""
    import concurrent.futures as cf; os.makedirs(f'{out}/met', exist_ok=True); now = dt.datetime.now(UTC); t = now - dt.timedelta(minutes=14); t = t.replace(minute=t.minute // 15 * 15, second=0, microsecond=0)
    def one(n):
        if os.path.exists(met_file(out, n, t)): return False
        T0 = time.time(); r = meteosat(*MET[n], t); log('Meteosat', n, f'{t:%H:%M}', 'sì' if r is not None else 'no', round(time.time() - T0), 's')
        if r is None: return False
        p = met_file(out, n, t); np.savez_compressed(p[:-4] + '_.npz', z=np.where(np.isfinite(r[0]), np.round(np.nan_to_num(r[0]) * 14), 255).astype(np.uint8)[::2, ::2]); os.replace(p[:-4] + '_.npz', p); return True
    k = any(list(cf.ThreadPoolExecutor(2).map(one, MET)))
    for f in glob.glob(f'{out}/met/*.npz'):
        if time.time() - os.path.getmtime(f) > 4500: os.remove(f)
    return k
def met_at(out, n, t):
    """the Meteosat picture nearest to a time, carried there along the last motion of the clouds"""
    L = []
    for f in glob.glob(f'{out}/met/{n}2*.npz'):
        if f.endswith('_.npz'): continue
        x = dt.datetime.strptime(os.path.basename(f)[len(n):-4], '%Y%m%d%H%M').replace(tzinfo=UTC); m = (t - x).total_seconds() / 60
        if -16 <= m <= 50: L.append((abs(m) + (3 if m < 0 else 0), m, f))
    if not L: return None
    _, m, f = min(L); z = np.load(f)['z']; z = np.repeat(np.repeat(z, 2, 0), 2, 1)[:H, :W]; a = np.where(z == 255, np.nan, z.astype(np.float32) / 14); p = f'{out}/moto.npz'
    if abs(m) > 3 and os.path.exists(p):
        q = np.load(p); U, V = 4 * adx.grow(q['u'], H, W), 4 * adx.grow(q['v'], H, W); ok = np.isfinite(a); w = flow.carry(ok.astype(np.float32), U, V, m); a = np.where(w > .5, flow.carry(np.nan_to_num(a), U, V, m), np.nan)
    lon0 = MET[n][1]; d = (lon - lon0 + 180) % 360 - 180; c = np.cos(lat * D2R)[:, None] * np.cos(d * D2R)[None]; log('Meteosat', n, 'di', round(m), 'minuti prima'); return a, np.where(np.abs(d)[None] < 74, c, 0).astype(np.float32)
def ready(t):
    """rain, GOES and Himawari of this moment are all published"""
    try: return any(f'_s{t:%Y%m%d%H%M}' in k and 'GLB-5' in k for k in s3(RRB, f'BLEND/RainRate-Blend-INST/{t:%Y/%m/%d/%H}/')) and len(s3('noaa-himawari9', f'AHI-L2-FLDK-ISatSS/{t:%Y/%m/%d}/{t:%H%M}/OR_HFD-020-B14')) >= 80 and all(any(f'_s{t:%Y%j%H%M}'[:-1] in k for k in s3(b, f'ABI-L2-ACHA2KMF/{t:%Y/%j/%H}/') or s3(b, f'ABI-L2-ACHAF/{t:%Y/%j/%H}/')) for b in ('noaa-goes19', 'noaa-goes18'))
    except Exception as e: log('pronti?', repr(e)[:90]); return False
def noaa(t):
    """rain rate of the NOAA blended satellites (GOES-19 and -18, Himawari-9, Meteosat; 2 km, every 10 minutes, 60 S - 70 N, public domain), averaged on our grid; NaN where there is none"""
    import h5py
    K = [k for h in sorted({(t - dt.timedelta(minutes=m)).replace(minute=0) for m in (0, 20)}) for k in s3(RRB, f'BLEND/RainRate-Blend-INST/{h:%Y/%m/%d/%H}/') if 'GLB-5' in k]; T = lambda k: dt.datetime.strptime(re.search(r'_s(\d{12})', k).group(1), '%Y%m%d%H%M').replace(tzinfo=UTC); K = [k for k in K if abs((T(k) - t).total_seconds()) <= 1200]
    if not K: return None
    f = h5py.File(io.BytesIO(get(f'https://{RRB}.s3.amazonaws.com/' + min(K, key=lambda k: abs((T(k) - t).total_seconds() + 300)), 120)), 'r'); v = f['RRQPE'][()]; ok = (v >= 0).astype(np.float32); m = ndimage.uniform_filter(ok, 3); b = np.where(m > .3, ndimage.uniform_filter(np.where(v >= 0, v * np.float32(.1), 0), 3) / np.maximum(m, .01), np.nan)
    i = np.round((70 - lat) / .02).astype(int); j = np.clip(np.round((lon + 180) / .02).astype(int), 0, v.shape[1] - 1); o = np.full((H, W), np.nan, np.float32); q = (i >= 0) & (i < v.shape[0]); o[q] = b[i[q]][:, j]; return o
# The tropics (all of it up to 21 degrees, nothing from 27): there only the satellite says where it rains now. Against 24,900 airport readings of ten days (26 Dec 2026): with the model mixed in, the map had rain on 12 % of the points
# (18 % near the equator) where it was seen on 5.5 % (6.6 %) and a quarter of it was true; the satellite alone 5 %, 43 % true, better score (0.26 against 0.21; equator 0.31 against 0.21). Beyond the tropics the model helps instead (0.59-0.60 with it, 0.50 without)
TROP = np.clip((27 - np.abs(lat)) / 6, 0, 1).astype(np.float32)[:, None]
def rain(A, Z, eye, h40=None, T2=None, B=None):
    """A model rain, Z cloud top km (NaN not seen), eye 0-1 how well the satellites see. The rain of the model in an area of about 250 km is shared among its clouds by their height"""
    z = np.nan_to_num(Z); q = 250 / 111 * W / 360; g = lambda x, s: ndimage.gaussian_filter(x, s, mode=('nearest', 'wrap')); trop = np.clip((35 - np.abs(lat)) / 12, 0, 1)[:, None]; core = np.clip((z - wide(z, 14)) / 3 + .5, .15, 1.6)      # the tops higher than those around them are the cores of the storms
    cold = np.clip((z - 2) / 9, 0, 1) ** 1.6 * (1 - trop + trop * core); m = wide(cold, q / 2); a = wide(A, q / 2); r = a * np.minimum(cold / (m + .04), 5); r = .6 * r + .4 * np.where(z > .5, A, .25 * A)
    if h40 is not None: k, w = h40; w = w * (.45 + .3 * trop); r = np.where(w > 0, r * (1 - w) + w * np.minimum(k, 1.2 + 4 * wide(ndimage.maximum_filter(A, 17), 6) + 8 * trop), r)
    # the NOAA estimate at 2 km: against the radars of North America (25 Dec 2026, four pictures) 70 % of it with 30 % of ours lowers the error by a fifth above 8 °C and brings the amount from 1.9 to 1.2 times the
    # measured one; between 1.5 and 8 °C half and half is already enough; with snow it is worse than ours and stays out
    if B is not None and T2 is not None: w = np.interp(T2, [1.5, 5, 10], [0, .35, .7]).astype(np.float32) * np.isfinite(B); w = w if h40 is None else w * (1 - .4 * np.clip(h40[1], 0, 1)); r = np.where(w > 0, (1 - w) * r + w * np.nan_to_num(B), r)
    if T2 is not None: r = np.where(T2 < 1.5, np.maximum(r, .85 * A), r)      # snow falls from low clouds too
    r = eye * r + (1 - eye) * A
    if B is not None: w = TROP * np.isfinite(B); w = w if T2 is None else w * (T2 >= 1.5); r = (1 - w) * r + w * np.nan_to_num(B)
    else: r = r * (1 - TROP * (A < 1))      # no satellite rain: of the model only the stronger showers
    # the faint edges: against 4,750 airports (26 Dec 2026, 22:30) the map gave rain on 11 % of the points outside Europe where it was seen on 6.6 %; without what is under about 0.15 mm/h it is 7 %, and more of it is true (43 % against 34 %). Not with snow, often that light
    r = g(r, .7); e = np.clip((r - .08) / .1, 0, 1); r = r * (e if T2 is None else np.where(T2 < 1.5, 1, e)); return np.where(r < .05, 0, r)
def slot(t, at, cache, stay):
    """cloud top and how well it is seen at a time, from all the satellites; kept in the cache"""
    p = f'{cache}/z{t:%Y%m%d%H%M}.npz'; T0 = time.time(); tm = ongrid(at(t)[1]); num = np.zeros((H, W), np.float32); den = num.copy(); eye = num.copy(); seen = []
    def one(L):
        o = []
        for n, fn in L:
            t1 = time.time()
            try: r = fn()
            except Exception as e: r = None; log('mondo', n, repr(e)[:160])
            log('mondo', n, 'sì' if r is not None else 'no', round(time.time() - t1), 's'); o.append((n, r))
        return o
    import concurrent.futures as cf      # three sources at the same time, one picture at a time from each
    J = [[('Meteosat 0', lambda: met_at(os.path.dirname(cache), 'fes', t)), ('Meteosat 45', lambda: met_at(os.path.dirname(cache), 'iodc', t))], [('GOES-19', lambda: goes('noaa-goes19', 'g19', -75.2, t)), ('GOES-18', lambda: goes('noaa-goes18', 'g18', -137.0, t))], [('Himawari-9', lambda: himawari(t, tm))]]
    for n, r in [q for o in cf.ThreadPoolExecutor(3).map(one, J) for q in o]:
        if r is None: continue
        z, c = r; seen.append(n); w = np.where(np.isfinite(z), np.clip((c - .25) / .2, 0, 1) * c ** 6 + 1e-9 * (c > .25), 0).astype(np.float32); num += np.nan_to_num(z) * w; den += w; eye = np.maximum(eye, np.where(np.isfinite(z), np.clip((c - .28) / .12, 0, 1), 0))
    log('mondo', f'{t:%d %H:%M}', seen, round(time.time() - T0), 's')
    if len(seen) < (3 if stay else 1): return False
    np.savez_compressed(p, z=np.round(np.where(den > 0, num / np.maximum(den, 1e-12), 0) * 14).astype(np.uint8), e=np.round(eye * 100).astype(np.uint8)); return True
def wet(t, cache):
    """the satellite rain of the moment: NOAA (2 km) and, in the Meteosat disc, H SAF H40B"""
    try:
        q = noaa(t); log('mondo pioggia NOAA', f'{t:%H:%M}', 'sì' if q is not None else 'no')
        if q is not None: np.savez_compressed(f'{cache}/b{t:%Y%m%d%H%M}.npz', v=enc(q), m=np.packbits(np.isfinite(q)))
    except Exception as e: log('mondo pioggia NOAA', repr(e)[:120])
def h40(t, cache):
    # half an hour late: the latest of the three moments before
    for k in (0, 10, 20, 30):
        x = t - dt.timedelta(minutes=k)
        if (dt.datetime.now(UTC) - x).total_seconds() < 1500: continue
        r = wms('mtg_fd:h40b', x, -75, 75, 2)
        if r is not None and (r[0][..., 3] > 120).any(): k_ = np.zeros((H, W), np.uint8); k_[:, r[1]:r[2]] = adx.h40_classes(r[0]); np.savez_compressed(f'{cache}/y{t:%Y%m%d%H%M}.npz', v=k_); return
def fronts(out, now, base):
    """fronts.json: the fronts of every hour from 4 before to 3 after (tools/fronti.py), each hour from the newest run of the model that has it"""
    import fronti
    p = f'{out}/fronts.json'
    try: old = json.load(open(p))
    except Exception: old = {}
    F = old.get('h', {}) if old.get('v') == 1 else {}; N = {}; run0 = now - dt.timedelta(hours=4, minutes=20); run0 = run0.replace(hour=run0.hour // 6 * 6, minute=0, second=0, microsecond=0); b = base.replace(minute=0); done = 0
    for k in sorted(range(-4, 4), key=abs):
        h = b + dt.timedelta(hours=k); key = str(int(h.timestamp())); run = run0
        while run > h: run -= dt.timedelta(hours=6)
        tag = f'{run:%d%H}'
        if key in F and (F[key]['r'] == tag or k < 0 or done >= 3): N[key] = F[key]; continue
        if done >= 3: continue
        done += 1; q = fronti.make(get, run, int((h - run).total_seconds() // 3600))
        if q is not None: N[key] = {'r': tag, 'f': q}
        elif key in F: N[key] = F[key]
    json.dump({'v': 1, 'h': N}, open(p + '_', 'w'), separators=(',', ':')); os.replace(p + '_', p); log('mondo: fronti', len(N), 'ore,', {k: sum(x['k'] == k for x in N[max(N)]['f']) for k in 'cwo'} if N else None)
def main(out):
    now = dt.datetime.now(UTC); T0 = time.time(); cache = os.path.join(out, f'src{int(LA)}'); os.makedirs(cache, exist_ok=True); TEN = dt.timedelta(minutes=10); base = now - dt.timedelta(minutes=13); base = base.replace(minute=base.minute // 10 * 10, second=0, microsecond=0); done = lambda t: os.path.exists(f'{cache}/z{t:%Y%m%d%H%M}.npz')
    # the newest moment with everything published; after 28 minutes it is taken with what there is
    for k in range(4):
        t = base - TEN * k
        if done(t) or now - t > dt.timedelta(minutes=28) or ready(t): base = t; break
    half = base.replace(minute=base.minute // 30 * 30); WANT = [base] + [q for q in (half - STEP * k for k in range(PAST + 1)) if q != base and base - q <= dt.timedelta(hours=3, minutes=5)]
    G = {}
    for k in range(-4, 5):
        h = base.replace(minute=0) + dt.timedelta(hours=k); p = f'{cache}/g{h:%Y%m%d%H}.npz'
        if not os.path.exists(p):
            v = gfs(now, h)
            if v is not None: np.savez_compressed(p, v=v)
        if os.path.exists(p): G[h] = np.load(p)['v'].astype(np.float32)
    if len(G) < 4: log('mondo: modello non disponibile'); return False
    def at(t):
        a = t.replace(minute=0); b = a + dt.timedelta(hours=1); f = t.minute / 60; x, y = G.get(a), G.get(b); x = y if x is None else x; y = x if y is None else y; return (1 - f) * x + f * y
    try: fronts(out, now, base)
    except Exception as e: log('fronti', repr(e)[:160])
    has = lambda t: os.path.exists(f'{cache}/z{t:%Y%m%d%H%M}.npz'); new = 0
    import concurrent.futures as cf
    for n, t in enumerate(WANT):       # the newest first; then one moment of the past a round, where it is missing
        if has(t) or new > 1: continue
        with cf.ThreadPoolExecutor(3) as ex: a = ex.submit(slot, t, at, cache, n == 0); ex.submit(wet, t, cache); ex.submit(h40, t, cache)
        if a.result(): new += 1
        elif n == 0: log('mondo: il momento nuovo non è completo'); break
    for f in glob.glob(f'{cache}/[gzyb]*.npz'):
        n = os.path.basename(f)[1:-4]
        if now - dt.datetime.strptime(n, '%Y%m%d%H' if len(n) == 10 else '%Y%m%d%H%M').replace(tzinfo=UTC) > dt.timedelta(hours=5): os.remove(f)
    if not new and os.path.exists(f'{out}/index.json') and (lambda q: q.get('h') == H and q.get('alg') == ALG)(json.load(open(f'{out}/index.json'))): log('mondo: niente di nuovo'); return False
    T = sorted(t for t in WANT if has(t))
    if not T: log('mondo: nessun satellite'); return False
    def Z(t): q = np.load(f'{cache}/z{t:%Y%m%d%H%M}.npz'); return q['z'].astype(np.float32) / 14, q['e'].astype(np.float32) / 100
    c0 = np.cos(lat * D2R)[:, None] * np.cos(lon * D2R)[None]; wm = np.clip((c0 - .3) / .15, 0, 1).astype(np.float32); LUT = np.concatenate([[0], adx.HVAL]).astype(np.float32)
    def hk(t): p = f'{cache}/y{t:%Y%m%d%H%M}.npz'; return (ndimage.gaussian_filter(LUT[np.load(p)['v']], .8), wm) if os.path.exists(p) else None
    def nb(t):
        p = f'{cache}/b{t:%Y%m%d%H%M}.npz'
        if not os.path.exists(p): return None
        q = np.load(p); return np.where(np.unpackbits(q['m'])[:H * W].reshape(H, W) > 0, adx.dec(q['v']), np.nan)
    b = T[-1]; zb, eb = Z(b); sm = lambda z: np.pad(z[:H // 4 * 4].reshape(H // 4, 4, W // 4, 4).mean((1, 3)), ((0, 0), (72, 72)), mode='wrap'); PF = {}
    def pair(x, y):
        """motion of the clouds between two pictures, in pixels of a quarter of a degree a minute"""
        if (x, y) not in PF: PF[x, y] = tuple(q[:, 72:-72] for q in flow.flow(sm(Z(x)[0]), sm(Z(y)[0]), (y - x).total_seconds() / 60, 11, ss=8, edge=True))
        return PF[x, y]
    # the last half hour or so, and with less weight the one before
    L = [t for t in T[-3:] if b - t <= dt.timedelta(minutes=61)]; u4, v4 = flow.mean([pair(x, y) for x, y in zip(L, L[1:])]) if len(L) > 1 else (np.zeros((H // 4, W // 4), np.float32),) * 2; eq = np.abs(lat[::4][:H // 4]) < 10; log('mondo: moto delle nubi da', len(L), 'immagini; vicino all\'equatore verso est, km/h:', round(float(u4[eq].mean()) * 60 * 27.8, 1))
    def mpic(f, u, v): Image.fromarray(np.clip(np.round(np.stack([128 + u[::4, ::4] * 4 * 60 / W * 12500, 128 + v[::4, ::4] * 4 * 60 / H * 6000, 0 * u[::4, ::4]], -1)), 0, 255).astype(np.uint8)).save(f'{out}/{f}', optimize=True)
    mpic('Mf.png', u4, v4)
    MN = {}
    for x, y in zip(T, T[1:]):
        f = MN[x] = f'M{x:%Y%m%d%H%M}{y:%H%M}.png'
        if not os.path.exists(f'{out}/{f}'): mpic(f, *pair(x, y))
    np.savez_compressed(f'{out}/moto_.npz', u=u4, v=v4); os.replace(f'{out}/moto_.npz', f'{out}/moto.npz')
    U, V = 4 * adx.grow(u4, H, W), 4 * adx.grow(v4, H, W); names = []; pd = lambda F: np.pad(F, ((0, 0), (90, 90)), mode='wrap'); PU, PV = pd(U), pd(V); roll = lambda F, m: flow.carry(pd(F), PU, PV, m)[:, 90:-90]
    Image.fromarray(np.clip(np.round(np.stack([128 + u4[::4, ::4] * 4 * 60 / W * 25000, 128 + v4[::4, ::4] * 4 * 60 / H * 12000, 0 * u4[::4, ::4]], -1)), 0, 255).astype(np.uint8)).save(f'{out}/mot.png')
    def put(t, R, z, e, M, fc):
        up = lambda a, b_: np.clip((z - a) / (b_ - a), 0, 1); o2, o6 = up(2, 3), up(6, 7); any_ = up(.1, .7); L = [ongrid(M[k]) for k in (2, 3, 4)]; C = np.stack([np.maximum(any_ * (1 - o2), L[0] * np.maximum(o2, .8 * (z < .1))), np.maximum(o2 * (1 - o6), L[1] * o6), o6], -1); C = e[..., None] * C + (1 - e[..., None]) * np.stack(L, -1); C = np.round(np.clip(C, 0, 1) * 255).astype(np.uint8)
        n = f'{t:%Y%m%d%H%M}'; E = enc(R); E = np.where(E > 4, np.round((E - 4) / 5.) * 5 + 4, E).astype(np.uint8); save = lambda a, f, **k: Image.fromarray(a).save(f'{out}/{f}.webp', method=5, **k); half = np.zeros((H // 2, W // 2), np.uint8); half[:] = adx.small2(E); save(half, 'W' + n, lossless=True, quality=50); save(np.stack([adx.shrink(C[..., i].astype(np.float32), 4) for i in range(3)], -1).astype(np.uint8), 'C' + n, quality=70)
        for i in range(RO):
            for j in range(CO): q = np.s_[i * H // RO:(i + 1) * H // RO, j * W // CO:(j + 1) * W // CO]; save(E[q], f'w{n}_{i}{j}', lossless=True, quality=50); save(C[q], f'c{n}_{i}{j}', quality=40)
        names.append({'t': int(t.timestamp() * 1000), 'n': n, **({'fc': 1} if fc else {})})
    old = set()
    try: q_ = json.load(open(f'{out}/index.json')); old = {q['n'] for q in q_['frames'] if not q.get('fc')} if q_.get('h') == H and q_.get('alg') == ALG else set()
    except Exception: pass
    jobs = []
    for t in T:
        if t != b and f'{t:%Y%m%d%H%M}' in old: names.append({'t': int(t.timestamp() * 1000), 'n': f'{t:%Y%m%d%H%M}'}); continue      # a moment already drawn does not change
        z, e = (zb, eb) if t == b else Z(t); M = at(t); A = ongrid(M[0]); T2 = ongrid(M[1]); R = rain(A, z, e, hk(t), T2, nb(t))
        if t == b: RB = R
        jobs.append((t, R, z, e, M, 0))
    until = now + dt.timedelta(hours=2, minutes=5); k = 1
    while b + STEP * k <= until + STEP: t = b + STEP * k; m = 30 * k; M = at(t); w = min(.15 * k, .75); jobs.append((t, w, m, None, M, 1)); k += 1
    def draw(q):
        t, R, z, e, M, fc = q
        if fc: w, m = R * (1 - TROP), z; zz = roll(zb, m); put(t, (1 - w) * roll(RB, m) + w * rain(ongrid(M[0]), zz, eb, None, ongrid(M[1])), zz, eb, M, 1)
        else: put(t, R, z, e, M, 0)
    ongrid(at(b)[0]); log('mondo: preparato in', round(time.time() - T0), 's'); list(cf.ThreadPoolExecutor(3).map(draw, jobs)); names.sort(key=lambda q: q['t'])
    keep = {q['n'] for q in names}; mk = {f'{x:%Y%m%d%H%M}': f for x, f in MN.items()}
    for q in names: q['m'] = mk.get(q['n'], 'Mf.png')
    used = {q['m'] for q in names}
    for f in glob.glob(f'{out}/*.webp') + glob.glob(f'{out}/M2*.png'):
        if (os.path.basename(f) not in used) if f.endswith('.png') else (re.search(r'(\d{12})', os.path.basename(f)).group(1) not in keep): os.remove(f)
    json.dump({'v': 2, 'alg': ALG, 'made': int(time.time() * 1000), 'lat': LA, 'w': W, 'h': H, 'ro': RO, 'co': CO, 'last': int(b.timestamp() * 1000), 'frames': names}, open(f'{out}/index.json', 'w'), separators=(',', ':'))
    log('mondo:', len(names), 'momenti,', round(sum(os.path.getsize(f) for f in glob.glob(f'{out}/*.webp')) / 1e6, 1), 'MB,', round(time.time() - T0), 's'); return True
def test():
    ok = []; c = lambda t, x: (ok.append(bool(x)), print('ok ' if x else 'NO ', t)); c(f'grid {W}x{H}', abs(lat[0] - LA) < .1 and abs(lat[-1] + LA) < .1)
    A = np.zeros((H, W), np.float32); i, j = H // 2, W // 2; A[i - 8:i + 8, j - 8:j + 8] = 2; Z = np.zeros((H, W), np.float32); Z[i - 10:i + 10, j + 2:j + 12] = 11; R = rain(A, Z, np.ones((H, W), np.float32)); c('rain goes under the high cloud', R[i, j + 7] > 1 and R[i, j - 6] < .8); c('where no satellite sees, the model', abs(rain(A, Z, np.zeros((H, W), np.float32))[i, j] - 2) < .2)
    x = np.linspace(-.1518, .1518, 1086); i_, j_, k = geos('t', -75.2, 'x', x, -x); y, z = np.argmin(abs(lat)), np.argmin(abs(lon + 75.2)); c('geostationary grid centred', abs(i_[y, z] - 542.5) < 3 and abs(j_[y, z] - 542.5) < 3 and i_[np.argmin(abs(lat - 40)), z] < 300); print(sum(ok), 'su', len(ok)); return all(ok)
if __name__ == '__main__': sys.exit((0 if test() else 1) if sys.argv[1] == 'test' else (0 if meteo(sys.argv[2]) else 3) if sys.argv[1] == 'meteo' else (0 if main(sys.argv[1]) else 3))

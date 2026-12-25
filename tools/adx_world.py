"""Rain and clouds of the whole world for the map "Adesso" (outside the detailed box of tools/adx.py): the last 3 hours and the next 2, every 30 minutes, 0.125 degrees.
Cloud tops: Meteosat at 0 and 45.5 E (EUMETSAT, CC BY 4.0), GOES-19 and GOES-18 (NOAA, public domain), Himawari-9 (JMA, open copy of NOAA). Every point takes the satellite that sees it best.
Rain: no free real-time measure exists for the whole world. The amount comes from the GFS model (NOAA), the place from the clouds seen now: the rain of an area is put under its highest clouds.
In the Meteosat disc also H SAF H40B. National radars are laid over it by the app where we have them. Poles: the model alone.
Files:  W<time>.png grey, rain on the scale of adx.enc      C<time>.png RGB half size, low, middle, high cloud"""
import os, sys, io, re, glob, math, time, json, datetime as dt
import numpy as np
from PIL import Image
from scipy import ndimage
import adx
from adx import merc, inv, log, get, UTC, D2R, enc
LA = 72.0; W = 2880; H = int(round(2 * float(merc(LA)) / 360 * W / 2)) * 2; STEP = dt.timedelta(minutes=30); PAST = 6
lon = -180 + (np.arange(W) + .5) * 360 / W; lat = inv(float(merc(LA)) - (np.arange(H) + .5) * 2 * float(merc(LA)) / H)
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
    k = [k for h in (t, ) for k in s3(b, f'ABI-L2-ACHAF/{h:%Y/%j/%H}/')]; T = lambda q: dt.datetime.strptime(re.search(r'_s(\d{11})', q).group(1), '%Y%j%H%M').replace(tzinfo=UTC); k = [q for q in k if abs((T(q) - t).total_seconds()) <= 660]
    if not k: return None
    q = min(k, key=lambda q: abs((T(q) - t).total_seconds())); f = h5py.File(io.BytesIO(get(f'https://{b}.s3.amazonaws.com/{q}', 120)), 'r'); v = f['HT']; a = v[()]; z = a.astype(np.float32) * float(np.ravel(v.attrs.get('scale_factor', 1))[0]) + float(np.ravel(v.attrs.get('add_offset', 0))[0]); z = np.where(a == np.ravel(v.attrs['_FillValue'])[0], 0, z / 1000)
    ax = lambda n: f[n][()].astype(float) * float(np.ravel(f[n].attrs['scale_factor'])[0]) + float(np.ravel(f[n].attrs['add_offset'])[0]); i, j, c = geos(name, lon0, 'x', ax('x'), ax('y')); return take(z, i, j), c
def himawari(t, T2):
    """cloud top height from the 10.4 micron temperature: how much colder than the ground, 6.5 degrees per km"""
    import h5py, concurrent.futures as cf
    K = [k for k in s3('noaa-himawari9', f'AHI-L2-FLDK-ISatSS/{t:%Y/%m/%d}/{t:%H%M}/OR_HFD-020-B14') ] or [k for k in s3('noaa-himawari9', f'AHI-L2-FLDK-ISatSS/{t:%Y/%m/%d}/{t:%H%M}/') if '-M1C13-' in k]
    if not K: return None
    k4 = 4; full = np.full((5500 // k4, 5500 // k4), np.nan, np.float32); ax0 = None; one = lambda k: get(f'https://noaa-himawari9.s3.amazonaws.com/{k}', 90)
    for raw in cf.ThreadPoolExecutor(8).map(one, K):
        if not raw: continue
        f = h5py.File(io.BytesIO(raw), 'r'); v = f['Sectorized_CMI']; a = v[()]; q = a.astype(np.float32) * float(np.ravel(v.attrs.get('scale_factor', 1))[0]) + float(np.ravel(v.attrs.get('add_offset', 0))[0]); q[a == np.ravel(v.attrs.get('_FillValue', [-1]))[0]] = np.nan; q[(q < 160) | (q > 340)] = np.nan
        ax = lambda n: f[n][()].astype(float) * float(np.ravel(f[n].attrs.get('scale_factor', 1))[0]) + float(np.ravel(f[n].attrs.get('add_offset', 0))[0]); x, y = ax('x'), ax('y')
        if ax0 is None: log('Himawari: tessera', q.shape, 'x', x[:2], x[-1], 'y', y[0], y[-1], str(f['x'].attrs.get('units')), 'temperatura', np.nanpercentile(q, [1, 50, 99]).round(1) if np.isfinite(q).any() else None); ax0 = 1e-6 if abs(x).max() > 1 else 1.0
        x, y = x * ax0, y * ax0; d = 5.6e-5; j, i = np.round((x[::k4] + 2750 * d) / (d * k4)).astype(int), np.round((2750 * d - y[::k4]) / (d * k4)).astype(int); m = q[::k4, ::k4]; I, J = np.clip(i, 0, full.shape[0] - 1), np.clip(j, 0, full.shape[1] - 1); full[np.ix_(I, J)] = np.where(np.isfinite(m), m, full[np.ix_(I, J)])
    n = full.shape[0]; d = 5.6e-5 * k4; ii, jj, c = geos('him', 140.7, 'y', (np.arange(n) - (n - 1) / 2) * d, -(np.arange(n) - (n - 1) / 2) * d); B = take(full, ii, jj); z = np.clip((T2 + 273.15 - B - 6) / 6.5, 0, 17); return np.where(np.isfinite(B), np.where(z < .8, 0, z + .9), np.nan), c
def wms(layer, t, lo0, lo1):
    j0, j1 = np.searchsorted(lon, lo0), np.searchsorted(lon, lo1); M = float(merc(LA)) * adx.R_E
    raw = get(adx.EV + 'GetMap&crs=EPSG:3857&styles=&transparent=true&format=image/png&tiled=false&layers=%s&time=%s&width=%d&height=%d&bbox=%.1f,%.1f,%.1f,%.1f' % (layer, adx.iso(t), j1 - j0, H, lo0 * adx.R_E, -M, lo1 * adx.R_E, M), 120); time.sleep(2)
    if not raw or raw[:4] != b'\x89PNG': return None
    return np.array(Image.open(io.BytesIO(raw)).convert('RGBA')), j0, j1
def meteosat(layer, lon0, t):
    r = wms(layer, t, max(-75 + lon0, -180), 75 + lon0)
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
                if k and k not in o and (eccodes.codes_get(g, 'stepType') == 'instant'): a = np.roll(eccodes.codes_get_values(g).reshape(721, 1440).astype(np.float32), 720, 1); o[k] = ndimage.map_coordinates(a, np.meshgrid((90 - lat) * 4, (lon + 180) * 4, indexing='ij'), order=1, mode='grid-wrap')
                eccodes.codes_release(g)
        os.remove(p)
        if all(k in o for k in 'trlmh'): return np.stack([o['r'] * 3600, o['t'] - 273.15, o['l'] / 100, o['m'] / 100, o['h'] / 100]).astype(np.float16)
    return None
def rain(A, Z, eye, h40=None, T2=None):
    """A model rain, Z cloud top km (NaN not seen), eye 0-1 how well the satellites see. The rain of the model in an area of about 250 km is shared among its clouds by their height"""
    z = np.nan_to_num(Z); q = 250 / 111 * W / 360; g = lambda x, s: ndimage.gaussian_filter(x, s, mode=('nearest', 'wrap')); cold = np.clip((z - 2) / 9, 0, 1) ** 1.6; m = g(cold, q / 2); a = g(A, q / 2); r = a * np.minimum(cold / (m + .04), 5); r = .6 * r + .4 * np.where(z > .5, A, .25 * A)
    if h40 is not None: k, w = h40; r = np.where(w > 0, r * (1 - .5 * w) + .5 * w * np.minimum(k, 1.2 + 4 * g(ndimage.maximum_filter(A, 9), 3) + 6 * (np.abs(lat)[:, None] < 28)), r)
    if T2 is not None: r = np.where(T2 < 1.5, np.maximum(r, .85 * A), r)      # snow falls from low clouds too
    r = eye * r + (1 - eye) * A; r = g(r, .7); return np.where(r < .05, 0, r)
def main(out, cache, now, T0, until, budget=420):
    ld = lambda p: np.load(p)['v'].astype(np.float32); base = now.replace(minute=now.minute // 30 * 30, second=0, microsecond=0)
    if now - base < dt.timedelta(minutes=17): base -= STEP
    hrs = [base.replace(minute=0) + dt.timedelta(hours=k) for k in range(-4, 5)]; G = {}
    for h in hrs:
        p = f'{cache}/g{h:%Y%m%d%H}.npz'
        if not os.path.exists(p):
            v = gfs(now, h)
            if v is not None: np.savez_compressed(p, v=v)
        if os.path.exists(p): G[h] = ld(p)
    if len(G) < 4: log('mondo: modello non disponibile'); return None
    def at(t):
        a = t.replace(minute=0); b = a + dt.timedelta(hours=1); f = t.minute / 60; x, y = G.get(a), G.get(b); x = y if x is None else x; y = x if y is None else y; return (1 - f) * x + f * y
    TT = [base - STEP * k for k in range(PAST + 1)]; Z = {}; K = {}
    for t in TT:       # newest first: what does not fit in the time comes at the next round
        p = f'{cache}/z{t:%Y%m%d%H%M}.npz'
        if not os.path.exists(p):
            if time.time() - T0 > budget: continue
            S = []; tm = at(t)[1]
            for n, fn in (('Meteosat 0', lambda: meteosat('msg_fes:cth', 0, t)), ('Meteosat 45', lambda: meteosat('msg_iodc:cth', 45.5, t)), ('GOES-19', lambda: goes('noaa-goes19', 'g19', -75.2, t)), ('GOES-18', lambda: goes('noaa-goes18', 'g18', -137.0, t)), ('Himawari-9', lambda: himawari(t, tm))):
                try: r = fn()
                except Exception as e: r = None; log('mondo', n, repr(e)[:160])
                if r is not None: S.append((n, *r))
            log('mondo', f'{t:%H:%M}', [s[0] for s in S], round(time.time() - T0), 's')
            if len(S) < 3 and now - t < dt.timedelta(minutes=80): continue
            if not S: continue
            num = np.zeros((H, W), np.float32); den = num.copy(); eye = num.copy()
            for n, z, c in S: w = np.where(np.isfinite(z), np.clip((c - .25) / .2, 0, 1) * c ** 6 + 1e-9 * (c > .25), 0); num += np.nan_to_num(z) * w; den += w; eye = np.maximum(eye, np.where(np.isfinite(z), np.clip((c - .28) / .12, 0, 1), 0))
            zz = np.where(den > 0, num / np.maximum(den, 1e-12), 0); np.savez_compressed(p, v=np.stack([zz, eye]).astype(np.float16))
        Z[t] = ld(p)
        q = f'{cache}/y{t:%Y%m%d%H%M}.npz'
        if not os.path.exists(q) and time.time() - T0 < budget + 60:
            r = wms('mtg_fd:h40b', t, -75, 75)
            if r is not None and (r[0][..., 3] > 120).any(): k = np.zeros((H, W), np.uint8); k[:, r[1]:r[2]] = adx.h40_classes(r[0]); np.savez_compressed(q, v=k)
        if os.path.exists(q): K[t] = ld(q)
    for f in glob.glob(f'{cache}/[gzy]*.npz'):
        n = os.path.basename(f)[1:-4]; tt = dt.datetime.strptime(n, '%Y%m%d%H' if len(n) == 10 else '%Y%m%d%H%M').replace(tzinfo=UTC)
        if now - tt > dt.timedelta(hours=5): os.remove(f)
    if not Z: log('mondo: nessun satellite'); return None
    T = sorted(Z); b = T[-1]; c0 = np.cos(lat * D2R)[:, None] * np.cos(lon * D2R)[None]; wm = np.clip((c0 - .3) / .15, 0, 1); LUT = np.concatenate([[0], adx.HVAL]).astype(np.float32); hk = lambda t: (LUT[K[t].astype(int)], wm) if t in K else None; U = V = np.zeros((H, W), np.float32)
    if len(T) > 1:
        a = T[-2]; x, y = (np.pad(ndimage.zoom(Z[t][0] / 6, .5, order=1), ((0, 0), (72, 72)), mode='wrap') for t in (a, b)); u, v, n = adx.motion(x, y, (b - a).total_seconds() / 60, 40, 14); cut = lambda q: ndimage.zoom(q[:, 72:-72], 2, order=1)[:H, :W] * 2; U, V = cut(u), cut(v); log('mondo: moto delle nubi,', n, 'riquadri')
    names = []; roll = lambda F, m: (lambda P: adx.carry(P, np.pad(U, ((0, 0), (60, 60)), mode='wrap'), np.pad(V, ((0, 0), (60, 60)), mode='wrap'), m)[:, 60:-60])(np.pad(F, ((0, 0), (60, 60)), mode='wrap'))
    def put(t, R, z, e, M, fc):
        up = lambda a, b_: np.clip((z - a) / (b_ - a), 0, 1); o2, o6 = up(2, 3), up(6, 7); any_ = up(.1, .7); C = np.stack([np.maximum(any_ * (1 - o2), M[2] * np.maximum(o2, .8 * (z < .1))), np.maximum(o2 * (1 - o6), M[3] * o6), o6], -1); C = e[..., None] * C + (1 - e[..., None]) * np.stack([M[2], M[3], M[4]], -1); C = C[::2, ::2]
        n = f'{t:%Y%m%d%H%M}.png'; Image.fromarray(enc(R)).save(f'{out}/W{n}', optimize=True); Image.fromarray((np.round(np.clip(C, 0, 1) * 9) * 28).astype(np.uint8)).save(f'{out}/C{n}', optimize=True); names.append({'t': int(t.timestamp() * 1000), 'r': 'W' + n, 'c': 'C' + n, **({'fc': 1} if fc else {})})
    for t in T: M = at(t); R = rain(M[0], Z[t][0], Z[t][1], hk(t), M[1]); put(t, R, Z[t][0], Z[t][1], M, 0)
    A0 = at(b)[0]
    for k in range(1, int(math.ceil((until - b) / STEP)) + 1):
        t = b + STEP * k; m = 30 * k; M = at(t); w = min(.15 * k, .75); put(t, (1 - w) * roll(R, m) + w * rain(M[0], roll(Z[b][0], m), Z[b][1], None, M[1]), roll(Z[b][0], m), Z[b][1], M, 1)
    keep = {q[k] for q in names for k in 'rc'}
    for f in glob.glob(f'{out}/[WC]2*.png'):
        if os.path.basename(f) not in keep: os.remove(f)
    log('mondo:', len(names), 'immagini,', round(sum(os.path.getsize(f'{out}/{k}') for k in keep) / 1e6, 1), 'MB,', round(time.time() - T0), 's'); return {'lat': LA, 'w': W, 'h': H, 'last': int(b.timestamp() * 1000), 'frames': names}
def test():
    ok = []; c = lambda t, x: (ok.append(bool(x)), print('ok ' if x else 'NO ', t)); c(f'grid {W}x{H}', abs(lat[0] - LA) < .1 and abs(lat[-1] + LA) < .1)
    A = np.zeros((H, W), np.float32); i, j = H // 2, W // 2; A[i - 8:i + 8, j - 8:j + 8] = 2; Z = np.zeros((H, W), np.float32); Z[i - 10:i + 10, j + 2:j + 12] = 11; R = rain(A, Z, np.ones((H, W), np.float32)); c('rain goes under the high cloud', R[i, j + 7] > 1 and R[i, j - 6] < .8); c('where no satellite sees, the model', abs(rain(A, Z, np.zeros((H, W), np.float32))[i, j] - 2) < .2)
    x = np.linspace(-.1518, .1518, 1086); i_, j_, k = geos('t', -75.2, 'x', x, -x); y, z = np.argmin(abs(lat)), np.argmin(abs(lon + 75.2)); c('geostationary grid centred', abs(i_[y, z] - 542.5) < 3 and abs(j_[y, z] - 542.5) < 3 and i_[np.argmin(abs(lat - 40)), z] < 300); print(sum(ok), 'su', len(ok)); return all(ok)
if __name__ == '__main__': sys.exit(0 if test() else 1)

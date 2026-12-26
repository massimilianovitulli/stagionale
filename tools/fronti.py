"""Cold, warm and occluded fronts of the whole world for the map "Adesso": found from the fields of the GFS model (NOAA, public domain), hour by hour. An objective analysis, not the chart of a forecaster.
Method of Hewson (1998), as in tools/synop.py: the warm edge of the zones where the 850 hPa temperature changes most (thermal front parameter = 0, gradient at least 2.5 K per 100 km, 500 km long or more); the wind of the pressure
field tells a cold front (cold air advances) from a warm one; around a deep low the two are one, occluded. Nothing in the tropics (within 20 degrees) nor over the high ground (above 1,200 m), where 850 hPa is under the surface.
Every line runs with the side it advances to on its left: there the app draws the triangles and the half circles."""
import math, os, io, urllib.request
import numpy as np
from scipy import ndimage
R = 6.371e6
def find(lat, lon, T, P, Z):
    """lat from south to north, lon -180..180 (0.5 degrees); T 850 hPa K, P sea level hPa, Z ground m -> [(kind, [[lon, lat], ...])]"""
    import contourpy
    n = len(lon); w = 40; pad = lambda a: np.concatenate([a[:, -w:], a, a[:, :w]], 1); d = lon[1] - lon[0]; X = lon[0] + d * np.arange(-w, n + w); T, P, Z = pad(T), pad(P), pad(Z)
    dy = math.radians(d) * R; cl = np.maximum(np.cos(np.radians(lat)), .08)[:, None]; dx = math.radians(d) * R * cl; s = 1.6 * .5 / d
    t = ndimage.gaussian_filter(T, s); gy, gx = np.gradient(t, axis=0) / dy, np.gradient(t, axis=1) / dx; G = np.hypot(gx, gy) + 1e-12; high = ndimage.uniform_filter(Z, 3) > 1200
    Gs = np.where(high | (np.abs(lat)[:, None] < 20) | (np.abs(lat)[:, None] > 80), 1e-12, G); Gy, Gx = np.gradient(G, axis=0) / dy, np.gradient(G, axis=1) / dx; tfp = ndimage.gaussian_filter(-(Gx * gx + Gy * gy) / G, 1)
    Ps = ndimage.gaussian_filter(P, s) * 100; f = 2 * 7.292e-5 * np.sin(np.radians(np.where(np.abs(lat) < 12, np.sign(lat + 1e-9) * 12, lat)))[:, None]; py, px = np.gradient(Ps, axis=0) / dy, np.gradient(Ps, axis=1) / dx
    ad = ndimage.gaussian_filter(-(-py / (1.25 * f) * gx + px / (1.25 * f) * gy), 1.5) / G      # m/s, > 0 the warm air arrives
    L = (Ps == ndimage.minimum_filter(Ps, 21)) & (Ps < 100000) & (Ps < ndimage.uniform_filter(Ps, 41) - 500); li, lj = np.nonzero(L); at = lambda a, q: ndimage.map_coordinates(a, [(q[:, 1] - lat[0]) / d, (q[:, 0] - X[0]) / d], order=1, mode='nearest')
    out = []; km = lambda q: float(np.sum(np.hypot(np.diff(q[:, 0]) * np.cos(np.radians(q[:-1, 1])), np.diff(q[:, 1])))) * 111.2
    for q in contourpy.contour_generator(X, lat, tfp, line_type='Separate').lines(0.0):
        if len(q) < 6: continue
        g = at(Gs, q) * 1e5; keep = ndimage.binary_closing(g >= 2.5, iterations=2); lab, m = ndimage.label(keep)
        for k in range(1, m + 1):
            r = q[lab == k]
            if len(r) < 5 or km(r) < 500 or not -180 <= r[len(r) // 2, 0] < 180: continue
            a = at(ad, r); a = ndimage.uniform_filter1d(a, 9, mode='nearest'); cosl = np.cos(np.radians(r[:, 1]))
            occ = np.zeros(len(r), bool)
            for i, j in zip(li, lj): occ |= np.hypot((r[:, 0] - X[j]) * cosl, r[:, 1] - lat[i]) * 111.2 < 400
            kd = np.where(occ, 'o', np.where(a > .6, 'w', np.where(a < -.6, 'c', 's'))); i0 = 0; cut = [i for i in range(1, len(r)) if kd[i] != kd[i - 1]] + [len(r)]; S = []
            for i1 in cut: S.append([kd[i0], i0, i1]); i0 = i1
            # pieces too short join the neighbour
            for z in S:
                if km(r[z[1]:z[2] + 1]) < 250: z[0] = None
            J = []
            for z in S:
                if J and (z[0] is None or z[0] == J[-1][0]): J[-1][2] = z[2]
                elif J and J[-1][0] is None: J[-1][0] = z[0]; J[-1][2] = z[2]
                else: J.append(z)
            for c, i, j in J:
                p = r[i:j + 1]
                if c in (None, 's') or len(p) < 4 or km(p) < 350: continue
                p = np.stack([ndimage.gaussian_filter1d(p[:, 0], 2.2, mode='nearest'), ndimage.gaussian_filter1d(p[:, 1], 2.2, mode='nearest')], 1); h = np.gradient(p, axis=0); ga, gb = at(gx, p), at(gy, p)      # gradient: towards the warm air
                left = np.sum(-h[:, 1] * ga + h[:, 0] * np.cos(np.radians(p[:, 1])) * gb)      # > 0: the warm air is on the left
                warm_left = left > 0; want = c != 'w'      # the cold and the occluded front go towards the warm air, the warm one towards the cold
                if warm_left != want: p = p[::-1]
                st = max(1, len(p) // max(4, int(km(p) / 60))); p = np.concatenate([p[::st], p[-1:]]) if (len(p) - 1) % st else p[::st]; out.append((c, [[round(float(x), 2), round(float(y), 2)] for x, y in p]))
    return out
def fields(get, run, h):
    """T 850, sea level pressure, ground height of the GFS, one point in two of the 0.25 degree grid (the 0.5 degree files come only every 3 hours)"""
    import eccodes
    raw = get('https://nomads.ncep.noaa.gov/cgi-bin/filter_gfs_0p25.pl?dir=%2Fgfs.' + f'{run:%Y%m%d}%2F{run:%H}%2Fatmos&file=gfs.t{run:%H}z.pgrb2.0p25.f{h:03d}&var_TMP=on&lev_850_mb=on&var_PRMSL=on&lev_mean_sea_level=on&var_HGT=on&lev_surface=on', 90)
    if not raw or raw[:4] != b'GRIB': return None
    p = f'/tmp/fro_{os.getpid()}.grb'; open(p, 'wb').write(raw); o = {}
    with open(p, 'rb') as fh:
        while True:
            g = eccodes.codes_grib_new_from_file(fh)
            if g is None: break
            k = (eccodes.codes_get(g, 'shortName'), eccodes.codes_get(g, 'typeOfLevel')); a = np.roll(eccodes.codes_get_values(g).reshape(721, 1440)[::-2, ::2], 360, 1).astype(np.float32); eccodes.codes_release(g)
            if k == ('t', 'isobaricInhPa'): o['t'] = a
            elif k[0] == 'prmsl': o['p'] = a / 100
            elif k[1] == 'surface' and k[0] in ('orog', 'gh', 'z'): o['z'] = a
    os.remove(p); return o if len(o) == 3 else None
LAT = np.arange(-90, 90.01, .5); LON = np.arange(-180, 180, .5)
def make(get, run, h):
    o = fields(get, run, h); return None if o is None else [{'k': str(k), 'c': c} for k, c in find(LAT, LON, o['t'], o['p'], o['z'])]
if __name__ == '__main__':      # test: a cold air mass that slides under the warm one behind a low
    LO, LA = np.meshgrid(LON, LAT); T = 275 + 12 * np.tanh((LO * np.cos(np.radians(45)) + 0) / 2.2) * np.exp(-((LA - 45) / 14) ** 2); P = 1015 - 22 * np.exp(-(((LO - 6) * .7) ** 2 + (LA - 60) ** 2) / 90); r = find(LAT, LON, T, P, 0 * T); print([(k, len(c), c[0], c[-1]) for k, c in r]); k, c = r[0]; assert any(k == 'c' for k, _ in r); c = [c for k, c in r if k == 'c'][0]; assert c[0][1] > c[-1][1], 'the warm air (east) must be on the left going south'; print('fronti: prova riuscita')

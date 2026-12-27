"""Study for a sharper archive map: does the 9 km rain of ERA5-Land, redistributed with the 1 km climate of CHELSA (CC0), come closer to what the stations measured (EMO-1, JRC, 1 arc minute, CC BY 4.0)?
P_fine = P_era5land * C_fine / C_coarse, C = CHELSA 1981-2010 of the month, C_coarse = C smoothed. Snow share moved with the temperature difference. Checked on the stations of GHCN-Daily. Prints only."""
import os, sys, re, numpy as np
from scipy.ndimage import gaussian_filter, zoom, map_coordinates
import rasterio, rasterio.windows, urllib.request
def log(*a): print('[hd]', *a, flush=True)
BOX = (-10., 36., 30., 60.); STEP = 1 / 40; W = round((BOX[2] - BOX[0]) / STEP); H = round((BOX[3] - BOX[1]) / STEP)
lon = BOX[0] + (np.arange(W) + .5) * STEP; lat = BOX[3] - (np.arange(H) + .5) * STEP; LO, LA = np.meshgrid(lon, lat)
def chelsa(m, v='pr'):
    for u in (f'https://os.zhdk.cloud.switch.ch/chelsav2/GLOBAL/climatologies/1981-2010/{v}/CHELSA_{v}_{m:02d}_1981-2010_V.2.1.tif', f'https://os.unil.cloud.switch.ch/chelsa02/chelsa/global/climatologies/{v}/1981-2010/CHELSA_{v}_{m:02d}_1981-2010_V.2.1.tif'):
        try:
            with rasterio.open('/vsicurl/' + u) as d:
                a = d.read(1, window=rasterio.windows.from_bounds(*BOX, d.transform), out_shape=(H, W), resampling=rasterio.enums.Resampling.average, masked=True).astype(np.float32)
                a = a * (d.scales[0] or 1) + (d.offsets[0] or 0); return a.filled(np.nan)
        except Exception as e: err = e
    raise err
def smooth(a, km):
    s = km / 111.2 / STEP / 2.355; k = np.isfinite(a); b = np.where(k, a, 0); sg = (s, s * 1.45); n = gaussian_filter(b, sg); q = gaussian_filter(k.astype(np.float32), sg); return np.where(k, n / np.maximum(q, 1e-3), np.nan)
def era(y):
    z = np.load(f'st_y{y}.npz'); o = {}
    for k in z.files:
        if k == 'n': continue
        v = z[k]; r = (90 - LA) / .1; c = (LO + 180) / .1; ok = np.isfinite(v); f = np.where(ok, v, 0); a = map_coordinates(f, [r, c], order=1, mode='nearest'); b = map_coordinates(ok.astype(np.float32), [r, c], order=1, mode='nearest'); o[k] = np.where(b > .3, a / np.maximum(b, .3), np.nan).astype(np.float32)
    return o
def ghcn(y):
    """monthly sums of the stations (GHCN-Daily, NOAA, public domain): {id: (lat, lon, z, {month: (rain mm, days)}, {month: (snow cm, days)})}"""
    import gzip, io
    U = 'https://www.ncei.noaa.gov/pub/data/ghcn/daily/'; S = {}
    for l in urllib.request.urlopen(U + 'ghcnd-stations.txt', timeout=300).read().decode('utf8', 'replace').splitlines(): S[l[:11]] = [float(l[12:20]), float(l[21:30]), float(l[31:37]), {}, {}]
    urllib.request.urlretrieve(f'{U}by_year/{y}.csv.gz', '/tmp/g.gz'); log('GHCN', len(S), os.path.getsize('/tmp/g.gz') / 1e6, 'MB')
    with gzip.open('/tmp/g.gz', 'rt') as fh:
        for l in fh:
            q = l.split(',')
            if q[2] not in ('PRCP', 'SNOW') or q[5]: continue
            d = S[q[0]][3 if q[2] == 'PRCP' else 4]; m = int(q[1][4:6]); a, n = d.get(m, (0, 0)); d[m] = (a + int(q[3]) / 10, n + 1)
    return S
BX = {'Alpi e centro Europa': (4, 42.5, 20, 50.5), 'Scandinavia': (4.5, 57.5, 20, 70), 'Ovest Stati Uniti': (-125, 32, -103, 49.5), 'Iberia': (-10, 36, 4.5, 44), 'Italia': (6.5, 36.5, 18.6, 46.5), 'Appalachi': (-85, 34, -69, 47)}
if __name__ == '__main__':
    y = int(sys.argv[1]); S = ghcn(y); lg = lambda p: np.log(np.clip(p, .004, .996) / (1 - np.clip(p, .004, .996)))
    for nm, b in BX.items():
        BOX = b; STEP = 1 / 40; W = round((BOX[2] - BOX[0]) / STEP); H = round((BOX[3] - BOX[1]) / STEP); lon = BOX[0] + (np.arange(W) + .5) * STEP; lat = BOX[3] - (np.arange(H) + .5) * STEP; LO, LA = np.meshgrid(lon, lat); E = era(y); KM = (25, 40, 60, 90); R = {k: [] for k in KM}; N = {(k, c): [] for k in (40, 60) for c in (0, .3, .5, .7, .9)}
        st = [(int((BOX[3] - v[0]) / STEP), int((v[1] - BOX[0]) / STEP), v) for v in S.values() if BOX[0] < v[1] < BOX[2] and BOX[1] < v[0] < BOX[3] and (v[3] or v[4])]; import calendar
        for m in range(1, 13):
            C = chelsa(m); T = chelsa(m, 'tas'); p, s = E[f'p{m:02d}'], E[f's{m:02d}']; nd = calendar.monthrange(y, m)[1]; F = {k: p * np.clip(C / np.maximum(smooth(C, k), 1), .2, 5) for k in KM}; X = {}
            for k, c in N: X[k, c] = F[k] / (1 + np.exp(-(lg(s / np.maximum(p, .1)) - c * (T - smooth(T, k)))))
            for i, j, v in st:
                r = v[3].get(m)
                if r and r[1] >= nd - 1 and np.isfinite(p[i, j]): [R[k].append((r[0], p[i, j], F[k][i, j])) for k in KM]
                q = v[4].get(m)
                if q and q[1] >= nd - 1 and np.isfinite(p[i, j]) and (q[0] > 0 or s[i, j] > 1): [N[k].append((q[0], s[i, j], X[k][i, j])) for k in N]
        rp = lambda A: (lambda a: f'n {len(a)} | errore {np.abs(a[:, 1] - a[:, 0]).mean():.1f} -> {np.abs(a[:, 2] - a[:, 0]).mean():.1f} | correlazione {np.corrcoef(a[:, 0], a[:, 1])[0, 1]:.3f} -> {np.corrcoef(a[:, 0], a[:, 2])[0, 1]:.3f} | medie {a[:, 0].mean():.1f} {a[:, 1].mean():.1f} {a[:, 2].mean():.1f}')(np.array([x for x in A if np.isfinite(x).all()]))
        for k in KM: log(nm, 'pioggia', k, 'km', rp(R[k]) if len(R[k]) > 50 else '-')
        for k in N: log(nm, 'neve', k, rp(N[k]) if len(N[k]) > 50 else '-')

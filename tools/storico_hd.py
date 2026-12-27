"""Study for a sharper archive map: does the 9 km rain of ERA5-Land, redistributed with the 1 km climate of CHELSA (CC0), come closer to what the stations measured (EMO-1, JRC, 1 arc minute, CC BY 4.0)?
P_fine = P_era5land * C_fine / C_coarse, C = CHELSA 1981-2010 of the month, C_coarse = C smoothed at the true detail of the reanalysis rain (31 km). Prints only."""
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
def emo(y):
    import netCDF4 as nc
    base = 'https://jeodpp.jrc.ec.europa.eu/ftp/jrc-opendata/CEMS-EFAS/meteorological_forcings/EMO-1arcmin/'
    def ls(u): return re.findall(r'href="([^"?/][^"]*)"', urllib.request.urlopen(u, timeout=60).read().decode())
    L = ls(base); log('EMO', L[:20]); d = [x for x in L if x.startswith('pr/') or x == 'pr/'] or [x for x in L if 'pr' in x.lower()]; u = base + d[0]; F = ls(u) if d[0].endswith('/') else d; log(F[:4], F[-3:]); f = [x for x in F if str(y) in x and x.endswith('.nc')][0]
    urllib.request.urlretrieve((u if d[0].endswith('/') else base) + f, '/tmp/emo.nc'); log(f, os.path.getsize('/tmp/emo.nc') / 1e6, 'MB'); D = nc.Dataset('/tmp/emo.nc'); log(list(D.variables)); v = [k for k in D.variables if D.variables[k].ndim == 3][0]; T = D.variables['time']; t = nc.num2date(T[:], T.units); x = D.variables['lon' if 'lon' in D.variables else 'x'][:]; yy = D.variables['lat' if 'lat' in D.variables else 'y'][:]
    M = {}
    for i, q in enumerate(t):
        import datetime as dt
        q2 = dt.datetime(q.year, q.month, q.day, q.hour) - dt.timedelta(hours=12); a = np.ma.filled(D.variables[v][i].astype(np.float32), np.nan); M[q2.month] = M.get(q2.month, 0) + a
    o = {}
    for m, a in M.items():
        r = (LA - yy[0]) / (yy[1] - yy[0]); c = (LO - x[0]) / (x[1] - x[0]); o[m] = np.where((r >= 0) & (r < len(yy)) & (c >= 0) & (c < len(x)), map_coordinates(np.nan_to_num(a, nan=-9e3), [r, c], order=1, mode='nearest'), np.nan); o[m][o[m] < 0] = np.nan
    return o
if __name__ == '__main__':
    y = int(sys.argv[1]); E = era(y); C = {m: chelsa(m) for m in range(1, 13)}; log('chelsa gennaio media', float(np.nanmean(C[1]))); O = emo(y)
    R = {'Italia e Alpi': (6, 36.5, 18.5, 48), 'Alpi': (6, 44.5, 15, 47.8), 'Appennino': (10, 38, 17, 44.5), 'Pirenei': (-2, 42, 3, 43.5), 'Tutto': BOX}
    S = {}
    for km in (25, 40, 60, 90):
        acc = {}
        for m in range(1, 13):
            if m not in O: continue
            p = E[f'p{m:02d}']; r = np.clip(C[m] / np.maximum(smooth(C[m], km), 1), .25, 4); f = p * r; o = O[m]
            for nm, b in R.items():
                k = (LO > b[0]) & (LO < b[2]) & (LA > b[1]) & (LA < b[3]) & np.isfinite(p) & np.isfinite(f) & np.isfinite(o); q = acc.setdefault(nm, []); q.append((np.abs(p[k] - o[k]).mean(), np.abs(f[k] - o[k]).mean(), np.corrcoef(p[k], o[k])[0, 1], np.corrcoef(f[k], o[k])[0, 1], o[k].mean(), p[k].mean(), f[k].mean()))
        for nm, q in acc.items(): a = np.mean(q, 0); log(f'{km} km  {nm:14s} errore medio 9 km {a[0]:.1f} mm, affinata {a[1]:.1f} | correlazione {a[2]:.3f} -> {a[3]:.3f} | medie mis {a[4]:.0f} era {a[5]:.0f} aff {a[6]:.0f}')

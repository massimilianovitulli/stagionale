#!/usr/bin/env python3
"""One-off: the four weather regimes of the Atlantic and Europe (and their usual effects) from ERA5 1991-2020 (WeatherBench 2 copy, 1.5 degrees; Copernicus licence).
Daily sea-level pressure anomaly 80W-40E, 30-80N, five-day mean -> 12 principal components -> k-means with 4 centres, separately for October-March and April-September.
Out: pipeline/static/regimi.npz  (centres on the 10 x 5 degree grid used with the ensemble members, how often each one is there by month, composites of temperature and rain over Europe,
spread of the weekly and monthly means of temperature and rain) and a picture to look at."""
import sys, os, numpy as np, xarray as xr, datetime as dt
from scipy.ndimage import uniform_filter1d
OUT = sys.argv[1]; U = 'gs://weatherbench2/datasets/era5/1959-2023_01_10-6h-240x121_equiangular_with_poles_conservative.zarr'
ds = xr.open_zarr(U, storage_options={'token': 'anon'}, consolidated=True); print(ds.sizes, list(ds.data_vars)[:60], flush=True)
T = slice('1990-12-20', '2021-01-10'); lon = ds.longitude.values; lat = ds.latitude.values
def box(n, w, e, s, no, hours=(0, 12)):
    v = ds[n].sel(time=T); v = v.isel(time=np.isin(v.time.dt.hour.values, hours)); la = lat[(lat >= s) & (lat <= no)]; lo = [x for x in lon if (w <= (x + 180) % 360 - 180 <= e)]; lo = sorted(lo, key=lambda x: (x + 180) % 360 - 180)
    v = v.sel(latitude=la, longitude=lo).transpose('time', 'latitude', 'longitude'); a = v.values.astype(np.float32); t = v.time.values.astype('datetime64[D]'); D = np.unique(t); a = a.reshape(len(D), len(hours), *a.shape[1:]).mean(1); print(n, a.shape, float(a.mean()), flush=True)
    return D, la, np.array([(x + 180) % 360 - 180 for x in lo]), a
def anom(D, a, win=31):
    doy = np.array([min(dt.date.fromisoformat(str(d)).timetuple().tm_yday, 365) - 1 for d in D]); ok = (D >= np.datetime64('1991-01-01')) & (D <= np.datetime64('2020-12-31')); c = np.stack([a[ok & (doy == k)].mean(0) for k in range(365)]); c = uniform_filter1d(uniform_filter1d(c, win, 0, mode='wrap'), win, 0, mode='wrap'); return a - c[doy], c, doy
D, la, lo, P = box('mean_sea_level_pressure', -80, 40, 30, 80); P /= 100; A, cP, doy = anom(D, P); A5 = uniform_filter1d(A, 5, 0); mo = np.array([int(str(d)[5:7]) for d in D])
GLO, GLA = np.arange(-80, 41, 10.), np.arange(30, 81, 5.); ii = [int(np.argmin(abs(la - y))) for y in GLA]; jj = [int(np.argmin(abs(lo - x))) for x in GLO]; G = A5[:, ii][:, :, jj].reshape(len(D), -1); wt = np.sqrt(np.cos(np.radians(np.repeat(GLA, len(GLO)))))
dT, eLa, eLo, t2 = box('2m_temperature', -25, 45, 33, 72); tA, _, _ = anom(D, t2 - 273.15)
_, _, _, pr = box('total_precipitation_24hr' if 'total_precipitation_24hr' in ds else 'total_precipitation_6hr', -25, 45, 33, 72, (0,) if 'total_precipitation_24hr' in ds else (0, 6, 12, 18)); pr = np.clip(pr * 1000 * (1 if 'total_precipitation_24hr' in ds else 4), 0, None); print('pioggia media mm/giorno', pr.mean()); pA, cR, _ = anom(D, pr)
rng = np.random.default_rng(7); R = {}
def km(X, k=4, seeds=40):
    b = None
    for s in range(seeds):
        c = X[rng.choice(len(X), k, False)]
        for _ in range(80):
            l = ((X[:, None] - c[None]) ** 2).sum(2).argmin(1); n = np.stack([X[l == q].mean(0) if (l == q).any() else X[rng.integers(len(X))] for q in range(k)])
            if np.allclose(n, c): break
            c = n
        e = ((X - c[l]) ** 2).sum()
        if b is None or e < b[0]: b = (e, c, l)
    return b
for nm, M in (('w', (10, 11, 12, 1, 2, 3)), ('s', (4, 5, 6, 7, 8, 9))):
    s = np.isin(mo, M); X = G[s] * wt; m = X.mean(0); _, S, V = np.linalg.svd(X - m, full_matrices=False); Y = (X - m) @ V[:12].T; print(nm, 'varianza', round(float((S[:12] ** 2).sum() / (S ** 2).sum()), 3))
    e, c, l = km(Y[::2]); cen = np.stack([G[s][::2][l == q].mean(0) for q in range(4)]); n = np.linalg.norm(cen * wt, axis=1)
    pc = (G[s] * wt) @ (cen * wt).T / (np.linalg.norm(G[s] * wt, axis=1)[:, None] * n[None]); L = pc.argmax(1); L[pc.max(1) < .3] = 4
    # names from the pressure anomaly in four boxes: Iceland/Greenland, Azores, middle Atlantic, Scandinavia
    b = lambda q, w, e, so, no: cen[q].reshape(len(GLA), len(GLO))[np.ix_((GLA >= so) & (GLA <= no), (GLO >= w) & (GLO <= e))].mean()
    B = np.array([[b(q, -50, -10, 60, 75), b(q, -40, -10, 35, 45), b(q, -40, -10, 45, 60), b(q, 0, 30, 55, 70)] for q in range(4)]); print(nm, 'riquadri', B.round(1).tolist(), 'quote', [round(float((L == q).mean()), 3) for q in range(5)])
    mm = mo[s]; R[nm + '_cen'] = cen.astype(np.float32); R[nm + '_box'] = B; R[nm + '_freq'] = np.array([[(L[mm == q] == k).mean() if (mm == q).any() else 0 for k in range(5)] for q in range(1, 13)], np.float32)
    R[nm + '_p'] = np.stack([A[s][L == k].mean(0) for k in range(5)]).astype(np.float32); R[nm + '_t'] = np.stack([tA[s][L == k].mean(0) for k in range(5)]).astype(np.float32); R[nm + '_r'] = np.stack([pA[s][L == k].mean(0) / np.maximum(cR[doy[s][L == k]].mean(0), .15) * 100 for k in range(5)]).astype(np.float32)
# the same classes read only from the 28 points of the ensemble members the app already downloads (10 x 10 degrees, 20W-40E, 35-65N), on weekly and monthly means
CX, CY = np.arange(-20, 41, 10.), np.arange(35, 66, 10.); ci = [int(np.argmin(abs(la - y))) for y in CY]; cj = [int(np.argmin(abs(lo - x))) for x in CX]; cw = np.sqrt(np.cos(np.radians(np.repeat(CY, len(CX)))))
def cls(X, cen, w):
    c = (X * w) @ (cen * w).T / (np.linalg.norm(X * w, axis=1)[:, None] * np.linalg.norm(cen * w, axis=1)[None]); L = c.argmax(1); L[c.max(1) < .3] = 4; return L
for nm, M in (('w', (10, 11, 12, 1, 2, 3)), ('s', (4, 5, 6, 7, 8, 9))):
    s = np.isin(mo, M); small = R[nm + '_p'][:4][:, ci][:, :, cj].reshape(4, -1); R[nm + '_c28'] = small
    for n in (7, 30):
        Y = uniform_filter1d(A, n, 0)[s]; full = cls(Y[:, ii][:, :, jj].reshape(len(Y), -1), R[nm + '_cen'], wt); red = cls(Y[:, ci][:, :, cj].reshape(len(Y), -1), small, cw); mm = mo[s]
        print(nm, n, 'giorni: accordo 28 punti / tutti', round(float((full == red).mean()), 3), 'matrice', np.round([[np.mean(red[full == a] == b) for b in range(5)] for a in range(5)], 2).tolist())
        R[f'{nm}_f{n}'] = np.array([[(red[mm == q] == k).mean() if (mm == q).any() else 0 for k in range(5)] for q in range(1, 13)], np.float32); R[f'{nm}_F{n}'] = np.array([[(full[mm == q] == k).mean() if (mm == q).any() else 0 for k in range(5)] for q in range(1, 13)], np.float32)
# spread of the 7-day and 30-day means around the usual value, by month
def spread(X, n):
    Y = uniform_filter1d(X, n, 0); return np.stack([Y[np.isin(mo, [(q - 2) % 12 + 1, q, q % 12 + 1])].std(0) for q in range(1, 13)]).astype(np.float32)
sq = np.sqrt(uniform_filter1d(pr, 7, 0)); sq30 = np.sqrt(uniform_filter1d(pr, 30, 0)); ms = lambda Y: (np.stack([Y[mo == q].mean(0) for q in range(1, 13)]).astype(np.float32), np.stack([Y[np.isin(mo, [(q - 2) % 12 + 1, q, q % 12 + 1])].std(0) for q in range(1, 13)]).astype(np.float32))
R['ts7'], R['ts30'] = spread(tA, 7), spread(tA, 30); R['rm7'], R['rs7'] = ms(sq); R['rm30'], R['rs30'] = ms(sq30); R['rc'] = np.stack([cR[int(30.4 * q + 15)] for q in range(12)]).astype(np.float32); R['pc'] = cP[::5].astype(np.float32)
R.update(glo=GLO, gla=GLA, wt=wt, plo=lo, pla=la, elo=eLo, ela=eLa); np.savez_compressed(os.path.join(OUT, 'regimi.npz'), **R); print({k: v.shape for k, v in R.items()}, os.path.getsize(os.path.join(OUT, 'regimi.npz')) // 1024, 'kB')
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt, json
land = json.load(open('data/geo/land110.json')); f, ax = plt.subplots(6, 5, figsize=(22, 20))
for i, nm in enumerate('ws'):
    for k in range(5):
        for r, (v, X, Y, lim, cm) in enumerate(((R[nm + '_p'][k], lo, la, 16, 'RdBu_r'), (R[nm + '_t'][k], eLo, eLa, 4, 'RdBu_r'), (R[nm + '_r'][k], eLo, eLa, 80, 'BrBG'))):
            a = ax[i * 3 + r][k]; a.contourf(X, Y, v, np.linspace(-lim, lim, 17), cmap=cm, extend='both'); [a.plot([p[0] for p in q], [p[1] for p in q], 'k', lw=.5) for q in land]; a.set_xlim(X.min(), X.max()); a.set_ylim(Y.min(), Y.max()); a.set_title(f'{nm}{k}')
plt.tight_layout(); plt.savefig(os.path.join(OUT, 'regimi.png'), dpi=55)

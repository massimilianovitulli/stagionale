"""Extra map layers that do not come from the scenario members:
  d  soil moisture 7–28 cm, % departure from the model climate (SEAS5 monthly, Open-Meteo)  -> drought / wet soils
  h  temperature at 850 hPa, anomaly (°C)  - mean of the Copernicus C3S systems (ECMWF and others), monthly
  k  temperature at 500 hPa, anomaly (°C)  - same source
Single-value grids (the three RGB channels hold the same value), one per period: grid/{key}_{region}_{period}.png"""
import os, json, datetime as dt, numpy as np
from PIL import Image
import core as C
HERE = os.path.dirname(os.path.abspath(__file__)); C3S_NPZ = os.path.join(HERE, 'static', 'c3s.npz'); C3S_META = os.path.join(HERE, 'static', 'c3s.json')
def log(*a): print('[layers]', *a, flush=True)
C.ENC.update({'d': (-80, 80, 'lin'), 'h': (-12, 12, 'lin'), 'k': (-12, 12, 'lin'), 'o': (-40, 40, 'lin')})
DIV_T = ['#0d3f76', '#1d5fa2', '#307ab6', '#4695c4', '#75b2d4', '#a0cce2', '#c5dfec', '#e0ecf3', '#f6f6f2', '#fbe6da', '#fbd0b9', '#f6b191', '#e98b6e', '#d7634f', '#c2383a', '#a81529', '#7c0722']
LEV_T = [-6, -5, -4, -3, -2.5, -2, -1.5, -1, -0.5, 0.5, 1, 1.5, 2, 2.5, 3, 4, 5, 6]
SCALES = {
    'd': dict(lev=[-60, -45, -35, -25, -15, -8, -3, 3, 8, 15, 25, 35, 45, 60], col=['#5c3206', '#7d470d', '#a0631c', '#c08431', '#d9ab63', '#ecd39d', '#f6f6f2', '#d4ecd4', '#a9d9ad', '#77bf85', '#469f63', '#1f7c48', '#0b5a33'],
              label='Umidità del suolo (7–28 cm): scostamento dalla norma del modello (%) · marrone = suolo più secco, siccità · verde = suolo più umido', land=True),
    'o': dict(lev=[-25, -18, -12, -8, -4, -2, 2, 4, 8, 12, 18, 25], col=['#f6a623', '#f7bb4f', '#f8cf7e', '#fae1ab', '#fcefd3', '#f6f6f2', '#e3e7ec', '#c9d0d8', '#aab4c0', '#8592a2', '#5f6d7f'],
              label='Nuvolosità: scostamento dalla norma della copertura nuvolosa (punti percentuali) · giallo = più sole, grigio = più nuvole', land=False),
    'h': dict(lev=LEV_T, col=DIV_T, label='Temperatura a 850 hPa (circa 1.500 m): scostamento dalla media (°C) · media dei sistemi Copernicus C3S, risoluzione mensile', land=False),
    'k': dict(lev=LEV_T, col=DIV_T, label='Temperatura a 500 hPa (circa 5.500 m): scostamento dalla media (°C) · media dei sistemi Copernicus C3S, risoluzione mensile', land=False)}

def month_mean(times, vals, a, b):
    """day-weighted mean of monthly values over the interval a..b"""
    tt = [dt.date.fromisoformat(t[:10]).replace(day=1) for t in times]; acc = n = 0
    for d in range((b - a).days + 1):
        key = (a + dt.timedelta(days=d)).replace(day=1)
        if key in tt and vals[tt.index(key)] is not None: acc += vals[tt.index(key)]; n += 1
    return acc / n if n else np.nan

def save(key, i, field):
    for r in C.REG:
        e = C.enc(C.crop(field, r), key)
        Image.fromarray(np.dstack([e, e, e]), 'RGB').save(os.path.join(OUT, f'{key}_{r}_{i}.png'), optimize=True)

def run(iv, DENSE, soil, out_grid):
    global OUT; OUT = out_grid; done = {}
    # ---- soil moisture (SEAS5)
    if soil:
        dx, dy = zip(*DENSE); ok = 0
        for i, (a, b, kind) in enumerate(iv):
            v = []
            for p in soil:
                m = p.get('monthly', {}); an = m.get('soil_moisture_7_to_28cm_anomaly'); mn = m.get('soil_moisture_7_to_28cm_mean')
                if not an: v.append(np.nan); continue
                x = month_mean(m['time'], an, a, b); y = month_mean(m['time'], mn, a, b) if mn else np.nan
                v.append(100 * x / max(y - x, 0.05) if np.isfinite(y) else 100 * x / 0.3)   # % of the climatological mean (0.3 m³/m³ if unknown)
            v = np.array(v, float)
            if np.isfinite(v).sum() < 10: continue
            save('d', i, np.where(C.LAND, C.interp_points(dx, dy, v), np.nan)); ok += 1
        if ok: done['d'] = SCALES['d']; log('umidità del suolo:', ok, 'periodi')
    # ---- cloud cover anomaly: EC46 weekly for the weekly periods, SEAS5 monthly after
    if soil:
        dx, dy = zip(*DENSE); ok = 0
        for i, (a, b, kind) in enumerate(iv):
            v = []
            for p in soil:
                w_ = p.get('weekly', {}); m = p.get('monthly', {}); x = np.nan
                if kind == 'w' and w_.get('cloud_cover_anomaly') and a.isoformat() in w_.get('time', []): x = w_['cloud_cover_anomaly'][w_['time'].index(a.isoformat())]
                if (x is None or not np.isfinite(x if x is not None else np.nan)) and m.get('cloud_cover_anomaly'): x = month_mean(m['time'], m['cloud_cover_anomaly'], a, b)
                v.append(np.nan if x is None else float(x))
            v = np.array(v, float)
            if np.isfinite(v).sum() < 10: continue
            save('o', i, C.interp_points(dx, dy, v)); ok += 1
        if ok: done['o'] = SCALES['o']; log('nuvolosità:', ok, 'periodi')
    # ---- temperature at 850 / 500 hPa (C3S pressure levels, ensemble means)
    if os.path.exists(C3S_NPZ) and os.path.exists(C3S_META):
        meta = json.load(open(C3S_META)); Z = np.load(C3S_NPZ); P0 = np.array(meta['pts'], float)
        arr = [Z[k] for k in Z.files if k.startswith('pl_')]                 # each: pts x 2 levels (850, 500) x months
        if arr:
            A = np.nanmean(np.stack(arr, 0), 0); init = dt.date.fromisoformat(meta['init'])
            months = [(init.replace(day=1) + dt.timedelta(days=32 * m + 1)).replace(day=1).isoformat() for m in range(A.shape[2])]
            for li, key in ((0, 'h'), (1, 'k')):
                for i, (a, b, kind) in enumerate(iv):
                    v = np.array([month_mean(months, list(A[j, li]), a, b) for j in range(len(P0))], float)
                    if np.isfinite(v).sum() < 10: continue
                    save(key, i, C.interp_points(P0[:, 0], P0[:, 1], v))
                done[key] = SCALES[key]
            log('temperature in quota da', len(arr), 'sistemi C3S, inizio', meta['init'])
    return done

"""Northern Annular Mode (NAM) from the polar-cap geopotential height (65–90°N) at 15 pressure levels:
last 30 days (GFS analyses) + 16 days of GFS forecast, standardised with the ERA5 1991–2020 climatology.
NAM ≈ −(polar-cap height anomaly) / standard deviation (Baldwin & Thompson 2009). Writes data/nam.json."""
import os, json, datetime as dt, numpy as np
import fetch as F
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
CLIM = os.path.join(HERE, 'static', 'nam_clim.json'); OUT = os.path.join(ROOT, 'data', 'nam.json')
LEV = [1000, 925, 850, 700, 500, 300, 250, 200, 150, 100, 70, 50, 30, 20, 10]
def log(*a): print('[nam]', *a, flush=True)
def run(today):
    if not os.path.exists(CLIM): log('climatologia mancante: NAM non calcolato'); return None
    cl = json.load(open(CLIM))
    pts = [(lo, la) for la in (65, 70, 75, 80, 85) for lo in range(-180, 180, 30)] + [(0, 89.5)]
    res = F.om_points('https://api.open-meteo.com/v1/forecast', pts, {'models': 'gfs_seamless', 'hourly': ','.join(f'geopotential_height_{l}hPa' for l in LEV), 'past_days': 30, 'forecast_days': 16, 'timezone': 'UTC'}, weight=6.0)
    times = res[0]['hourly']['time']; days = sorted({t[:10] for t in times}); w = np.array([np.cos(np.radians(la)) for lo, la in pts])
    nam = []
    for l in LEV:
        Z = np.array([[np.nan if v is None else v for v in r['hourly'].get(f'geopotential_height_{l}hPa', [None] * len(times))] for r in res], float)   # pts x hours
        pch = np.nansum(Z * w[:, None], 0) / np.sum(w[:, None] * np.isfinite(Z), 0)
        row = []
        for d in days:
            idx = [i for i, t in enumerate(times) if t.startswith(d)]; v = float(np.nanmean(pch[idx])) if idx else np.nan
            dd = dt.date.fromisoformat(d); doy = dd.timetuple().tm_yday
            mids = [15 + 30.4 * m for m in range(12)]
            mu = np.interp(doy, [mids[-1] - 365] + mids + [mids[0] + 365], [cl['mean'][str(l)][-1]] + cl['mean'][str(l)] + [cl['mean'][str(l)][0]])
            sd = 1.6 * np.interp(doy, [mids[-1] - 365] + mids + [mids[0] + 365], [cl['std'][str(l)][-1]] + cl['std'][str(l)] + [cl['std'][str(l)][0]])   # daily ≈ 1.6 × monthly variability
            row.append(None if not np.isfinite(v) else round(float(-(v - mu) / max(sd, 1)), 2))
        nam.append(row)
    i0 = days.index(today.isoformat()) if today.isoformat() in days else len(days) - 17
    out = {'updated': today.isoformat(), 'days': days, 'today': i0, 'levels': LEV, 'nam': nam, 'credits': 'NAM: altezza della calotta polare da GFS (NOAA) via Open-Meteo, standardizzata con ERA5 1991–2020 (Copernicus)'}
    json.dump(out, open(OUT, 'w'), separators=(',', ':'))
    log('oggi NAM 10 hPa', nam[-1][i0], '· 100 hPa', nam[LEV.index(100)][i0], '· 1000 hPa', nam[0][i0])
    return out

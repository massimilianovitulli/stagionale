"""Rebuild a premium map for a chosen past date from reanalysis, to see how a real event looked.
Usage: python tools/premium_case.py ase 2017-01-05 [days=3] [label]
Source: Open-Meteo historical weather API — CERRA (5 km, Europe, 1985–6/2021) or ECMWF IFS (9 km, 2017–) or ERA5 (25 km).
Result appended to data/premium_cases.json: {map: [{id, start, label, src, times, sst_adriatico, map}]}.
Reanalyses have no 850 hPa fields here: the cold air aloft is estimated from the 2 m temperature and the freezing level
from the surface temperature with a standard lapse rate (clearly marked in the app as a reconstruction)."""
import os, sys, json, datetime as dt, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'pipeline'))
import fetch as F, premium as PR
ARCH = 'https://archive-api.open-meteo.com/v1/archive'
mp, start = sys.argv[1], dt.date.fromisoformat(sys.argv[2]); days = int(sys.argv[3]) if len(sys.argv) > 3 else 3
label = sys.argv[4] if len(sys.argv) > 4 else ''
if mp not in ('ase', 'garbino'): raise SystemExit('per ora: ase, garbino')
model = 'cerra' if start < dt.date(2021, 6, 1) else 'ecmwf_ifs'
PR.STEP = 0.15
end = start + dt.timedelta(days=days - 1); n = 24 * days
TP = {'start_date': start.isoformat(), 'end_date': end.isoformat(), 'timezone': 'Europe/Rome'}
V = 'temperature_2m,dew_point_2m,wind_direction_10m,wind_gusts_10m,precipitation,snowfall,cloud_cover'
xs, ys, pts = PR.grid(PR.BOX['adr'])
print('[case]', mp, start, days, 'giorni ·', model, '·', len(pts), 'punti', flush=True)
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
def fetch_par(pts, q, bs=40, par=4):   # the archive answers slowly (minutes per big request): small batches in parallel
    chunks = [pts[i:i + bs] for i in range(0, len(pts), bs)]
    def one(b):
        u = ARCH + '?' + urllib.parse.urlencode(dict(q, latitude=','.join(f'{y:.3f}' for x, y in b), longitude=','.join(f'{x:.3f}' for x, y in b)))
        d = json.loads(F.get(u, tries=5, timeout=600)); return d if isinstance(d, list) else [d]
    with ThreadPoolExecutor(par) as ex: parts = list(ex.map(one, chunks))
    return [r for p in parts for r in p]
try: res = fetch_par(pts, {'models': model, 'hourly': V, **TP})
except Exception as e:
    print('[case]', model, 'non disponibile:', str(e)[:150], '→ ERA5'); model = 'era5'; PR.STEP = 0.25; xs, ys, pts = PR.grid(PR.BOX['adr'])
    res = fetch_par(pts, {'models': model, 'hourly': V, **TP})
def a(r, k): x = [np.nan if v is None else v for v in (r['hourly'].get(k) or [])][:n]; return np.array(x + [np.nan] * (n - len(x)), float)
def g3(k, how='mean'):
    out = []
    for r in res:
        v = a(r, k).reshape(-1, 3)
        with np.errstate(all='ignore'): out.append(np.nansum(v, 1) if how == 'sum' else np.nanmax(v, 1) if how == 'max' else np.nanmean(v, 1))
    return np.array(out)
T, Td, D10, Gu = g3('temperature_2m'), g3('dew_point_2m'), g3('wind_direction_10m'), g3('wind_gusts_10m', 'max')
P3, SN, CC = g3('precipitation', 'sum'), g3('snowfall', 'sum'), g3('cloud_cover')
print('[case] nuvole presenti:', bool(np.isfinite(CC).any()), '· neve presente:', bool(np.isfinite(SN).any()), flush=True)
P3, SN, CC = np.nan_to_num(P3), np.nan_to_num(SN), np.nan_to_num(CC)
EL = np.array([r.get('elevation') or 0 for r in res], float)[:, None]
FL = np.clip(EL + T / 0.0065, 0, 4000)                                   # freezing level from the surface temperature
times = [t for t in res[0]['hourly']['time'][:n:3]]
sst = F.om_points('https://marine-api.open-meteo.com/v1/marine', [(13.8, 43.8), (14.6, 42.8), (15.6, 42.2), (16.6, 41.6), (17.6, 41.0), (13.0, 44.6)],
                  {'hourly': 'sea_surface_temperature', **TP}, weight=1.0)
SST = float(np.nanmean([np.nanmean(a(r, 'sea_surface_temperature')) for r in sst])) if sst else 14.0
if not np.isfinite(SST): SST = 14.0
box = {'x0': float(xs[0]), 'y1': float(ys[-1]), 'nx': len(xs), 'ny': len(ys), 'step': PR.STEP}
towns = [[nm, x, y, int(np.argmin([(px - x) ** 2 + (py - y) ** 2 for px, py in pts]))] for nm, x, y in PR.TOWNS['adr']]
r1 = PR.r1
CONV = np.zeros_like(T); iv = lambda a: [None if not np.isfinite(v) else int(v) for v in a]
def tlab(i): SL, GL = PR.snow_levels(FL[i], np.full(FL.shape[1], np.nan), P3[i], CONV[i]); return {'fl': [None if not np.isfinite(v) else int(round(v / 50) * 50) for v in FL[i]], 'sl': iv(SL), 'gl': iv(GL), 'sn': r1(SN[i]), 'pr': r1(P3[i]), 't': r1(T[i])}
if mp == 'ase':
    T85 = T - 9.0                                                      # rough: about 9 °C colder than the ground in a cold north-easterly
    dT = SST - T85; ase = (dT >= 13) * PR.dirin(D10, 330, 150)
    thick = PR.cl(CC / 100) * 0.55 + PR.cl(P3 / 4) * 0.45
    conv = (ase * (P3 >= 1.5) * ((SN > 0.3) | (T < 3))).astype(int); CONV[:] = conv
    I = PR.ase_index(SST, T85, T, D10)        # no upper-air data in the archive: instability and 850 hPa wind left neutral
    M = dict(box=box, cloud=np.round(thick * 100).T.astype(int).tolist(), conv=conv.T.tolist(), ase=(ase * (P3 > 0.1)).astype(int).T.tolist(), asei=np.round(I * 100).T.astype(int).tolist(),
             dT=np.round(dT, 1).T.tolist(), towns=[[nm, x, y, tlab(i)] for nm, x, y, i in towns])
else:
    RH = PR.rh(T, Td); ga = PR.dirin(D10, 200, 280) * (0.5 * PR.cl((Gu - 20) / 45) + 0.5 * PR.cl((60 - RH) / 35))
    M = dict(box=box, lev=PR.lev(ga).T.tolist(), t=np.round(T, 1).T.tolist(), towns=[[nm, x, y] for nm, x, y, i in towns])
src = {'cerra': 'rianalisi CERRA (Copernicus, 5 km)', 'ecmwf_ifs': 'analisi ECMWF IFS (9 km)', 'era5': 'rianalisi ERA5 (Copernicus, 25 km)'}[model]
P = os.path.join(HERE, '..', 'data', 'premium_cases.json'); D = json.load(open(P)) if os.path.exists(P) else {}
cid = f'{mp}_{start.isoformat()}'; D[mp] = [c for c in D.get(mp, []) if c['id'] != cid] + [{'id': cid, 'start': start.isoformat(), 'label': label, 'src': src, 'times': times, 'sst_adriatico': round(SST, 1), 'map': M}]
D[mp].sort(key=lambda c: c['start'])
json.dump(D, open(P, 'w'), ensure_ascii=False, separators=(',', ':'))
print('[case] scritto', cid, '· nuvole max', int(np.nanmax(CC)), '% · neve max', round(float(np.nanmax(SN)), 1), 'cm/3h · mare', round(SST, 1), '°C', flush=True)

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
MAPS = ('ase', 'garbino', 'foehn', 'nwsnow', 'emsnow', 'maestrale', 'bora', 'dust', 'calima', 'tornado', 'hail', 'tornado_n', 'dana', 'cevenol', 'mistral', 'cierzo', 'les')
if mp not in MAPS: raise SystemExit('mappe: ' + ', '.join(MAPS))
def save_case(M, times, src, sst=None):
    P = os.path.join(HERE, '..', 'data', 'premium_cases.json'); D = json.load(open(P)) if os.path.exists(P) else {}
    cid = f'{mp}_{start.isoformat()}'; c = {'id': cid, 'start': start.isoformat(), 'label': label, 'src': src, 'times': times, 'map': M}
    if sst is not None: c['sst_adriatico'] = round(sst, 1)
    D[mp] = sorted([x for x in D.get(mp, []) if x['id'] != cid] + [c], key=lambda x: x['start'])
    json.dump(D, open(P, 'w'), ensure_ascii=False, separators=(',', ':')); print('[case] scritto', cid, flush=True)
    json.dump({'map': mp, 'case': c}, open('/tmp/case.json', 'w'), ensure_ascii=False)          # for the publish step, which merges into the latest file
if mp in ('dust', 'calima', 'tornado', 'hail', 'tornado_n', 'dana', 'cevenol', 'mistral', 'cierzo', 'les'):
    # same code as the daily maps, fed with past data: CAMS (Copernicus atmosphere) for dust, archived ICON forecasts for tornadoes and hail
    TP0 = {'start_date': start.isoformat(), 'end_date': (start + dt.timedelta(days=2)).isoformat()}
    out = {'maps': {}}; HF = 'https://historical-forecast-api.open-meteo.com/v1/forecast'
    if mp in ('dust', 'calima'):
        PR.DUST = {mp: PR.DUST[mp]}; PR.dust_maps(out, TP0, None); src = 'CAMS, servizio atmosfera Copernicus'
    elif mp == 'tornado': PR.tornado_map(out, HF, TP0, 'gfs_seamless'); src = 'previsioni GFS archiviate (NOAA)'     # the archived ICON runs have no upper-air wind
    elif mp == 'tornado_n': PR.tornado_map(out, HF, TP0, 'gfs_seamless', (6.6, 14.2, 43.8, 46.8), 0.25, 'tornado_n'); src = 'previsioni GFS archiviate (NOAA)'
    elif mp == 'dana': PR.dana_map(out, HF, TP0, 'gfs_seamless'); src = 'previsioni GFS archiviate (NOAA)'
    elif mp == 'cevenol': PR.dana_map(out, HF, TP0, 'gfs_seamless', 'cevenol', (1.6, 7.4, 42.8, 45.6), 0.25, (110, 200), PR.CEV_TOWNS, 'Europe/Paris'); src = 'previsioni GFS archiviate (NOAA)'
    elif mp == 'les': PR.les_map(out, HF, TP0, 'gfs_seamless'); src = 'previsioni GFS archiviate (NOAA)'
    elif mp in ('mistral', 'cierzo'):
        for m_, s_ in (('meteofrance_arome_france', 'previsioni AROME archiviate (Météo-France)'), ('icon_eu', 'previsioni ICON-EU archiviate (DWD)'), ('gfs_seamless', 'previsioni GFS archiviate (NOAA)')):
            try:
                PR.wind_map(out, HF, TP0, mp, m_); g_ = np.array(out['maps'][mp]['g'])
                if g_.max() > 0: src = s_; break
            except Exception as e: print('[case]', m_, 'non disponibile:', str(e)[:120], flush=True)
    else: PR.hail_map(out, HF, TP0, 'gfs_seamless'); src = 'previsioni GFS archiviate (NOAA)'
    M = out['maps'][mp]; mt = M.pop('times', None)
    times = mt or [(dt.datetime.combine(start, dt.time()) + dt.timedelta(hours=3 * j)).strftime('%Y-%m-%dT%H:%M') for j in range(24)]
    save_case(M, times, src); raise SystemExit(0)
REG = {'foehn': 'nw', 'nwsnow': 'nw', 'emsnow': 'emi', 'maestrale': 'sar', 'bora': 'fvg'}.get(mp, 'adr')
model = 'cerra' if start < dt.date(2021, 6, 1) else 'ecmwf_ifs'
PR.STEP = 0.15
end = start + dt.timedelta(days=days - 1); n = 24 * days
TP = {'start_date': start.isoformat(), 'end_date': end.isoformat(), 'timezone': 'Europe/Rome'}
V = 'temperature_2m,dew_point_2m,wind_direction_10m,wind_gusts_10m,precipitation,snowfall,cloud_cover,wind_speed_10m,rain'
xs, ys, pts = PR.grid(PR.BOX[REG])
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
    print('[case]', model, 'non disponibile:', str(e)[:150], '→ ERA5'); model = 'era5'; PR.STEP = 0.25; xs, ys, pts = PR.grid(PR.BOX[REG])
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
towns = [[nm, x, y, int(np.argmin([(px - x) ** 2 + (py - y) ** 2 for px, py in pts]))] for nm, x, y in PR.TOWNS[REG]]
LAND = (EL > 0.5).astype(float)
def uv(sk, dk):
    U, Vv = [], []
    for r in res:
        w, d = a(r, sk) / 3.6, np.radians(a(r, dk))
        with np.errstate(all='ignore'): U.append(np.nanmean((-w * np.sin(d)).reshape(-1, 3), 1)); Vv.append(np.nanmean((-w * np.cos(d)).reshape(-1, 3), 1))
    return np.array(U), np.array(Vv)
U10, V10 = uv('wind_speed_10m', 'wind_direction_10m')
D10 = np.where(np.isfinite(U10), (np.degrees(np.arctan2(-U10, -V10)) + 360) % 360, D10)
qi = lambda x: np.round(np.nan_to_num(x)).astype(int).T.tolist()
r1 = PR.r1
CONV = np.zeros_like(T); iv = lambda a: [None if not np.isfinite(v) else int(v) for v in a]
def tlab(i): SL, GL = PR.snow_levels(FL[i], np.full(FL.shape[1], np.nan), P3[i], CONV[i]); return {'fl': [None if not np.isfinite(v) else int(round(v / 50) * 50) for v in FL[i]], 'sl': iv(SL), 'gl': iv(GL), 'sn': r1(SN[i]), 'pr': r1(P3[i]), 't': r1(T[i])}
if mp == 'ase':
    T85 = T - 9.0                                                      # rough: about 9 °C colder than the ground in a cold north-easterly
    dT = SST - T85; ase = (dT >= 13) * PR.dirin(D10, 330, 150)
    thick = PR.cl(CC / 100) * 0.55 + PR.cl(P3 / 4) * 0.45
    conv = (ase * (P3 >= 1.5) * ((SN > 0.3) | (T < 3))).astype(int); CONV[:] = conv
    I = PR.ase_index(SST, T85, T, D10)        # no upper-air data in the archive: instability and 850 hPa wind left neutral
    ADR = PR.adriatic_side(pts)[:, None]; act = ((I >= 0.12) & (LAND == 0)).any(0)[None, :]
    asn = SN * LAND * (0.35 + 0.65 * ADR) * act * (ADR > 0.2)
    print('[case] neve ASE sulla terraferma max', round(float(asn.max()), 1), 'cm/3h · celle', int((asn > 0.1).sum()), flush=True)
    M = dict(box=box, asn=np.round(asn, 1).T.tolist(), cloud=np.round(thick * 100).T.astype(int).tolist(), conv=conv.T.tolist(), ase=(ase * (P3 > 0.1)).astype(int).T.tolist(), asei=np.round(I * 100).T.astype(int).tolist(),
             dT=np.round(dT, 1).T.tolist(), towns=[[nm, x, y, tlab(i)] for nm, x, y, i in towns])
elif mp == 'nwsnow':   # snow observed by the reanalysis; the cold cushion is recognised from the cold ground and an E-NE surface wind
    cushion = (T <= 1.5) * PR.dirin(D10, 20, 130)
    RA = np.nan_to_num(g3('rain', 'sum')); FZR = ((RA >= 0.2) & (T <= 0.3)).astype(int)
    M = dict(box=box, snow=np.round(SN, 1).T.tolist(), prec=np.round(np.clip(P3 - SN * 0.7, 0, None), 1).T.tolist(), fzr=FZR.T.tolist(), lev=PR.lev(PR.cl(SN / 4) * 0.6 + 0.4 * (cushion * (P3 > 0.2))).T.tolist(),
             fl=np.round(FL / 50).T.astype(int).tolist(), towns=[[nm, x, y, tlab(i)] for nm, x, y, i in towns])
    print('[case] neve max', round(float(SN.max()), 1), 'cm/3h', flush=True)
elif mp == 'emsnow':   # no upper-air fields in the archive: cushion from the cold ground and the N-E surface wind, stau from the surface wind on the slopes
    RA = np.nan_to_num(g3('rain', 'sum'))
    M = PR.emi_snow(box, pts, T, T.copy(), D10, D10, P3, SN, RA, FL, LAND, towns, tlab)
    print('[case] neve max', round(float(SN.max()), 1), 'cm/3h · celle con cuscinetto', int(np.array(M['cu']).sum()), '· stau', int(np.array(M['st']).sum()), flush=True)
elif mp == 'garbino':
    RH = PR.rh(T, Td); ga = PR.dirin(D10, 200, 280) * (0.5 * PR.cl((Gu - 20) / 45) + 0.5 * PR.cl((60 - RH) / 35))
    ga = ga * LAND * (0.25 + 0.75 * PR.adriatic_side(pts)[:, None])
    M = dict(box=box, u10=qi(U10), v10=qi(V10), lev=PR.lev(ga).T.tolist(), t=np.round(T, 1).T.tolist(), towns=[[nm, x, y] for nm, x, y, i in towns])
elif mp in ('maestrale', 'bora'):
    a1, a2 = ((4.85, 45.76), (9.11, 39.22)) if mp == 'maestrale' else ((15.98, 45.81), (13.77, 45.65))
    pp = F.om_points(ARCH, [a1, a2], {'models': model, 'hourly': 'pressure_msl', **TP}, weight=1.0)
    p3 = [np.nanmean(a(r, 'pressure_msl').reshape(-1, 3), 1) for r in pp]; dP = p3[0] - p3[1]; W10 = g3('wind_speed_10m')
    if mp == 'maestrale':
        lv = PR.dirin(D10, 265, 350) * (0.45 * PR.cl((Gu - 30) / 60) + 0.2 * PR.cl((W10 - 20) / 45) + 0.35 * PR.cl((dP[None, :] - 3) / 10))
        M = dict(box=box, u10=qi(U10), v10=qi(V10), lev=PR.lev(lv).T.tolist(), g=qi(Gu), towns=[[nm, x, y] for nm, x, y, i in towns])
    else:
        lv = PR.dirin(D10, 20, 110) * (0.45 * PR.cl((Gu - 30) / 70) + 0.2 * PR.cl((W10 - 20) / 50) + 0.35 * PR.cl((dP[None, :] - 1) / 8))
        M = dict(box=box, u10=qi(U10), v10=qi(V10), lev=PR.lev(lv).T.tolist(), dark=((CC >= 60) | (P3 >= 0.2)).astype(int).T.tolist(), g=qi(Gu), towns=[[nm, x, y] for nm, x, y, i in towns])
    print('[case]', mp, 'raffica max', int(np.nanmax(Gu)), 'km/h · differenza di pressione max', round(float(np.nanmax(dP)), 1), 'hPa · celle', int((lv > 0.25).sum()), flush=True)
else:   # föhn: pressure difference across the Alps (Zurich - Lugano/Milan) from the same archive
    pp = F.om_points(ARCH, [(8.55, 47.38), (9.0, 45.6)], {'models': model, 'hourly': 'pressure_msl', **TP}, weight=1.0)
    p3 = [np.nanmean(a(r, 'pressure_msl').reshape(-1, 3), 1) for r in pp]; dP = p3[0] - p3[1]
    RH = PR.rh(T, Td); fo = PR.dirin(D10, 290, 40) * (0.35 * PR.cl((Gu - 20) / 45) + 0.35 * PR.cl((55 - RH) / 35) + 0.3 * PR.cl((dP[None, :] - 2) / 6))
    fo = fo * LAND * (np.array([y for x, y in pts])[:, None] < 46.55)
    M = dict(box=box, u10=qi(U10), v10=qi(V10), lev=PR.lev(fo).T.tolist(), t=np.round(T, 1).T.tolist(), towns=[[nm, x, y] for nm, x, y, i in towns])
    print('[case] differenza di pressione nord-sud delle Alpi max', round(float(np.nanmax(dP)), 1), 'hPa · celle con föhn', int((fo > 0.25).sum()), flush=True)
src = {'cerra': 'rianalisi CERRA (Copernicus, 5 km)', 'ecmwf_ifs': 'analisi ECMWF IFS (9 km)', 'era5': 'rianalisi ERA5 (Copernicus, 25 km)'}[model]
save_case(M, times, src, SST if mp == 'ase' else None)
print('[case] nuvole max', int(np.nanmax(CC)), '% · neve max', round(float(np.nanmax(SN)), 1), 'cm/3h · mare', round(SST, 1), '°C', flush=True)

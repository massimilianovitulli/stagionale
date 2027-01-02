#!/usr/bin/env python3
"""Seasonal outlook of the months ahead as probabilities, from the Copernicus C3S multi-system (8 centres, about 500 members, 1 degree, whole world): branch 'stagione'.
Each centre: monthly anomalies of its members against its own past forecasts (1993-2016), moved to the usual values of 1991-2020 with ERA5. Classes: the lower, middle and upper third of the years 1991-2020 (ERA5, spread of the monthly means).
Probability of the multi-model = mean of the probabilities of the centres, one centre one vote. Needs CDSAPI_KEY.  python stag_c3s.py OUT"""
import os, sys, json, time, datetime as dt, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import c3s
from PIL import Image
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True); C = {'ecmwf': 'ECMWF', 'ukmo': 'Met Office', 'meteo_france': 'Météo-France', 'dwd': 'DWD', 'cmcc': 'CMCC', 'ncep': 'NOAA', 'jma': 'JMA', 'eccc': 'ECCC', 'bom': 'BoM'}
CW = np.cos(np.radians(np.arange(90, -91, -1.)))[:, None] * np.ones(360); V = ['2m_temperature_anomaly', 'total_precipitation_anomalous_rate_of_accumulation', 'mean_sea_level_pressure_anomaly']; LA, LO = np.arange(90, -91, -1.), np.arange(-180, 180, 1.)
def log(*a): print('[stagione]', *a, flush=True)
def read(f):
    """{'t','p','m': (members, months, 181, 360)} north first, from 180 W"""
    import eccodes; D = {}
    with open(f, 'rb') as h:
        while (g := eccodes.codes_grib_new_from_file(h)) is not None:
            q = lambda k: eccodes.codes_get(g, k); n = q('shortName'); eccodes.codes_set(g, 'missingValue', 1e20); v = eccodes.codes_get_values(g).reshape(q('Nj'), q('Ni')).astype(np.float32); v[v > 1e19] = np.nan
            l0 = q('longitudeOfFirstGridPointInDegrees'); u = q('units'); k = 'p' if 'm s' in u else 'm' if u.startswith('Pa') else 't'; lead = q('forecastMonth') if eccodes.codes_is_defined(g, 'forecastMonth') else q('stepRange')
            la0 = q('latitudeOfFirstGridPointInDegrees')
            if v.shape == (180, 360): v = np.concatenate([v[:1], (v[1:] + v[:-1]) / 2, v[-1:]], 0); v = (v + np.roll(v, 1, 1)) / 2; l0 = round(l0 - .5)      # half-degree centres
            if la0 < 0: v = v[::-1]
            v = np.roll(v, int(round((l0 + 180) % 360)), 1); D.setdefault(k, {}).setdefault((q('dataDate'), q('number')), {})[lead] = v; eccodes.codes_release(g)
    o = {}
    for k, M in D.items():
        L = sorted({l for m in M.values() for l in m}, key=lambda x: int(str(x).split('-')[-1])); full = [m for m in M.values() if len(m) == len(L)]; o[k] = np.stack([[m[l] for l in L] for m in full])
    return o
def era5():
    """usual spread of the monthly means 1991-2020 and the difference between the periods 1991-2020 and 1993-2016, by calendar month"""
    p = os.path.join(OUT, 'era5.npz')
    if os.path.exists(p): return dict(np.load(p))
    import cdsapi, eccodes; f = '/tmp/e5.grib'; c = cdsapi.Client(url=c3s.URL, key=c3s.KEY, quiet=True)
    c.retrieve('reanalysis-era5-single-levels-monthly-means', {'product_type': ['monthly_averaged_reanalysis'], 'variable': ['2m_temperature', 'total_precipitation', 'mean_sea_level_pressure'], 'year': [str(y) for y in range(1991, 2021)], 'month': [f'{m:02d}' for m in range(1, 13)], 'time': ['00:00'], 'data_format': 'grib', 'download_format': 'unarchived', 'grid': [1, 1]}, f)
    A = {}
    with open(f, 'rb') as h:
        while (g := eccodes.codes_grib_new_from_file(h)) is not None:
            q = lambda k: eccodes.codes_get(g, k); v = eccodes.codes_get_values(g).reshape(q('Nj'), q('Ni')).astype(np.float32); d = q('dataDate'); A.setdefault({'2t': 't', 'tp': 'p', 'msl': 'm'}[q('shortName')], {})[(d // 10000, d // 100 % 100)] = np.roll(v, int(round((q('longitudeOfFirstGridPointInDegrees') + 180) % 360)), 1); eccodes.codes_release(g)
    o = {}
    for k, D in A.items():      # the date of the rain is that of the forecast behind it, one day before: the months are counted in order
        K = sorted(D); assert len(K) == 360, (k, len(K), K[:2]); a = np.stack([D[q] for q in K]).reshape(30, 12, *D[K[0]].shape) * (1000 if k == 'p' else .01 if k == 'm' else 1)      # mm a day, hPa
        o[k + 'm'] = a.mean(0); o[k + 'd'] = a.mean(0) - a[2:26].mean(0); b = np.sort(a, 0); w = np.stack([np.sort(a[:, [(m - 1) % 12, m, (m + 1) % 12]] - a.mean(0)[None][:, [(m - 1) % 12, m, (m + 1) % 12]], None).reshape(90, 181, 360) if False else np.sort((a[:, [(m - 1) % 12, m, (m + 1) % 12]] - a.mean(0)[None][:, [(m - 1) % 12, m, (m + 1) % 12]]).reshape(90, 181, 360), 0) for m in range(12)])
        o[k + 'lo'], o[k + 'hi'] = w[:, 30], w[:, 59]; o[k + 's'] = w.std(1)      # the limits of the three thirds, from three months together (90 values)
    o = {k: v.astype(np.float32) for k, v in o.items()}; np.savez_compressed(p, **o); log('ERA5', os.path.getsize(p) // 1024, 'kB'); return o
def pic(n, *ch): a = np.stack(ch, -1) if len(ch) > 1 else ch[0]; Image.fromarray(np.clip(np.round(np.nan_to_num(a)), 0, 255).astype(np.uint8)).save(f'{OUT}/{n}.webp', lossless=True, quality=60, method=6)
def main():
    import cdsapi; now = dt.date.today(); y, m = now.year, now.month
    if now.day < 13: y, m = (y, m - 1) if m > 1 else (y - 1, 12)
    init = f'{y}-{m:02d}'; ip = f'{OUT}/index.json'; old = json.load(open(ip)) if os.path.exists(ip) else {}
    if old.get('init') != init: old = {'init': init, 'c': {}}; [os.remove(f'{OUT}/{f}') for f in os.listdir(OUT) if f.endswith(('.webp', '.npy'))]
    todo = [c for c in C if c not in old['c']]
    if not todo: log('già fatto'); open('/tmp/stag_new', 'w').write(''); return
    E = era5(); cl = cdsapi.Client(url=c3s.URL, key=c3s.KEY, quiet=True); c3s.cleanup(); t0 = time.time(); c3s.CENTRES.setdefault('ecmwf', ['51', '6']); c3s.CENTRES.setdefault('bom', ['2', '1'])
    MM = [(m - 1 + k) % 12 for k in range(6)]
    for c in todo:
        if time.time() - t0 > 200 * 60: log('tempo finito, il resto al prossimo giro'); break
        for sy in c3s.systems(c, y, m)[:3]:
            f = f'/tmp/s_{c}.grib'; b = {'originating_centre': c, 'system': str(sy), 'variable': V, 'product_type': ['monthly_mean'], 'year': [str(y)], 'month': [f'{m:02d}'], 'leadtime_month': [str(k) for k in range(1, 7)], 'data_format': 'grib'}
            if not (c3s.get(cl, c3s.DS, b, f, f'{c} {sy}') or c3s.get(cl, c3s.DS, {**b, 'leadtime_month': ['1', '2', '3', '4', '5']}, f, f'{c} {sy} 5 mesi')): continue
            try: D = read(f); os.remove(f)
            except Exception as e: log(c, 'non leggibile', repr(e)[:200]); continue
            if not all(k in D for k in 'tpm') or D['t'].shape[2:] != (181, 360): log(c, 'incompleto', {k: v.shape for k, v in D.items()}); continue
            n, L = D['t'].shape[:2]; Q = np.zeros((3, 2, L, 181, 360), np.float32); A = np.zeros((3, L, 181, 360), np.float32)
            for i, (k, u) in enumerate((('t', 1), ('p', 86400e3), ('m', .01))):
                for l in range(min(L, D[k].shape[1])):
                    a = D[k][:, l] * u - E[k + 'd'][MM[l]]; Q[i, 0, l] = (a > E[k + 'hi'][MM[l]]).mean(0); Q[i, 1, l] = (a < E[k + 'lo'][MM[l]]).mean(0); A[i, l] = a.mean(0)
            np.save(f'{OUT}/q_{c}.npy', np.round(Q * 250).astype(np.uint8)); 
            for l in range(1, L):      # the pictures of this model: mean anomaly of temperature (red), rain % of usual (green), pressure (blue)
                pr = np.clip(1 + A[1, l] / np.maximum(E['pm'][MM[l]], .1), 0, 2.5); pic(f'{c}_{l}', np.clip(128 + A[0, l] * 20, 1, 255), np.clip(pr * 100, 0, 250), np.clip(128 + A[2, l] * 10, 1, 255))
            np.save(f'{OUT}/m_{c}.npy', (D['m'][:, 1:, 10:61:5, 100:221:10] * .01 - E['md'][MM[1:L]][None][:, :, 10:61:5, 100:221:10]).astype(np.float16))      # pressure of the members, 80N-30N, 80W-40E, for the regimes
            old['c'][c] = {'n': int(n), 's': str(sy), 'L': int(L), 'nm': C[c]}; log(c, sy, n, 'membri', L, 'mesi, mondo mese 2', round(float(A[0, 1].mean()), 2), '°C'); json.dump(old, open(ip, 'w')); break
    if not old['c']: sys.exit(1)
    # ---- all the centres together
    Q = {c: np.load(f'{OUT}/q_{c}.npy') / 250. for c in old['c']}; R = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'pipeline', 'static', 'regimi.npz')); old['m'] = []
    for l in range(1, 6):
        X = [q[:, :, l] for q in Q.values() if q.shape[2] > l]
        if not X: continue
        q = np.mean(X, 0); mo = MM[l]
        dry = (E['pm'][mo] < .15) * 255.      # less than about 5 mm in the whole month as a rule: wetter or drier than usual means nothing there
        for i, k in enumerate('tpm'): pic(f'{k}_{l}', q[i, 0] * 250, q[i, 1] * 250, dry if k == 'p' else np.zeros_like(dry))
        g = 'w' if mo + 1 in (10, 11, 12, 1, 2, 3) else 's'; cen = R[g + '_cen']; w = R['wt']; F = []
        for c in old['c']:
            a = np.load(f'{OUT}/m_{c}.npy').astype(np.float32)
            if a.shape[1] >= l: x = (np.asarray(Image.open(f'{OUT}/{c}_{l}.webp').convert('RGB'))[..., 2].astype(float) - 128) / 10; a[:, l - 1] -= float((x * CW).sum() / CW.sum())      # the air does not grow: the mean pressure of the world stays the same (BoM had it 0.7 hPa too low, January 2027)
            if a.shape[1] < l: continue
            a = a[:, l - 1][:, ::-1].reshape(len(a), -1); r = (a * w) @ (cen * w).T / (np.linalg.norm(a * w, axis=1)[:, None] * np.linalg.norm(cen * w, axis=1)[None]); z = r.argmax(1); z[r.max(1) < .3] = 4; F.append(np.bincount(z, minlength=5) / len(z)); old['c'][c].setdefault('r', {})[str(l)] = [round(float(x), 3) for x in F[-1]]
        yy = y + (m - 1 + l) // 12; old['m'].append({'l': l, 'y': yy, 'm': mo + 1, 'g': g, 'r': [round(float(x), 3) for x in np.mean(F, 0)], 'f': [round(float(x), 3) for x in R[g + '_F30'][mo]], 'n': len(X), 'N': int(sum(old['c'][c]['n'] for c in old['c']))}); log(old['m'][-1])
    old['made'] = int(time.time() * 1000); json.dump(old, open(ip, 'w'), separators=(',', ':')); open('/tmp/stag_new', 'w').write('1')
if __name__ == '__main__': main()

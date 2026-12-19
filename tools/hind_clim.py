"""One-off: ERA5 monthly means 1991-2020 on the hindcast grid (1°, lon -40..45, lat 25..72) for z500, z850 (m), t850, t2m (°C)
and tp (mm/day) -> pipeline/static/hind_clim.npz [var, month, lat, lon]. Anomalies and pattern correlations are computed against it.
Needs the secret CDS_API_KEY."""
import os, re, json, time, urllib.request, numpy as np, cdsapi, eccodes
URL, KEY = 'https://cds.climate.copernicus.eu/api', os.environ['CDSAPI_KEY']
OUT = 'pipeline/static/hind_clim.npz'
c = cdsapi.Client(url=URL, key=KEY, quiet=True)
LAT = np.arange(25, 72.001, 1.0); LON = np.arange(-40, 45.001, 1.0)
AREA = [72, -40, 25, 45]
def get(ds, req, path):
    for k in range(30):
        try: c.retrieve(ds, req, path); return path
        except Exception as e:
            print('errore', k, str(e)[:300], flush=True)
            if 'queued' in str(e).lower(): time.sleep(300); continue
            if k >= 3: raise
            time.sleep(60)
    raise RuntimeError('CDS: richiesta non riuscita dopo tutti i tentativi')
def read(path, acc):
    with open(path, 'rb') as fh:
        while True:
            g = eccodes.codes_grib_new_from_file(fh)
            if g is None: break
            k = lambda n: eccodes.codes_get(g, n)
            sn, lev, mon = k('shortName'), k('level'), int(str(k('dataDate'))[4:6])
            ni, nj = k('Ni'), k('Nj'); v = eccodes.codes_get_values(g).reshape(nj, ni)
            la = np.linspace(k('latitudeOfFirstGridPointInDegrees'), k('latitudeOfLastGridPointInDegrees'), nj); lo = np.linspace(k('longitudeOfFirstGridPointInDegrees'), k('longitudeOfLastGridPointInDegrees'), ni)
            lo = np.where(lo > 180, lo - 360, lo); v = v[np.argsort(la)][:, np.argsort(lo)]
            name = {('z', 500): 'z500', ('z', 850): 'z850', ('t', 850): 't850', ('2t', 0): 't2m', ('tp', 0): 'tp'}.get((sn, lev if sn in ('z', 't') else 0))
            eccodes.codes_release(g)
            if not name: continue
            if name in ('z500', 'z850'): v = v / 9.80665
            elif name in ('t850', 't2m'): v = v - 273.15
            elif name == 'tp': v = v * 1000
            acc.setdefault(name, {}).setdefault(mon, []).append(v)
import sys
PARTS = 'pipeline/static/clim_parts'; os.makedirs(PARTS, exist_ok=True)
V = ['z500', 'z850', 't850', 't2m', 'tp']
def part(y0, kind):
    fn = f'{PARTS}/hind_{kind}_{y0}.npz'
    if os.path.exists(fn): print('già presente', fn); return
    acc = {}; yrs = [str(y) for y in range(y0, y0 + 10)]
    base = dict(product_type=['monthly_averaged_reanalysis'], year=yrs, month=[f'{m:02d}' for m in range(1, 13)], time=['00:00'], area=AREA, grid=[1.0, 1.0], data_format='grib')
    if kind == 'pl': read(get('reanalysis-era5-pressure-levels-monthly-means', dict(base, variable=['geopotential', 'temperature'], pressure_level=['500', '850']), f'/tmp/pl_{y0}.grib'), acc)
    else: read(get('reanalysis-era5-single-levels-monthly-means', dict(base, variable=['2m_temperature', 'total_precipitation']), f'/tmp/sl_{y0}.grib'), acc)
    np.savez_compressed(fn, **{f'{v}_{m}': np.mean(acc[v][m], 0).astype(np.float32) for v in acc for m in acc[v]}, n=len(yrs)); print('scritto', fn, flush=True)
def combine():
    P = {(k, y): f'{PARTS}/hind_{k}_{y}.npz' for k in ('pl', 'sl') for y in (1991, 2001, 2011)}
    if not all(os.path.exists(p) for p in P.values()): print('mancano parti:', [p for p in P.values() if not os.path.exists(p)]); return
    Z = [np.load(p) for p in P.values()]
    C = np.stack([np.stack([np.mean([z[f'{v}_{m}'] for z in Z if f'{v}_{m}' in z.files], 0) for m in range(1, 13)]) for v in V]).astype(np.float32)
    np.savez_compressed(OUT, c=C, vars=np.array(V), lat=LAT, lon=LON); print('climatologia completa', C.shape)
if len(sys.argv) > 2: part(int(sys.argv[1]), sys.argv[2])
combine()

"""One-off: ERA5 monthly mean 2 m temperature 1991-2020 on a 0.5° global grid, plus the ERA5 orography (m) at the same grid
-> pipeline/static/t2m_clim05.npz (t[12, 361, 720] °C, z, lat 90..-90, lon 0..359.5), for the global anomaly of the globe.
Needs the secret CDS_API_KEY."""
import os, time, numpy as np, cdsapi, eccodes
OUT = 'pipeline/static/t2m_clim05.npz'
c = cdsapi.Client(url='https://cds.climate.copernicus.eu/api', key=os.environ['CDSAPI_KEY'], quiet=True)
DS = 'reanalysis-era5-single-levels-monthly-means'
def get(req, path):
    for k in range(30):
        try: c.retrieve(DS, req, path); return path
        except Exception as e:
            print('errore', k, str(e)[:300], flush=True)
            if 'queued' in str(e).lower(): time.sleep(300); continue
            if k >= 3: raise
            time.sleep(60)
    raise RuntimeError('CDS: richiesta non riuscita dopo tutti i tentativi')
acc = {m: [] for m in range(1, 13)}; Z = None
def read(path):
    global Z
    with open(path, 'rb') as fh:
        while True:
            g = eccodes.codes_grib_new_from_file(fh)
            if g is None: break
            sn = eccodes.codes_get(g, 'shortName'); mon = int(str(eccodes.codes_get(g, 'dataDate'))[4:6]); v = eccodes.codes_get_values(g).reshape(eccodes.codes_get(g, 'Nj'), eccodes.codes_get(g, 'Ni'))
            la0 = eccodes.codes_get(g, 'latitudeOfFirstGridPointInDegrees'); eccodes.codes_release(g)
            if la0 < 0: v = v[::-1]
            if sn == '2t': acc[mon].append((v - 273.15).astype(np.float32))
            elif sn == 'z': Z = (v / 9.80665).astype(np.float32)
import sys
PARTS = 'pipeline/static/clim_parts'; os.makedirs(PARTS, exist_ok=True)
base = dict(product_type=['monthly_averaged_reanalysis'], month=[f'{m:02d}' for m in range(1, 13)], time=['00:00'], grid=[0.5, 0.5], data_format='grib')
if len(sys.argv) > 1:
    y0 = sys.argv[1]; fn = f'{PARTS}/t05_{y0}.npz'
    if not os.path.exists(fn):
        if y0 == 'z': read(get(dict(base, variable=['geopotential'], year=['2020'], month=['01']), '/tmp/z.grib')); np.savez_compressed(fn, z=Z)
        else: read(get(dict(base, variable=['2m_temperature'], year=[str(y) for y in range(int(y0), int(y0) + 10)]), f'/tmp/t_{y0}.grib')); np.savez_compressed(fn, t=np.stack([np.mean(acc[m], 0) for m in range(1, 13)]).astype(np.float16))
        print('scritto', fn, flush=True)
P = [f'{PARTS}/t05_{y}.npz' for y in ('1991', '2001', '2011', 'z')]
if all(os.path.exists(p) for p in P):
    T = np.mean([np.load(p)['t'].astype(np.float32) for p in P[:3]], 0); Z = np.load(P[3])['z']
    np.savez_compressed(OUT, t=T.astype(np.float16), z=Z, lat=90 - 0.5 * np.arange(T.shape[1]), lon=0.5 * np.arange(T.shape[2]), src='era5'); print('climatologia 0.5° completa', T.shape)
else: print('mancano', [p for p in P if not os.path.exists(p)])

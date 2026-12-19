"""One-off: ERA5 monthly mean 2 m temperature 1991-2020 on a 0.5° global grid, plus the ERA5 orography (m) at the same grid
-> pipeline/static/t2m_clim05.npz (t[12, 361, 720] °C, z, lat 90..-90, lon 0..359.5), for the global anomaly of the globe.
Needs the secret CDS_API_KEY."""
import os, time, numpy as np, cdsapi, eccodes
OUT = 'pipeline/static/t2m_clim05.npz'
if os.path.exists(OUT): print('già presente'); raise SystemExit(0)
c = cdsapi.Client(url='https://cds.climate.copernicus.eu/api', key=os.environ['CDSAPI_KEY'], quiet=True)
DS = 'reanalysis-era5-single-levels-monthly-means'
def get(req, path):
    for k in range(20):
        try: c.retrieve(DS, req, path); return path
        except Exception as e:
            print('errore', k, str(e)[:300], flush=True)
            if 'queued' in str(e).lower(): time.sleep(150); continue
            if k >= 3: raise
            time.sleep(60)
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
base = dict(product_type=['monthly_averaged_reanalysis'], month=[f'{m:02d}' for m in range(1, 13)], time=['00:00'], grid=[0.5, 0.5], data_format='grib')
for y0 in (1991, 2001, 2011):
    read(get(dict(base, variable=['2m_temperature'], year=[str(y) for y in range(y0, y0 + 10)]), f'/tmp/t_{y0}.grib')); print('decennio', y0, sum(len(v) for v in acc.values()), flush=True)
read(get(dict(base, variable=['geopotential'], year=['2020'], month=['01']), '/tmp/z.grib'))
T = np.stack([np.mean(acc[m], 0) for m in range(1, 13)]).astype(np.float32)
print('forma', T.shape, Z.shape)
np.savez_compressed(OUT, t=T.astype(np.float16), z=Z, lat=90 - 0.5 * np.arange(T.shape[1]), lon=0.5 * np.arange(T.shape[2]), src='era5')

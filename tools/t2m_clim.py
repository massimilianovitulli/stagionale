"""One-off: ERA5 monthly mean 2 m temperature 1991–2020 on a 2.5° global grid, plus the ERA5 orography at the same grid
-> pipeline/static/t2m_clim.npz (used for the world temperature anomalies on the globe in the Home).
Split in small requests (one per decade, orography apart) so each CDS job stays light; on a failed job the CDS reason is printed."""
import os, re, json, urllib.request, numpy as np, cdsapi, cfgrib
URL, KEY = 'https://cds.climate.copernicus.eu/api', os.environ['CDSAPI_KEY']
c = cdsapi.Client(url=URL, key=KEY, quiet=True)
DS = 'reanalysis-era5-single-levels-monthly-means'
def why(e):
    m_ = re.search(r'jobs/([0-9a-f-]{36})', str(e))
    if not m_: return ''
    for suffix in ('/results', '?log=true&request=true'):
        try: return urllib.request.urlopen(urllib.request.Request(f'{URL}/retrieve/v1/jobs/{m_.group(1)}{suffix}', headers={'PRIVATE-TOKEN': KEY}), timeout=60).read().decode()[:1500]
        except urllib.error.HTTPError as h: txt = h.read().decode()[:1500]; print('  dettaglio:', txt)
        except Exception as x: print('  dettaglio non leggibile', x)
    return ''
def get(req, path):
    for k in range(3):
        try: c.retrieve(DS, req, path); return path
        except Exception as e: print('[t2m] errore', k, str(e)[:200]); print('[t2m]', why(e))
    raise SystemExit('richiesta fallita: ' + json.dumps(req)[:300])
base = {'product_type': ['monthly_averaged_reanalysis'], 'month': [f'{m:02d}' for m in range(1, 13)], 'time': ['00:00'], 'grid': ['2.5', '2.5'], 'data_format': 'grib', 'download_format': 'unarchived'}
T = []
for y0 in (1991, 2001, 2011):
    p = get(dict(base, variable=['2m_temperature'], year=[str(y) for y in range(y0, y0 + 10)]), f'/tmp/t{y0}.grib')
    d = cfgrib.open_dataset(p, backend_kwargs={'indexpath': ''}); v = [k for k in d.data_vars][0]; T.append(d[v]); print('[t2m] decennio', y0, d[v].shape, flush=True)
p = get(dict(base, variable=['geopotential'], year=['2020'], month=['01']), '/tmp/z.grib')
dz = cfgrib.open_dataset(p, backend_kwargs={'indexpath': ''}); Z = dz[[k for k in dz.data_vars][0]]
import xarray as xr
T = xr.concat(T, dim='time')
mon = (T['time'].values.astype('datetime64[M]').astype(int) % 12)
clim = np.array([T.values[mon == m].mean(0) for m in range(12)]) - 273.15
z = (Z.values[0] if Z.values.ndim == 3 else Z.values) / 9.80665
np.savez_compressed('pipeline/static/t2m_clim.npz', t=clim.astype(np.float32), z=z.astype(np.float32), lat=T.latitude.values.astype(np.float32), lon=T.longitude.values.astype(np.float32))
print('climatologia T2m', clim.shape, 'gennaio Roma circa', round(float(clim[0][list(T.latitude.values).index(42.5)][list(T.longitude.values).index(12.5)]), 1))

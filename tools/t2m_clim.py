"""One-off: ERA5 monthly mean 2 m temperature 1991–2020 on a 2.5° global grid, plus the ERA5 orography at the same grid
-> pipeline/static/t2m_clim.npz (used for the world temperature anomalies on the globe in the Home)."""
import os, numpy as np, cdsapi, cfgrib
c = cdsapi.Client(url='https://cds.climate.copernicus.eu/api', key=os.environ['CDSAPI_KEY'], quiet=True)
c.retrieve('reanalysis-era5-single-levels-monthly-means', {'product_type': ['monthly_averaged_reanalysis'], 'variable': ['2m_temperature', 'geopotential'],
           'year': [str(y) for y in range(1991, 2021)], 'month': [f'{m:02d}' for m in range(1, 13)], 'time': ['00:00'], 'grid': [2.5, 2.5], 'data_format': 'grib'}, '/tmp/t.grib')
ds = cfgrib.open_datasets('/tmp/t.grib', backend_kwargs={'indexpath': ''})
T = Z = None
for d in ds:
    for v in d.data_vars:
        if v in ('t2m', '2t'): T = d[v]
        if v == 'z': Z = d[v]
mon = (T['time'].values.astype('datetime64[M]').astype(int) % 12)
clim = np.array([T.values[mon == m].mean(0) for m in range(12)]) - 273.15
z = (Z.values[0] if Z.values.ndim == 3 else Z.values) / 9.80665
np.savez_compressed('pipeline/static/t2m_clim.npz', t=clim.astype(np.float32), z=z.astype(np.float32), lat=T.latitude.values.astype(np.float32), lon=T.longitude.values.astype(np.float32))
print('climatologia T2m', clim.shape, 'gennaio Roma circa', round(float(clim[0][list(T.latitude.values).index(42.5)][list(T.longitude.values).index(12.5)]), 1))

"""One-off: ERA5 monthly polar-cap geopotential height (65–90°N) 1991–2020 per pressure level -> pipeline/static/nam_clim.json
(climatology and inter-annual standard deviation used to standardise the Northern Annular Mode, NAM ≈ −standardised polar-cap height)."""
import os, json, numpy as np, cdsapi, cfgrib
LEV = [1000, 925, 850, 700, 500, 300, 250, 200, 150, 100, 70, 50, 30, 20, 10]
c = cdsapi.Client(url='https://cds.climate.copernicus.eu/api', key=os.environ['CDSAPI_KEY'], quiet=True)
c.retrieve('reanalysis-era5-pressure-levels-monthly-means', {'product_type': ['monthly_averaged_reanalysis'], 'variable': ['geopotential'], 'pressure_level': [str(l) for l in LEV],
           'year': [str(y) for y in range(1991, 2021)], 'month': [f'{m:02d}' for m in range(1, 13)], 'time': ['00:00'], 'area': [90, -180, 65, 180], 'grid': [2.5, 2.5], 'data_format': 'grib'}, '/tmp/z.grib')
d = cfgrib.open_datasets('/tmp/z.grib', backend_kwargs={'indexpath': ''})[0]; z = d[list(d.data_vars)[0]] / 9.80665           # m
w = np.cos(np.radians(z.latitude.values)); pch = (z * w[:, None]).sum(('latitude', 'longitude')) / (w.sum() * z.longitude.size)
t = pch['time'].values; mon = (t.astype('datetime64[M]').astype(int) % 12) + 1
lv = [int(x) for x in pch['isobaricInhPa'].values]
out = {'levels': lv, 'mean': {}, 'std': {}}
for i, l in enumerate(lv):
    v = pch.values[:, i] if pch.dims[0] == 'time' else pch.values[i]
    out['mean'][str(l)] = [round(float(v[mon == m].mean()), 1) for m in range(1, 13)]
    out['std'][str(l)] = [round(float(v[mon == m].std()), 1) for m in range(1, 13)]
json.dump(out, open('pipeline/static/nam_clim.json', 'w')); print('livelli', lv, '10 hPa gennaio', out['mean'].get('10', [None])[0], '±', out['std'].get('10', [None])[0])

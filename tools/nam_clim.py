"""One-off: ERA5 monthly polar-cap geopotential height (65–90°N) 1991–2020 per pressure level -> pipeline/static/nam_clim.json
(climatology and inter-annual standard deviation used to standardise the Northern Annular Mode, NAM ≈ −standardised polar-cap height)."""
import os, re, json, urllib.request, numpy as np, cdsapi, cfgrib
LEV = [1000, 925, 850, 700, 500, 300, 250, 200, 150, 100, 70, 50, 30, 20, 10]
URL, KEY = 'https://cds.climate.copernicus.eu/api', os.environ['CDSAPI_KEY']
c = cdsapi.Client(url=URL, key=KEY, quiet=True)
DS = 'reanalysis-era5-pressure-levels-monthly-means'
def why(e):
    m_ = re.search(r'jobs/([0-9a-f-]{36})', str(e))
    if not m_: return ''
    for suffix in ('/results', '?log=true&request=true'):
        try: return urllib.request.urlopen(urllib.request.Request(f'{URL}/retrieve/v1/jobs/{m_.group(1)}{suffix}', headers={'PRIVATE-TOKEN': KEY}), timeout=60).read().decode()[:1500]
        except urllib.error.HTTPError as h: return h.read().decode()[:1500]
        except Exception as x: print('  dettaglio non leggibile', x)
    return ''
def cleanup():
    """delete our own ERA5 monthly-means jobs still waiting in the CDS queue (left by cancelled runs): the queue per dataset is limited"""
    try: jobs = json.loads(urllib.request.urlopen(urllib.request.Request(f'{URL}/retrieve/v1/jobs?limit=100', headers={'PRIVATE-TOKEN': KEY}), timeout=60).read()).get('jobs', [])
    except Exception as e: print('[nam] elenco richieste non letto', e); return
    n = 0
    for j in jobs:
        if j.get('status') in ('accepted', 'running') and j.get('processID') == DS:
            try: urllib.request.urlopen(urllib.request.Request(f"{URL}/retrieve/v1/jobs/{j['jobID']}", headers={'PRIVATE-TOKEN': KEY}, method='DELETE'), timeout=60); n += 1
            except Exception as e: print('[nam] non cancellata', j.get('jobID'), e)
    print('[nam] richieste vecchie cancellate:', n, flush=True)
def get(req, path):
    import time
    for k in range(14):
        try: c.retrieve(DS, req, path); return path
        except Exception as e:
            w = why(e)
            if 'Maximum number queued' in w or 'Maximum number queued' in str(e): print('[nam] coda piena, attendo', flush=True); time.sleep(150); continue
            print('[nam] errore', k, str(e)[:200]); print('[nam]', w)
            if k >= 3: break
    raise SystemExit('richiesta fallita: ' + json.dumps(req)[:300])
cleanup()
_old = 'pipeline/static/nam_clim.json'
if os.path.exists(_old) and json.load(open(_old)).get('src') == 'era5': print('[nam] climatologia ERA5 già presente'); raise SystemExit(0)
NIGHT = os.environ.get('GITHUB_EVENT_NAME') == 'schedule'
import xarray as xr
SRC = 'era5'
try:
    if os.environ.get('NAM_SKIP_CDS'): raise SystemExit('saltato su richiesta')
    parts = []
    for y0 in (1991, 2001, 2011):
        p_ = get({'product_type': ['monthly_averaged_reanalysis'], 'variable': ['geopotential'], 'pressure_level': [str(l) for l in LEV], 'year': [str(y) for y in range(y0, y0 + 10)],
                  'month': [f'{m:02d}' for m in range(1, 13)], 'time': ['00:00'], 'area': [90, -180, 65, 180], 'grid': ['2.5', '2.5'], 'data_format': 'grib', 'download_format': 'unarchived'}, f'/tmp/z{y0}.grib')
        d = cfgrib.open_datasets(p_, backend_kwargs={'indexpath': ''})[0]; parts.append(d[list(d.data_vars)[0]]); print('[nam] decennio', y0, flush=True)
    z = xr.concat(parts, dim='time') / 9.80665           # m
except SystemExit as e:
    print('[nam] Copernicus non disponibile:', e)
    if NIGHT: raise SystemExit(0)
    SRC = 'ncep'   # fallback: NCEP/NCAR reanalysis monthly geopotential height from NOAA PSL (public domain)
    UA = {'User-Agent': 'Mozilla/5.0 (SeasonWeatherz; github.com/massimilianovitulli/stagionale)'}
    for url in ('https://psl.noaa.gov/thredds/fileServer/Datasets/ncep.reanalysis.derived/pressure/hgt.mon.mean.nc', 'https://psl.noaa.gov/thredds/fileServer/Datasets/ncep.reanalysis/Monthlies/pressure/hgt.mon.mean.nc'):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=600) as r: open('/tmp/hgt.nc', 'wb').write(r.read())
            print('[nam] NOAA PSL', url, flush=True); break
        except Exception as x: print('[nam] non scaricato', url, x)
    else: raise SystemExit('nessuna fonte disponibile')
    h = xr.open_dataset('/tmp/hgt.nc')['hgt']
    h = h.sel(time=slice('1991-01-01', '2020-12-31')).sel(level=[l for l in LEV if l in h.level.values])
    h = h.where(h.lat >= 65, drop=True)
    z = h.rename({'lat': 'latitude', 'lon': 'longitude', 'level': 'isobaricInhPa'}).transpose('time', 'isobaricInhPa', 'latitude', 'longitude')
w = xr.DataArray(np.cos(np.radians(z.latitude.values)), dims='latitude', coords={'latitude': z.latitude}); pch = (z * w).sum(('latitude', 'longitude')) / (float(w.sum()) * z.longitude.size)
t = pch['time'].values; mon = (t.astype('datetime64[M]').astype(int) % 12) + 1
lv = [int(x) for x in pch['isobaricInhPa'].values]
out = {'levels': lv, 'mean': {}, 'std': {}, 'src': SRC}
for i, l in enumerate(lv):
    v = pch.values[:, i] if pch.dims[0] == 'time' else pch.values[i]
    out['mean'][str(l)] = [round(float(v[mon == m].mean()), 1) for m in range(1, 13)]
    out['std'][str(l)] = [round(float(v[mon == m].std()), 1) for m in range(1, 13)]
json.dump(out, open('pipeline/static/nam_clim.json', 'w')); print('livelli', lv, '10 hPa gennaio', out['mean'].get('10', [None])[0], '±', out['std'].get('10', [None])[0])

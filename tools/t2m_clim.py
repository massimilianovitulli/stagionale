"""One-off: ERA5 monthly mean 2 m temperature 1991–2020 on a 2.5° global grid, plus the ERA5 orography at the same grid
-> pipeline/static/t2m_clim.npz (used for the world temperature anomalies on the globe in the Home).
Split in small requests (one per decade, orography apart) so each CDS job stays light; on a failed job the CDS reason is printed."""
import os, re, json, urllib.request, numpy as np, cdsapi, cfgrib
URL, KEY = 'https://cds.climate.copernicus.eu/api', os.environ['CDSAPI_KEY']
_old = 'pipeline/static/t2m_clim.npz'
if os.path.exists(_old) and str(np.load(_old).get('src', '')) == 'era5': print('[t2m] climatologia ERA5 già presente: niente da fare'); raise SystemExit(0)
NIGHT = os.environ.get('GITHUB_EVENT_NAME') == 'schedule'   # nightly retry: only Copernicus, never overwrite with NOAA
c = cdsapi.Client(url=URL, key=KEY, quiet=True)
DS = 'reanalysis-era5-single-levels-monthly-means'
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
    except Exception as e: print('[t2m] elenco richieste non letto', e); return
    n = 0
    for j in jobs:
        if j.get('status') in ('accepted', 'running') and j.get('processID') == DS:
            try: urllib.request.urlopen(urllib.request.Request(f"{URL}/retrieve/v1/jobs/{j['jobID']}", headers={'PRIVATE-TOKEN': KEY}, method='DELETE'), timeout=60); n += 1
            except Exception as e: print('[t2m] non cancellata', j.get('jobID'), e)
    print('[t2m] richieste vecchie cancellate:', n, flush=True)
def get(req, path):
    import time
    for k in range(14):
        try: c.retrieve(DS, req, path); return path
        except Exception as e:
            w = why(e)
            if 'Maximum number queued' in w or 'Maximum number queued' in str(e): print('[t2m] coda piena, attendo', flush=True); time.sleep(150); continue
            print('[t2m] errore', k, str(e)[:200]); print('[t2m]', w)
            if k >= 3: break
    raise SystemExit('richiesta fallita: ' + json.dumps(req)[:300])
cleanup()
def psl():
    """fallback without Copernicus: NCEP/NCAR reanalysis long-term monthly means 1991–2020 from NOAA PSL (public domain)"""
    import xarray as xr
    UA = {'User-Agent': 'Mozilla/5.0 (SeasonWeatherz; github.com/massimilianovitulli/stagionale)'}
    def dl(url, out):
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r: open(out, 'wb').write(r.read())
    ok = False
    for url in ('https://psl.noaa.gov/thredds/fileServer/Datasets/ncep.reanalysis.derived/surface_gauss/air.2m.mon.ltm.1991-2020.nc',
                'https://downloads.psl.noaa.gov/Datasets/ncep.reanalysis.derived/surface_gauss/air.2m.mon.ltm.1991-2020.nc',
                'https://psl.noaa.gov/thredds/fileServer/Datasets/ncep.reanalysis2.derived/LTMs/gaussian_grid/air.2m.mon.ltm.1991-2020.nc',
                'https://downloads.psl.noaa.gov/Datasets/ncep.reanalysis/Monthlies/surface_gauss/air.2m.mon.ltm.1991-2020.nc'):
        try: dl(url, '/tmp/air.nc'); print('[t2m] NOAA PSL', url, flush=True); ok = True; break
        except Exception as e: print('[t2m] non scaricato', url, e)
    if not ok: raise SystemExit('climatologia NOAA PSL non disponibile')
    d = xr.open_dataset('/tmp/air.nc', decode_times=False); T = d['air'].values.astype(float); lat = d['lat'].values; lon = d['lon'].values
    if T.ndim == 4: T = T[:, 0]
    if np.nanmean(T) > 100: T = T - 273.15
    lon = np.where(lon > 180, lon - 360, lon); o = np.argsort(lon); T = T[:, :, o]; lon = lon[o]
    z = np.full(T.shape[1:], np.nan, np.float32)
    for url in ('https://psl.noaa.gov/thredds/fileServer/Datasets/ncep.reanalysis/surface_gauss/hgt.sfc.gauss.nc', 'https://downloads.psl.noaa.gov/Datasets/ncep.reanalysis/surface_gauss/hgt.sfc.gauss.nc'):
        try:
            dl(url, '/tmp/hgt.nc'); h = xr.open_dataset('/tmp/hgt.nc', decode_times=False)['hgt'].values.squeeze()
            if h.shape == z.shape: z = h[:, o].astype(np.float32); print('[t2m] orografia', url); break
        except Exception as e: print('[t2m] orografia non scaricata', url, e)
    np.savez_compressed('pipeline/static/t2m_clim.npz', t=T.astype(np.float32), z=z, lat=lat.astype(np.float32), lon=lon.astype(np.float32), src='noaa')
    print('climatologia T2m (NOAA PSL)', T.shape)
try:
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
    np.savez_compressed('pipeline/static/t2m_clim.npz', t=clim.astype(np.float32), z=z.astype(np.float32), lat=T.latitude.values.astype(np.float32), lon=T.longitude.values.astype(np.float32), src='era5')
    print('climatologia T2m', clim.shape, 'gennaio Roma circa', round(float(clim[0][list(T.latitude.values).index(42.5)][list(T.longitude.values).index(12.5)]), 1))
except SystemExit as e:
    print('[t2m] Copernicus non disponibile:', e)
    if NIGHT: raise SystemExit(0)
    psl()

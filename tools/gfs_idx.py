"""Fields for the 'indices on the globe' page (1° grid, row 0 = 90°N, column 0 = 0°E, 360 x 181 PNG, 0 = no data):
- slpa.png  sea-level pressure anomaly now: NOAA GFS (6-hour step of the latest run) minus NCEP/NCAR 1991-2020 monthly mean
            (NOAA PSL), interpolated to today's date.             v -> (v - 1) / 3 - 42 hPa
- olr.png   outgoing long-wave radiation at the top of the atmosphere, GFS 6-hour mean: low values = tall thunderstorm
            clouds (tropical convection, ITCZ, MJO).             v -> v + 79 W/m²
- ssta.png  sea surface temperature anomaly: GFS sea temperature of today (sst.png) minus NOAA OISST 1991-2020 monthly
            mean; land filled with the nearest sea value.                                   v -> (v - 1) / 25 - 5 °C
Runs with the hourly observations but downloads only when a new GFS cycle is out. LIVE/idx.json: metadata."""
import os, sys, json, datetime as dt, urllib.request
import numpy as np
from PIL import Image
LIVE = sys.argv[1] if len(sys.argv) > 1 else '/tmp/live'
UA = {'User-Agent': 'Mozilla/5.0 (SeasonWeatherz; github.com/massimilianovitulli/stagionale)'}
def log(*a): print('[idx]', *a, flush=True)
def get(url, t=180):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=t) as r: return r.read()
now = dt.datetime.now(dt.timezone.utc).replace(minute=0, second=0, microsecond=0)
P = lambda n: os.path.join(LIVE, n)
old = {}
try: old = json.load(open(P('idx.json')))
except Exception: pass
grib = None
for back in range(4, 30, 6):
    cyc = now - dt.timedelta(hours=back); cyc = cyc.replace(hour=cyc.hour // 6 * 6)
    if old.get('run') == cyc.strftime('%Y-%m-%dT%HZ') and old.get('slpa') and old.get('olr') and old.get('ssta'): log('già aggiornati', old['run']); sys.exit(0)
    url = ('https://nomads.ncep.noaa.gov/cgi-bin/filter_gfs_0p25.pl?dir=%2Fgfs.' + cyc.strftime('%Y%m%d') + '%2F' + cyc.strftime('%H') + '%2Fatmos'
           f'&file=gfs.t{cyc:%H}z.pgrb2.0p25.f006&var_PRMSL=on&var_ULWRF=on&lev_mean_sea_level=on&lev_top_of_atmosphere=on')
    try:
        grib = get(url, 120)
        if grib[:4] == b'GRIB': log('GFS', cyc.strftime('%Y-%m-%d %HZ'), '+6 h', len(grib) // 1024, 'kB'); break
        grib = None
    except Exception as e: log('non disponibile', cyc.strftime('%d %HZ'), e)
if not grib: log('nessun file GFS: tengo i precedenti'); sys.exit(0)
open('/tmp/idx.grib2', 'wb').write(grib)
import xarray as xr
from scipy import ndimage
import cfgrib
_DS = cfgrib.open_datasets('/tmp/idx.grib2', backend_kwargs={'indexpath': ''})
log('variabili nel file', [v for d in _DS for v in d.data_vars])
def field(key):
    for d in _DS:
        for v in d.data_vars:
            if key in v.lower() or key in str(d[v].attrs.get('GRIB_shortName', '')).lower(): return d[v].values.astype(np.float32)[::4, ::4]   # 0.25° -> 1°
    raise KeyError(key)
def save(name, v): Image.fromarray(np.clip(v, 0, 255).astype(np.uint8), 'L').save(P(name))
valid = cyc + dt.timedelta(hours=6)
meta = {'time': valid.strftime('%Y-%m-%dT%H:00Z'), 'run': cyc.strftime('%Y-%m-%dT%HZ'), 'w': 360, 'h': 181, 'st': 1, 'lat0': 90, 'lon0': 0}
os.makedirs(LIVE, exist_ok=True)
# --- outgoing long-wave radiation
try:
    olr = field('ulwrf'); save('olr.png', np.where(np.isfinite(olr), np.clip(np.round(olr - 79), 1, 255), 0))
    log('OLR min', int(np.nanmin(olr)), 'max', int(np.nanmax(olr))); meta['olr'] = 1
except Exception as e: log('OLR non disponibile', e)
# --- sea-level pressure anomaly
try:
    slp = field('prmsl') / 100
    cp = '/tmp/slp_ltm.nc'
    if not os.path.exists(cp):
        for url in ('https://psl.noaa.gov/thredds/fileServer/Datasets/ncep.reanalysis.derived/surface/slp.mon.ltm.1991-2020.nc',
                    'https://downloads.psl.noaa.gov/Datasets/ncep.reanalysis.derived/surface/slp.mon.ltm.1991-2020.nc'):
            try: open(cp, 'wb').write(get(url)); break
            except Exception as e: log('clima pressione', url.split('/')[2], e)
    c = xr.open_dataset(cp, decode_times=False)['slp'].values.astype(np.float32)     # 12 x 73 x 144, 90..-90, 0..357.5
    m = valid.month - 1; f = (valid.day - 15) / 30.5; m2 = (m + (1 if f >= 0 else -1)) % 12
    cm = c[m] * (1 - abs(f)) + c[m2] * abs(f)
    from scipy.interpolate import RegularGridInterpolator
    lat2, lon2 = np.linspace(90, -90, 73), np.arange(0, 362.5, 2.5)
    it = RegularGridInterpolator((lat2[::-1], lon2), np.concatenate([cm, cm[:, :1]], 1)[::-1])
    LA, LO = np.meshgrid(np.linspace(90, -90, 181), np.arange(0, 360, 1.0), indexing='ij')
    a = slp - it(np.stack([LA, LO], -1))
    save('slpa.png', np.where(np.isfinite(a), np.clip(np.round((a + 42) * 3) + 1, 1, 255), 0))
    log('anomalia di pressione min', round(float(np.nanmin(a)), 1), 'max', round(float(np.nanmax(a)), 1)); meta['slpa'] = 1
except Exception as e: log('anomalia di pressione non disponibile', e)
# --- sea surface temperature anomaly: today's GFS sea temperature (sst.png, written just before by gfs_sst.py)
#     minus the NOAA OISST v2 1991-2020 monthly mean (1°, NOAA PSL), interpolated to today's date
try:
    sv = np.array(Image.open(P('sst.png'))).astype(np.float32); sst = np.where(sv > 0, (sv - 1) / 6 - 3, np.nan)[::2, ::2]   # 181 x 360
    cp = '/tmp/sst_ltm.nc'
    if not os.path.exists(cp):
        for url in ('https://psl.noaa.gov/thredds/fileServer/Datasets/noaa.oisst.v2/sst.ltm.1991-2020.nc',
                    'https://psl.noaa.gov/thredds/fileServer/Datasets/noaa.oisst.v2/new/sst.oisst.mon.ltm.1991-2020.nc',
                    'https://downloads.psl.noaa.gov/Datasets/noaa.oisst.v2/sst.ltm.1991-2020.nc'):
            try: open(cp, 'wb').write(get(url)); break
            except Exception as e: log('clima mare', url.split('/')[2], e)
    ds = xr.open_dataset(cp, decode_times=False); c = ds['sst'].values.astype(np.float32)          # 12 x 180 x 360, 89.5..-89.5, 0.5..359.5
    la_c = ds['lat'].values; lo_c = ds['lon'].values
    if la_c[0] < la_c[-1]: c = c[:, ::-1]; la_c = la_c[::-1]
    m = valid.month - 1; f = (valid.day - 15) / 30.5; m2 = (m + (1 if f >= 0 else -1)) % 12
    cm = c[m] * (1 - abs(f)) + c[m2] * abs(f)
    jj = np.clip(np.round(89.5 - np.linspace(90, -90, 181)).astype(int), 0, 179); ii = (np.arange(360) - 0.5).round().astype(int) % 360
    clim = cm[jj][:, ii]
    A = sst - clim; A[np.abs(A) > 12] = np.nan
    miss = ~np.isfinite(A); idx = ndimage.distance_transform_edt(miss, return_distances=False, return_indices=True); A = A[tuple(idx)]
    A = ndimage.uniform_filter(A, 3, mode='wrap')
    save('ssta.png', np.clip(np.round((A + 5) * 25) + 1, 1, 255)); meta['ssta'] = valid.strftime('%Y-%m-%d')
    log('anomalia del mare min', round(float(A.min()), 1), 'max', round(float(A.max()), 1), '· Niño 3.4', round(float(A[85:96, 190:241].mean()), 2))
except Exception as e: log('anomalia del mare non disponibile', repr(e))
json.dump(meta, open(P('idx.json'), 'w')); log('scritto', meta)

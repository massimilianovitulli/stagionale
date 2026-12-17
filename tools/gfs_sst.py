"""World sea surface temperature "now" for the globe: the SST analysis inside NOAA GFS 0.25° (public domain, surface
temperature over water at hour 0, from the NCEP sea-temperature analysis), through the NOMADS grib filter. Runs with the
hourly observations but downloads only when a new GFS cycle is out (4 times a day).
LIVE/sst.png: 720 x 361, row 0 = 90°N, column 0 = 0°E; value v -> SST = (v - 1) / 6 - 3 °C (0 = no data).
Land is filled with the nearest sea value so that coasts stay smooth; the app shows it only over the sea.
Sea ice (cover > 50 %) is written as -1.8 °C. LIVE/sst.json: metadata.
Same file also gives snow depth on land: LIVE/snow.png, value v -> depth = v - 1 cm (0 = no snow or sea), snow.json."""
import os, sys, json, datetime as dt, urllib.request
import numpy as np
from PIL import Image
LIVE = sys.argv[1] if len(sys.argv) > 1 else '/tmp/live'
UA = {'User-Agent': 'SeasonWeatherz/1.0 (github.com/massimilianovitulli/stagionale)'}
def log(*a): print('[sst]', *a, flush=True)
now = dt.datetime.now(dt.timezone.utc).replace(minute=0, second=0, microsecond=0)
old = {}
try: old = json.load(open(os.path.join(LIVE, 'sst.json')))
except Exception: pass
grib = None
for back in range(4, 30, 6):
    cyc = now - dt.timedelta(hours=back); cyc = cyc.replace(hour=cyc.hour // 6 * 6)
    if old.get('run') == cyc.strftime('%Y-%m-%dT%HZ') and os.path.exists(os.path.join(LIVE, 'snow.json')): log('già aggiornata', old['run']); sys.exit(0)
    url = ('https://nomads.ncep.noaa.gov/cgi-bin/filter_gfs_0p25.pl?dir=%2Fgfs.' + cyc.strftime('%Y%m%d') + '%2F' + cyc.strftime('%H') + '%2Fatmos'
           f'&file=gfs.t{cyc:%H}z.pgrb2.0p25.f000&var_TMP=on&var_LAND=on&var_ICEC=on&var_SNOD=on&lev_surface=on')
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r: grib = r.read()
        if grib[:4] == b'GRIB': log('GFS', cyc.strftime('%Y-%m-%d %HZ'), len(grib) // 1024, 'kB'); break
        grib = None
    except Exception as e: log('non disponibile', cyc.strftime('%d %HZ'), e)
if not grib: log('nessun file GFS: tengo il precedente'); sys.exit(0)
open('/tmp/sst.grib2', 'wb').write(grib)
import xarray as xr
vals = {}
for short in ('t', 'lsm', 'land', 'ci', 'icec', 'sde', 'snod'):
    try:
        d = xr.open_dataset('/tmp/sst.grib2', engine='cfgrib', backend_kwargs={'indexpath': '', 'filter_by_keys': {'shortName': short}})
        if d.data_vars: vals[short] = d[list(d.data_vars)[0]].values.astype(np.float32)
    except Exception: pass
log('campi', list(vals))
T = vals['t'] - 273.15
L = vals.get('lsm', vals.get('land'))
I = vals.get('ci', vals.get('icec'))
sea = np.isfinite(T) & ((L < 0.5) if L is not None else True)
S = np.where(sea, T, np.nan)
if I is not None: S = np.where(sea & (np.nan_to_num(I) > 0.5), -1.8, S)
S = np.where(np.isfinite(S), np.clip(S, -1.8, 36), np.nan)
from scipy import ndimage
miss = ~np.isfinite(S)
idx = ndimage.distance_transform_edt(miss, return_distances=False, return_indices=True)
S = S[tuple(idx)]
S2 = S[::2, ::2]
v = np.clip(np.round((S2 + 3) * 6) + 1, 1, 255).astype(np.uint8)
os.makedirs(LIVE, exist_ok=True)
Image.fromarray(v, 'L').save(os.path.join(LIVE, 'sst.png'))
json.dump({'time': cyc.strftime('%Y-%m-%dT%H:00Z'), 'run': cyc.strftime('%Y-%m-%dT%HZ'), 'w': 720, 'h': 361, 'st': 0.5, 'lat0': 90, 'lon0': 0,
           'src': 'NOAA GFS (analisi NCEP)'}, open(os.path.join(LIVE, 'sst.json'), 'w'))
log('scritto', cyc.strftime('%Y-%m-%d %HZ'), 'mare min', round(float(np.nanmin(T[sea])), 1), 'max', round(float(np.nanmax(T[sea])), 1))
SD = vals.get('sde', vals.get('snod'))
if SD is not None and L is not None:
    cm = np.where((L >= 0.5) & np.isfinite(SD), SD * 100, 0)[::2, ::2]
    sv = np.where(cm >= 0.5, 1 + np.clip(np.round(cm), 0, 253), 0).astype(np.uint8)
    Image.fromarray(sv, 'L').save(os.path.join(LIVE, 'snow.png'))
    json.dump({'time': cyc.strftime('%Y-%m-%dT%H:00Z'), 'run': cyc.strftime('%Y-%m-%dT%HZ'), 'w': 720, 'h': 361, 'st': 0.5, 'lat0': 90, 'lon0': 0,
               'src': 'NOAA GFS'}, open(os.path.join(LIVE, 'snow.json'), 'w'))
    log('neve scritta: celle innevate', int((sv > 0).sum()), '· max', int(np.nanmax(cm)), 'cm')
else: log('neve non disponibile nel file')

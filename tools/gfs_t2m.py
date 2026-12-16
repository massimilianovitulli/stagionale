"""World 2 m temperature "now" for the globe: NOAA GFS 0.25° (public domain) through the NOMADS grib filter,
nearest forecast hour of the latest available run, resampled to 0.5° and written as an 8-bit PNG to the 'live' branch.
LIVE/t2m.png: 720 x 361, row 0 = 90°N, column 0 = 0°E; value v -> T = (v - 1) / 2 - 70 °C (0 = no data). LIVE/t2m.json: metadata."""
import os, sys, json, time, datetime as dt, urllib.request
import numpy as np
from PIL import Image
LIVE = sys.argv[1] if len(sys.argv) > 1 else '/tmp/live'
UA = {'User-Agent': 'SeasonWeatherz/1.0 (github.com/massimilianovitulli/stagionale)'}
def log(*a): print('[gfs]', *a, flush=True)
now = dt.datetime.now(dt.timezone.utc).replace(minute=0, second=0, microsecond=0)
grib = None
for back in range(4, 24, 6):   # newest run that is already published (about 4 h after its time)
    cyc = now - dt.timedelta(hours=back); cyc = cyc.replace(hour=cyc.hour // 6 * 6)
    f = int((now - cyc).total_seconds() // 3600)
    if f > 120: continue
    url = ('https://nomads.ncep.noaa.gov/cgi-bin/filter_gfs_0p25.pl?dir=%2Fgfs.' + cyc.strftime('%Y%m%d') + '%2F' + cyc.strftime('%H') + '%2Fatmos'
           f'&file=gfs.t{cyc:%H}z.pgrb2.0p25.f{f:03d}&var_TMP=on&lev_2_m_above_ground=on')
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r: grib = r.read()
        if grib[:4] == b'GRIB': log('GFS', cyc.strftime('%Y-%m-%d %HZ'), f'+{f} h', len(grib) // 1024, 'kB'); break
        grib = None
    except Exception as e: log('non disponibile', cyc.strftime('%d %HZ'), f, e)
if not grib: log('nessun file GFS: tengo il precedente'); sys.exit(0)
open('/tmp/t2m.grib2', 'wb').write(grib)
import xarray as xr
d = xr.open_dataset('/tmp/t2m.grib2', engine='cfgrib', backend_kwargs={'indexpath': ''})
T = d[list(d.data_vars)[0]].values.astype(np.float32) - 273.15            # 721 x 1440, 90..-90, 0..359.75
T2 = T[::2, ::2]                                                          # 0.5°: 361 x 720
v = np.clip(np.round((T2 + 70) * 2) + 1, 1, 255).astype(np.uint8); v[~np.isfinite(T2)] = 0
os.makedirs(LIVE, exist_ok=True)
Image.fromarray(v, 'L').save(os.path.join(LIVE, 't2m.png'))
valid = (cyc + dt.timedelta(hours=f)).strftime('%Y-%m-%dT%H:00Z')
json.dump({'time': valid, 'run': cyc.strftime('%Y-%m-%dT%HZ'), 'w': 720, 'h': 361, 'st': 0.5, 'lat0': 90, 'lon0': 0, 'src': 'NOAA GFS 0.25°'}, open(os.path.join(LIVE, 't2m.json'), 'w'))
log('scritto', valid, 'min', round(float(np.nanmin(T2)), 1), 'max', round(float(np.nanmax(T2)), 1))

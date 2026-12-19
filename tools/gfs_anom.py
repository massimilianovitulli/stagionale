"""World 2 m temperature anomaly "today" for the globe: mean of the first 24 hours of the latest NOAA GFS run (00, 06, 12 and 18 h
after the run, so the day-night cycle cancels out) minus the ERA5 1991-2020 mean of the same date, corrected for the
difference between the GFS and ERA5 orography (6.5 °C per km). Plus the global, hemispheric and Arctic means (cos-latitude weights).
LIVE/t2m_anom.png: 720 x 361, row 0 = 90°N, column 0 = 0°E; v -> anomaly = (v - 1) / 5 - 25 °C (0 = no data). LIVE/t2m_anom.json: metadata.
Climatology: pipeline/static/t2m_clim05.npz (ERA5 0.5°) if present, otherwise pipeline/static/t2m_clim.npz (2.5°)."""
import os, sys, json, datetime as dt, urllib.request
import numpy as np
from PIL import Image
LIVE = sys.argv[1] if len(sys.argv) > 1 else '/tmp/live'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = {'User-Agent': 'SeasonWeatherz/1.0 (github.com/massimilianovitulli/stagionale)'}
PI = 0.88     # 1991-2020 above 1850-1900 (Copernicus C3S, ERA5): to express the value against the pre-industrial period
def log(*a): print('[anomalia]', *a, flush=True)
now = dt.datetime.now(dt.timezone.utc).replace(minute=0, second=0, microsecond=0)
meta_p = os.path.join(LIVE, 't2m_anom.json'); old = json.load(open(meta_p)) if os.path.exists(meta_p) else {}
def url(cyc, f, extra=''):
    return ('https://nomads.ncep.noaa.gov/cgi-bin/filter_gfs_0p25.pl?dir=%2Fgfs.' + cyc.strftime('%Y%m%d') + '%2F' + cyc.strftime('%H') + '%2Fatmos'
            f'&file=gfs.t{cyc:%H}z.pgrb2.0p25.f{f:03d}&var_TMP=on&lev_2_m_above_ground=on' + extra)
def fetch(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120) as r: b = r.read()
    if b[:4] != b'GRIB': raise RuntimeError('non GRIB')
    return b
import eccodes
def all_fields(b):
    import tempfile
    p = tempfile.mktemp(); open(p, 'wb').write(b); out = {}
    with open(p, 'rb') as fh:
        while True:
            g = eccodes.codes_grib_new_from_file(fh)
            if g is None: break
            out[eccodes.codes_get(g, 'shortName')] = eccodes.codes_get_values(g).reshape(721, 1440).astype(np.float32); eccodes.codes_release(g)
    os.remove(p); return out
cyc = None
for back in range(4, 30, 6):
    c = now - dt.timedelta(hours=back); c = c.replace(hour=c.hour // 6 * 6)
    try: fetch(url(c, 18)); cyc = c; break
    except Exception as e: log('run non pronto', c.strftime('%d %HZ'), str(e)[:60])
if cyc is None: log('nessun run GFS'); sys.exit(0)
if old.get('run') == cyc.strftime('%Y-%m-%dT%HZ'): log('già calcolata per il run', old['run']); sys.exit(0)
T = []; orog = None
for f in (0, 6, 12, 18):
    o = all_fields(fetch(url(cyc, f, '&var_HGT=on&lev_surface=on' if f == 0 else '')))
    T.append(o['2t'] - 273.15)
    if 'orog' in o: orog = o['orog']
    elif 'gh' in o: orog = o['gh']
T = np.mean(T, 0)[::2, ::2]; orog = orog[::2, ::2] if orog is not None else None                   # 0.5°: 361 x 720, 90..-90, 0..359.5
# climatology of the date (months centred on the 15th, linear in between), on the same grid
p05 = os.path.join(ROOT, 'pipeline', 'static', 't2m_clim05.npz'); p25 = os.path.join(ROOT, 'pipeline', 'static', 't2m_clim.npz')
C = np.load(p05 if os.path.exists(p05) else p25)
day = (cyc + dt.timedelta(hours=9)).date(); m = day.month - 1; d0 = dt.date(day.year, day.month, 15)
m2 = (m + 1) % 12 if day >= d0 else (m - 1) % 12
d1 = dt.date(day.year + (m2 == 0 and m == 11), m2 + 1, 15) if day >= d0 else dt.date(day.year - (m2 == 11 and m == 0), m2 + 1, 15)
w = abs((day - d0).days) / abs((d1 - d0).days); Tc = (1 - w) * C['t'][m] + w * C['t'][m2]; Zc = C['z']; la_c, lo_c = C['lat'], C['lon']
LAT = 90 - 0.5 * np.arange(361); LON = 0.5 * np.arange(720)
def to_grid(F):
    """bilinear from the climatology grid (any lat order, lon -180..180 or 0..360) to 0.5°"""
    la = np.asarray(la_c, float); lo = np.asarray(lo_c, float) % 360; o = np.argsort(lo); lo = lo[o]; F = F[:, o]
    if la[0] > la[-1]: la = la[::-1]; F = F[::-1]
    lo = np.concatenate([lo - 360, lo, lo + 360]); F = np.concatenate([F, F, F], 1)
    fi = np.interp(LAT, la, np.arange(len(la))); fj = np.interp(LON, lo, np.arange(len(lo)))
    i0 = np.clip(np.floor(fi).astype(int), 0, len(la) - 2); j0 = np.clip(np.floor(fj).astype(int), 0, len(lo) - 2); wi = (fi - i0)[:, None]; wj = (fj - j0)[None, :]
    return F[i0][:, j0] * (1 - wi) * (1 - wj) + F[i0 + 1][:, j0] * wi * (1 - wj) + F[i0][:, j0 + 1] * (1 - wi) * wj + F[i0 + 1][:, j0 + 1] * wi * wj
clim = to_grid(Tc)
if orog is not None: clim = clim - 0.0065 * (orog - to_grid(Zc))
A = T - clim
W = np.cos(np.radians(LAT))[:, None] * np.ones((1, 720))
mean = lambda msk: round(float(np.sum((A * W)[msk]) / np.sum(W[msk])), 2)
G = {'global': mean(np.ones_like(A, bool)), 'nh': mean(LAT[:, None] * np.ones((1, 720)) > 0), 'sh': mean(LAT[:, None] * np.ones((1, 720)) < 0), 'arctic': mean(LAT[:, None] * np.ones((1, 720)) >= 66.5)}
v = np.clip(np.round((A + 25) * 5) + 1, 1, 255).astype(np.uint8); v[~np.isfinite(A)] = 0
os.makedirs(LIVE, exist_ok=True); Image.fromarray(v, 'L').save(os.path.join(LIVE, 't2m_anom.png'))
json.dump(dict(G, time=(cyc + dt.timedelta(hours=9)).strftime('%Y-%m-%dT%H:00Z'), run=cyc.strftime('%Y-%m-%dT%HZ'), date=day.isoformat(), w=720, h=361, st=0.5, lat0=90, lon0=0,
               base='1991-2020', pi=round(G['global'] + PI, 2), clim='ERA5 0.5°' if os.path.exists(p05) else 'ERA5 2.5°', src='NOAA GFS 0.25° · media delle prime 24 ore'), open(meta_p, 'w'))
log('run', cyc.strftime('%d %HZ'), G, 'climatologia', 'ERA5 0.5°' if os.path.exists(p05) else 'ERA5 2.5°')

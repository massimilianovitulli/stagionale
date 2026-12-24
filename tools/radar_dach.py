"""Precipitation radar over Germany, Austria and Switzerland for the app, on the 'dach' map grid (equirectangular, same bounds as
grid/base_dach.jpg). Same output format as tools/radar.py (Italy) in LIVE/dach/radar/ and LIVE/dach/radar.json:
the last 2 hours every 5 minutes plus a 1-hour nowcast moved along the measured motion of the rain.
Sources, merged pixel by pixel (the larger value where they overlap):
  DWD    radar composite HX, maximum reflectivity in dBZ, ODIM HDF5 every 5 minutes (CC BY 4.0, "Datenbasis: Deutscher Wetterdienst");
         rain rate from Z = 200 R^1.6 (Marshall-Palmer). Covers Germany and the border areas of its neighbours.
  MeteoSwiss  PRECIP (RZC), rain rate in mm/h every 5 minutes, ODIM HDF5, Open Government Data (CC BY, "Source: MeteoSwiss").
Usage: python tools/radar_dach.py LIVE_DIR"""
import os, sys, json, glob, time, datetime as dt, urllib.request, urllib.error, io
import numpy as np
from PIL import Image
LIVE0 = sys.argv[1] if len(sys.argv) > 1 else '/tmp/live'
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
REG = os.environ.get('REG', 'dach')   # dach = Germany, Austria, Switzerland; ukie = United Kingdom and Ireland (Met Office)
R = json.load(open(os.path.join(ROOT, 'grid', f'{REG}_region.json')))
# shared helpers of the Italian radar (palette, value images, motion, nowcast): run its definitions with this grid
NS = {'__name__': 'radar_shared', '__file__': os.path.join(HERE, 'radar.py')}
src = open(os.path.join(HERE, 'radar.py')).read().split('\nos.makedirs(')[0]
sys_argv = sys.argv[:]; sys.argv = [sys.argv[0], os.path.join(LIVE0, REG)]; exec(compile(src, 'radar.py', 'exec'), NS); sys.argv = sys_argv
W, H = R['w'] // 2, R['h'] // 2
NS.update(W=W, H=H, LIVE=os.path.join(LIVE0, REG), model_rain=lambda: None)
LIVE = NS['LIVE']; log = lambda *a: print(f'[radar {REG}]', *a, flush=True)
UA = {'User-Agent': 'Foreclime/1.0 (github.com/massimilianovitulli/stagionale)'}
def get(url, timeout=60):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r: return r.read()
    except urllib.error.HTTPError as e:
        if e.code != 404: log('errore', url[-70:], e)
    except Exception as e: log('errore', url[-70:], str(e)[:100])
    return None

# target pixel centres (lon, lat) of the half-resolution grid
LON0, LAT0 = R['lon0'], R['lat0']; LON1, LAT1 = LON0 + R['nx'] * R['dlon'], LAT0 - R['ny'] * R['dlat']
LONS = LON0 + (np.arange(W) + 0.5) * (LON1 - LON0) / W; LATS = LAT0 - (np.arange(H) + 0.5) * (LAT0 - LAT1) / H
GLON, GLAT = np.meshgrid(LONS, LATS)

def attrs(g): return {k: (v.decode() if isinstance(v, bytes) else v.item() if hasattr(v, 'item') and np.size(v) == 1 else v) for k, v in g.attrs.items()}
MAPS = {}
def odim(raw, tag):
    """ODIM HDF5 -> (field on the target grid in mm/h, NaN outside coverage, time)"""
    import h5py, pyproj
    f = h5py.File(io.BytesIO(raw), 'r')
    where = attrs(f['where']); what = attrs(f['what'])
    ds = f['dataset1']; d1 = ds['data1']; dw = {**attrs(ds['what']), **attrs(d1['what'])} if 'what' in d1 else attrs(ds['what'])
    a = d1['data'][()].astype(np.float32)
    if tag not in MAPS:
        log(tag, 'where', {k: where[k] for k in list(where)[:14]}, 'what', dw)
        P = pyproj.Proj(where['projdef'])
        x0, y0 = P(where['UL_lon'], where['UL_lat'])
        xs, ys = P(GLON, GLAT)
        j = np.floor((xs - x0) / where['xscale']).astype(np.int64); i = np.floor((y0 - ys) / where['yscale']).astype(np.int64)
        ok = (i >= 0) & (i < a.shape[0]) & (j >= 0) & (j < a.shape[1])
        MAPS[tag] = (np.where(ok, i, 0), np.where(ok, j, 0), ok)
    i, j, ok = MAPS[tag]
    gain, off = float(dw.get('gain', 1)), float(dw.get('offset', 0)); nod, und = dw.get('nodata'), dw.get('undetect')
    v = a * gain + off
    v[a == nod] = np.nan
    q = str(dw.get('quantity', ''))
    if q.startswith('DBZ'):
        rr = np.where(v >= 7, (10 ** (v / 10) / 200) ** (1 / 1.6), 0.0)
    else: rr = np.where(v >= 0, v, 0.0)
    if und is not None: rr[a == und] = 0.0
    rr = np.where(np.isnan(v) & (a != (und if und is not None else -1)), np.nan, rr)
    out = np.where(ok, rr[i, j], np.nan)
    t = dt.datetime.strptime(str(dw.get('enddate') or what['date']) + str(dw.get('endtime') or what['time'])[:4], '%Y%m%d%H%M').replace(tzinfo=dt.timezone.utc)
    return out, t

def dwd(t):
    raw = get(f'https://opendata.dwd.de/weather/radar/composite/hx/composite_hx_{t:%Y%m%d_%H%M}-hd5')
    return odim(raw, 'dwd')[0] if raw else None
def swiss(t):
    raw = get(f'https://data.geo.admin.ch/ch.meteoschweiz.ogd-radar-precip/{t:%Y%m%d}-ch/rzc{t:%y}{t.timetuple().tm_yday:03d}{t:%H%M}vl.001.h5')
    if not raw: return None
    try: return odim(raw, 'ch')[0]
    except Exception as e: log('MeteoSvizzera non letto', repr(e)[:160]); return None

def metoffice(t):
    raw = get(f'https://met-office-radar-obs-data.s3.eu-west-2.amazonaws.com/radar/{t:%Y/%m/%d}/{t:%Y%m%d%H%M}_ODIM_ng_radar_rainrate_composite_1km_UK.h5')
    if not raw: return None
    try: return odim(raw, 'uk')[0]
    except Exception as e: log('Met Office non letto', repr(e)[:160]); return None
def metoffice_last():
    import re
    for d in (0, 1):
        day = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=d)
        t = (get(f'https://met-office-radar-obs-data.s3.eu-west-2.amazonaws.com/?list-type=2&prefix=radar/{day:%Y/%m/%d}/') or b'').decode()
        K = re.findall(r'(\d{12})_ODIM_ng_radar_rainrate_composite_1km_UK\.h5', t)
        if K: return dt.datetime.strptime(max(K), '%Y%m%d%H%M').replace(tzinfo=dt.timezone.utc)
    return None

os.makedirs(os.path.join(LIVE, 'radar'), exist_ok=True)
meta_p = os.path.join(LIVE, 'radar.json'); meta = json.load(open(meta_p)) if os.path.exists(meta_p) else {'frames': []}
OPL = {}
def opera_links():
    """EUMETNET OPERA rain-rate composite (NIMBUS, 2 km, every 15 minutes) through the Open Radar Data API: download links of the last hours"""
    import urllib.parse, re
    now = dt.datetime.now(dt.timezone.utc)
    q = urllib.parse.urlencode({'datetime': f'{now - dt.timedelta(hours=3):%Y-%m-%dT%H:%MZ}/{now:%Y-%m-%dT%H:%MZ}', 'standard_name': 'RATE', 'format': 'ODIM'})
    raw = get('https://api.meteogate.eu/eu-eumetnet-weather-radar/collections/observations/locations/0-20010-0-OPERA?' + q, 90)
    for l in (json.loads(raw).get('links', []) if raw else []):
        m = re.search(r'OPERA@(\d{8}T\d{4})@0@RATE\.h5$', l.get('href', ''))
        if m: OPL[dt.datetime.strptime(m.group(1), '%Y%m%dT%H%M').replace(tzinfo=dt.timezone.utc)] = l['href']
    return max(OPL) if OPL else None
def opera(t):
    u = OPL.get(t) or f'https://s3.r1.cloud.eumetsat.int/openradar-24h/{t:%Y/%m/%d}/OPERA/COMP/OPERA@{t:%Y%m%dT%H%M}@0@RATE.h5'
    raw = get(u, 120)
    if not raw: return None
    try: return odim(raw, 'opera')[0]
    except Exception as e: log('OPERA non letto', repr(e)[:160]); return None
GM_ = 'https://geo.weather.gc.ca/geomet?'
def cget(u, t=90):   # MSC GeoMet answers GitHub runners reliably only over IPv4
    import subprocess
    r = subprocess.run(['curl', '-4', '-s', '-f', '-m', str(t), '-A', UA['User-Agent'], u], capture_output=True)
    return r.stdout if r.returncode == 0 else None
# the 14 colours of the GeoMet discrete radar styles (from their legends), lowest class first; rain in mm/h, snow in cm/h (~ mm/h of water)
ECOL = np.array([[0x99, 0xcc, 0xff], [0x00, 0x99, 0xff], [0x00, 0xff, 0x66], [0x00, 0xcc, 0x00], [0x00, 0x99, 0x00], [0x00, 0x66, 0x00], [0xff, 0xff, 0x00],
                 [0xff, 0xcc, 0x00], [0xff, 0x99, 0x00], [0xff, 0x66, 0x00], [0xff, 0x00, 0x00], [0xff, 0x00, 0x99], [0x99, 0x33, 0xcc], [0x66, 0x00, 0x99]], np.float32)
def mids(b): return [round(float(np.sqrt(b[k] * b[k + 1])), 2) for k in range(len(b) - 1)] + [b[-1] * 1.25]
EVAL = {'RADAR_1KM_RRAI': ('Radar-Rain_Dis-14colors', mids([0.1, 1, 2, 4, 8, 12, 16, 24, 32, 50, 64, 100, 125, 200])),
        'RADAR_1KM_RSNO': ('Radar-Snow_Dis-14colors', mids([0.1, 0.2, 0.3, 0.5, 0.75, 1, 1.5, 2, 3, 4, 5, 7.5, 10, 20]))}
def eccc_last():
    import re
    c = (cget(GM_ + 'service=WMS&version=1.3.0&request=GetCapabilities&layer=RADAR_1KM_RRAI') or b'').decode('utf8', 'ignore')
    m = re.search(r'<Dimension name="time"[^>]*default="([^"]+)"', c)
    return dt.datetime.strptime(m.group(1)[:16], '%Y-%m-%dT%H:%M').replace(tzinfo=dt.timezone.utc) if m else None
def eccc(t):
    """ECCC North American radar composite (1 km): rain rate and snow rate as WMS pictures in 14 discrete colours, turned back
    into the class values; the larger of the two per pixel"""
    import urllib.parse
    bb = f'{LAT1},{LON0},{LAT0},{LON1}'   # WMS 1.3.0 + EPSG:4326: lat/lon order
    out = None
    for lay, (sty, val) in EVAL.items():
        q = dict(service='WMS', version='1.3.0', request='GetMap', layers=lay, styles=sty, crs='EPSG:4326', bbox=bb, width=W, height=H, format='image/png', transparent='true', time=f'{t:%Y-%m-%dT%H:%M}:00Z')
        raw = cget(GM_ + urllib.parse.urlencode(q))
        if not raw or raw[:4] != b'\x89PNG': continue
        a = np.array(Image.open(io.BytesIO(raw)).convert('RGBA')).astype(np.float32)
        d = ((a[..., None, :3] - ECOL[None, None]) ** 2).sum(-1); k = d.argmin(-1)
        v = np.where((a[..., 3] > 0) & (d.min(-1) < 3000), np.array(val, np.float32)[k], 0.0).astype(np.float32)
        out = v if out is None else np.maximum(out, v)
    return out
_MR = {}
def mrms(t, dom='CONUS'):
    """NOAA MRMS precipitation rate (CONUS, 1 km, every 2 minutes, public domain) on AWS open data; -1/-3 = no coverage"""
    import gzip, eccodes
    raw = get(f'https://noaa-mrms-pds.s3.amazonaws.com/{dom}/PrecipRate_00.00/{t:%Y%m%d}/MRMS_PrecipRate_00.00_{t:%Y%m%d-%H%M}00.grib2.gz', 60)
    if not raw: return None
    open('/tmp/mrms.grib2', 'wb').write(gzip.decompress(raw))
    with open('/tmp/mrms.grib2', 'rb') as fh:
        g = eccodes.codes_grib_new_from_file(fh)
        try:
            v = eccodes.codes_get_values(g).astype(np.float32)
            if 'ij' not in _MR:
                ni, nj = eccodes.codes_get(g, 'Ni'), eccodes.codes_get(g, 'Nj'); la1, lo1 = eccodes.codes_get(g, 'latitudeOfFirstGridPointInDegrees'), eccodes.codes_get(g, 'longitudeOfFirstGridPointInDegrees')
                dx, dy = eccodes.codes_get(g, 'iDirectionIncrementInDegrees'), eccodes.codes_get(g, 'jDirectionIncrementInDegrees'); lo1 = lo1 - 360 if lo1 > 180 else lo1
                j = np.rint((GLON - lo1) / dx).astype(int); i = np.rint((la1 - GLAT) / dy).astype(int); ok = (i >= 0) & (i < nj) & (j >= 0) & (j < ni)
                _MR['ij'] = (np.where(ok, i * ni + j, 0), ok); log('griglia MRMS', ni, nj, la1, lo1, dx)
        finally: eccodes.codes_release(g)
    idx, ok = _MR['ij']; out = v[idx]; out = np.where(ok & (out >= 0), out, np.nan)
    return out
def mrms_last(dom):
    import re
    for d in (0, 1):
        day = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=d)
        K = re.findall(r'MRMS_PrecipRate_00\.00_(\d{8}-\d{4})00\.grib2\.gz', (get(f'https://noaa-mrms-pds.s3.amazonaws.com/?list-type=2&prefix={dom}/PrecipRate_00.00/{day:%Y%m%d}/&start-after={dom}/PrecipRate_00.00/{day:%Y%m%d}/MRMS_PrecipRate_00.00_{day:%Y%m%d}-{max(0, day.hour - 1):02d}') or b'').decode())
        if K: return dt.datetime.strptime(max(K), '%Y%m%d-%H%M').replace(tzinfo=dt.timezone.utc)
    return None
if REG == 'hawaii':
    last = mrms_last('HAWAII'); STEP, N = 10, 12
    if not last: log('nessun dato MRMS Hawaii'); sys.exit(0)
    last = last.replace(minute=last.minute // 10 * 10)
    SOURCES = [lambda t: mrms(t, 'HAWAII')]; SRC = 'NOAA MRMS (pubblico dominio)'
elif REG == 'na':
    last = eccc_last(); STEP, N = 12, 10
    if not last: log('nessun dato ECCC'); sys.exit(0)
    last = last.replace(minute=last.minute // 12 * 12) if last.minute % 6 == 0 else last
    SOURCES = [eccc, mrms]; SRC = 'Environment and Climate Change Canada (Open Government Licence – Canada) · NOAA MRMS'
elif REG == 'europa':
    last = opera_links(); STEP, N = 15, 9
    if not last: log('nessun dato OPERA'); sys.exit(0)
    SOURCES = [opera]; SRC = 'EUMETNET OPERA (CC BY 4.0)'
elif REG == 'ukie':
    last = metoffice_last(); STEP, N = 15, 9
    if not last: log('nessun dato Met Office'); sys.exit(0)
    SOURCES = [metoffice]; SRC = 'Met Office (British Crown copyright, CC BY-SA)'
else:
    raw = get('https://opendata.dwd.de/weather/radar/composite/hx/composite_hx_LATEST-hd5')
    if not raw: log('nessun dato DWD'); sys.exit(0)
    _, last = odim(raw, 'dwd'); STEP, N = 5, 24
    SOURCES = [dwd, swiss]; SRC = 'Datenbasis: Deutscher Wetterdienst (CC BY 4.0) · Source: MeteoSwiss (open data)'
log('ultimo dato', last)
want = [last - dt.timedelta(minutes=STEP * k) for k in range(N)][::-1]
full = len(SOURCES)
have = {f['t']: f for f in meta.get('frames', []) if not f.get('fc') and f.get('ns', f.get('ch', 0) + 1) >= full and os.path.exists(os.path.join(LIVE, 'radar', f['f'])) and os.path.exists(os.path.join(LIVE, 'radar', 'v' + f['f']))}
frames = []
for t in want:
    ms = int(t.timestamp() * 1000)
    if ms in have: frames.append(have[ms]); continue
    got = [F for F in (src(t) for src in SOURCES) if F is not None]
    if not got: log('nessun dato per', t); continue
    F = got[0]
    for G in got[1:]: F = np.where(np.isnan(F), G, np.where(np.isnan(G), F, np.maximum(F, G)))
    name = f'{t:%Y%m%d%H%M}.png'; NS['palette_png'](F, os.path.join(LIVE, 'radar', name))
    cov = float(np.isfinite(F).mean()); mx = float(np.nanmax(F)) if cov else 0.0
    frames.append({'t': ms, 'f': name, 'max': round(mx, 1), 'ns': len(got)}); log('fotogramma', name, f'max {mx:.1f} mm/h, copertura {cov:.0%}, fonti {len(got)}/{full}')
# A source that is a few minutes behind (MeteoSwiss answers 403 for a file it has not published yet) is not an error: the frame goes out with the
# sources that came and is built again at the next round ('ns' below the full number keeps it out of 'have'). It becomes a problem, and is logged
# as one, only for frames older than 20 minutes that still miss a source.
_late = [f for f in frames if f.get('ns', full) < full]
if _late:
    _old = [f for f in _late if time.time() * 1000 - f['t'] > 20 * 60_000]
    log(f"{len(_late)} immagini con una fonte ancora mancante: {len(_late) - len(_old)} recenti (si richiedono al prossimo giro, non è un errore)" + (f", {len(_old)} più vecchie di 20 minuti: PROBLEMA, la fonte manca davvero ({', '.join(f['f'][8:12] for f in _old[:6])})" if _old else ''))
now_ms = int(time.time() * 1000)   # what is already published is never replaced by less: recent frames stay when a source answers badly
seen = {f['t']: f for f in meta.get('frames', []) if not f.get('fc') and now_ms - f['t'] < 3 * 3600_000 and os.path.exists(os.path.join(LIVE, 'radar', 'v' + f['f']))}; seen.update({f['t']: f for f in frames})
frames = [seen[t] for t in sorted(seen)][-N:]
if not frames: log('nessun fotogramma nuovo e nessuno recente: resta quello che è pubblicato'); sys.exit(0)
try: frames += NS['nowcast'](frames)
except Exception as e: log('previsione non fatta', repr(e)[:200])
try: NS['lightning'](frames, (LON0, LAT0, LON1, LAT1))
except Exception as e: log('fulmini non aggiunti', repr(e)[:200])
keep = {f['f'] for f in frames} | {'v' + f['f'] for f in frames}
for p in glob.glob(os.path.join(LIVE, 'radar', '*.png')):
    if os.path.basename(p) not in keep: os.remove(p)
json.dump({'v': 3, 'rmax': NS['RMAX'], 'src': SRC, 'lev': NS['LEV'],
           'col': ['#%02x%02x%02x' % c[:3] for c in NS['COL']], 'w': W, 'h': H, **NS['lt_split'](frames, LIVE), 'frames': frames}, open(meta_p, 'w'))
log('fotogrammi', len(frames))

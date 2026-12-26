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
from scipy import ndimage
LIVE0 = sys.argv[1] if len(sys.argv) > 1 else '/tmp/live'
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
REG = os.environ.get('REG', 'dach')   # dach = Germany, Austria, Switzerland; ukie = United Kingdom and Ireland (Met Office)
R = json.load(open(os.path.join(ROOT, 'grid', f'{REG}_region.json')))
# shared helpers of the Italian radar (palette, value images, motion, nowcast): run its definitions with this grid
NS = {'__name__': 'radar_shared', '__file__': os.path.join(HERE, 'radar.py')}
src = open(os.path.join(HERE, 'radar.py')).read().split('\nos.makedirs(')[0]
sys_argv = sys.argv[:]; sys.argv = [sys.argv[0], os.path.join(LIVE0, REG)]; exec(compile(src, 'radar.py', 'exec'), NS); sys.argv = sys_argv
W, H = {'dach': (1950, 2448), 'ukie': (1300, 1956), 'na': (1300, 1060)}.get(REG) or (R['w'] // 2, R['h'] // 2)      # Germany 400-500 m (the DWD composite is finer than 1 km), the British Isles 0.7 km; North America is the picture seen from far: near, the 1 km squares of tools/radar_hd.py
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
_EC = []
def eccc_cover():
    """what the Canadian radars see. Without it every point north of them was taken for dry, and hid the snow of the estimate"""
    if not _EC:
        import urllib.parse
        q = dict(service='WMS', version='1.3.0', request='GetMap', layers='RADAR_COVERAGE_RRAI.INV', styles='', crs='EPSG:4326', bbox=f'{LAT1},{LON0},{LAT0},{LON1}', width=W, height=H, format='image/png', transparent='true'); raw = cget(GM_ + urllib.parse.urlencode(q))
        c = np.array(Image.open(io.BytesIO(raw)).convert('RGBA'))[..., 3] < 60 if raw and raw[:4] == b'\x89PNG' else None
        if c is None or not .1 < c.mean() < .9: log('area dei radar canadesi non letta', None if c is None else c.mean()); c = GLAT < 53
        _EC.append(c); log('area dei radar canadesi', round(float(c.mean()), 2))
    return _EC[0]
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
    return None if out is None else np.where(eccc_cover() | (out > 0), out, np.nan)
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
# ---- Japan: the "high-resolution precipitation nowcast" of the Japan Meteorological Agency, as the tiles of its own site (Public Data License 1.0, may be used as CC BY 4.0). Measured up to now, then the
# OFFICIAL forecast of the agency for the next hour: we make none of our own there (Japanese law asks a licence for it).
# Tiles at zoom 6 (about 2 km) everywhere; at zoom 8 (500 m) only where the coarse ones show rain, so few are asked for. Colours are classes of mm/h.
JT = 'https://www.jma.go.jp/bosai/jmatile/data/nowc/'
JCOL = np.array([[242, 242, 255], [160, 210, 255], [33, 140, 255], [0, 65, 255], [250, 245, 0], [255, 153, 0], [255, 40, 0], [180, 0, 104]], np.float32); JVAL = np.array([0, .35, 2.2, 7, 14, 24.5, 39, 63, 100], np.float32)
def jclass(raw):
    """tile -> class 0 (dry), 1-8 (rain), 255 (outside what the radars see)"""
    a = np.array(Image.open(io.BytesIO(raw)).convert('RGBA')); d = ((a[..., None, :3].astype(np.float32) - JCOL) ** 2).sum(-1); return np.where(a[..., 3] > 100, d.argmin(-1) + 1, np.where(a[..., :3].sum(-1) > 600, 0, 255)).astype(np.uint8)
def jma_times(n):
    raw = get(JT + f'targetTimes_{n}.json'); f = lambda q: dt.datetime.strptime(q, '%Y%m%d%H%M%S').replace(tzinfo=dt.timezone.utc)
    return [(f(q['basetime']), f(q['validtime'])) for q in (json.loads(raw) if raw else []) if 'hrpns' in q.get('elements', [])]
# what the 20 radars see: 260 km around each (the tiles do not say it: their empty pixels are the same inside and outside)
JR = [(43.14, 141.01), (42.96, 144.52), (41.93, 140.78), (39.72, 140.10), (38.26, 140.90), (37.72, 138.82), (36.24, 136.14), (36.10, 138.20), (35.86, 139.96), (34.74, 138.13), (35.17, 136.96), (34.62, 135.66), (35.54, 133.10), (34.27, 132.59), (33.25, 134.18), (33.43, 130.36), (30.64, 130.98), (28.39, 129.55), (26.15, 127.77), (24.43, 124.18)]
def jcover():
    c = np.zeros(GLON.shape, bool)
    for la, lo in JR: c |= ((GLAT - la) * 111.2) ** 2 + ((GLON - lo) * 111.2 * np.cos(np.radians(la))) ** 2 < 260 ** 2
    return c
_JG = {}
def jma(t, base=None, fine=True):
    """rain in mm/h on our grid at a time, NaN outside the radars"""
    from concurrent.futures import ThreadPoolExecutor
    from scipy import ndimage
    u = lambda z, x, y: JT + f'{base or t:%Y%m%d%H%M}00/none/{t:%Y%m%d%H%M}00/surf/hrpns/{z}/{x}/{y}.png'
    if not _JG:
        n = 2 ** 8 * 256; X = (GLON + 180) / 360 * n; Y = (1 - np.arcsinh(np.tan(np.radians(GLAT))) / np.pi) / 2 * n; q = 1024; x0, y0 = int(X.min() // q), int(Y.min() // q); _JG.update(x0=x0, y0=y0, nx=int(X.max() // q) - x0 + 1, ny=int(Y.max() // q) - y0 + 1, i=(Y - y0 * q).astype(np.int32), j=(X - x0 * q).astype(np.int32), c=jcover())
    g = _JG; A = np.full((g['ny'] * 1024, g['nx'] * 1024), 255, np.uint8); K = [(i, j) for i in range(g['ny']) for j in range(g['nx'])]; bad = 0
    with ThreadPoolExecutor(4) as ex:
        F = []
        for (i, j), raw in zip(K, ex.map(lambda k: get(u(6, g['x0'] + k[1], g['y0'] + k[0]), 25), K)):
            if not raw: bad += 1; continue
            c = jclass(raw); A[i * 1024:i * 1024 + 1024, j * 1024:j * 1024 + 1024] = np.kron(c, np.ones((4, 4), np.uint8))
            if fine: w = (c > 0) & (c < 255); F += [((g['y0'] + i) * 4 + a, (g['x0'] + j) * 4 + b, i * 1024 + a * 256, j * 1024 + b * 256) for a in range(4) for b in range(4) if w[a * 64:a * 64 + 64, b * 64:b * 64 + 64].any()]
        if bad > 3: log('Giappone: riquadri mancanti', bad, 'su', len(K)); return None
        for (y, x, i, j), raw in zip(F, ex.map(lambda k: get(u(8, k[1], k[0]), 25), F)):
            if raw: c = jclass(raw); A[i:i + 256, j:j + 256] = np.where((c == 255) & (A[i:i + 256, j:j + 256] != 255), 0, c)
    # the classes are steps: the edges between two of them become slopes, the edge of the rain stays where it is
    see = A != 255; wet = see & (A > 0); v = ndimage.uniform_filter(np.log(np.where(wet, JVAL[np.minimum(A, 8)], 1)).astype(np.float32), 9); m = ndimage.uniform_filter(wet.astype(np.float32), 9); R_ = np.where(wet, np.exp(v / np.maximum(m, 1e-3)), 0).astype(np.float32); R_ = ndimage.uniform_filter(R_, 3)
    if fine: log('Giappone', f'{t:%H:%M}', len(K), '+', len(F), 'riquadri')
    R_ = R_[g['i'], g['j']]; return np.where((g['c'] & see[g['i'], g['j']]) | (R_ > 0), R_, np.nan).astype(np.float32)
def jma_forecast(last):
    """the agency's own forecast, every 10 minutes for an hour"""
    o = []; N2 = jma_times('N2')
    for b, v in sorted(N2, key=lambda q: q[1]):
        if v <= last or v.minute % 10: continue
        F = jma(v, b, False)
        if F is None: continue
        n = f'{v:%Y%m%d%H%M}f.png'; NS['palette_png'](F, os.path.join(LIVE, 'radar', n)); o.append({'t': int(v.timestamp() * 1000), 'f': n, 'fc': 1, 'max': round(float(np.nanmax(F)), 1)})
    log('Giappone: previsione ufficiale,', len(o), 'immagini'); return o
def jma_test():
    im = np.zeros((256, 256, 4), np.uint8); im[:, :100] = (255, 255, 255, 0); im[50:80, 20:60] = (33, 140, 255, 255); b = io.BytesIO(); Image.fromarray(im).save(b, 'PNG'); c = jclass(b.getvalue()); assert c[0, 0] == 0 and c[60, 30] == 3 and c[0, 200] == 255
    global get; n = 2 ** 6; X, Y = int((139.7 + 180) / 360 * n), int((1 - np.arcsinh(np.tan(np.radians(35.7))) / np.pi) / 2 * n)
    def get(u, timeout=0):
        z, x, y = map(int, u[:-4].split('/')[-3:]); a = np.zeros((256, 256, 4), np.uint8); a[...] = (255, 255, 255, 0); f = 2 ** (z - 6); px = (139.7 + 180) / 360 * 2 ** z * 256 - x * 256; py = (1 - np.arcsinh(np.tan(np.radians(35.7))) / np.pi) / 2 * 2 ** z * 256 - y * 256; yy, xx = np.mgrid[:256, :256]; a[np.hypot(xx - px, yy - py) < 5 * f] = (250, 245, 0, 255); b = io.BytesIO(); Image.fromarray(a).save(b, 'PNG'); return b.getvalue()
    F = jma(dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc)); i, j = np.nonzero(F > 5); assert abs(LONS[j].mean() - 139.7) < .02 and abs(LATS[i].mean() - 35.7) < .02 and .25 < np.isfinite(F).mean() < .6 and np.isfinite(F[i, j]).all() and 20 < np.nanmax(F) < 30, (LONS[j].mean(), LATS[i].mean(), F.max()); print('Giappone: prove riuscite', F.shape, 'pioggia su', len(i), 'punti')
# ---- Taiwan: the composite reflectivity of the Central Weather Administration, 0.0125 degrees every 10 minutes, on AWS open data (Open Government Data License 1.0, compatible with CC BY 4.0).
# Only the last picture is published: the past comes from our own rounds. No forecast of ours there: only what was measured.
_CW = {}
def cwa(t=None):
    import re
    if not _CW:
        raw = get('https://cwaopendata.s3.ap-northeast-1.amazonaws.com/Observation/O-A0059-001.json', 60)
        if not raw: return None
        s = raw.decode('utf8', 'ignore'); q = re.search(r'"(?:DateTime|obsTime|time)"\s*:\s*"(\d{4}-\d\d-\d\dT\d\d:\d\d)[^"]*"', s[s.index('"dataset"'):]); c = max(re.findall(r'"content"\s*:\s*"([^"]+)"', s), key=len); v = np.array(c.replace('\\n', '').split(','), np.float32); assert v.size == 921 * 881, v.size
        _CW['t'] = dt.datetime.strptime(q.group(1), '%Y-%m-%dT%H:%M').replace(tzinfo=dt.timezone(dt.timedelta(hours=8))).astimezone(dt.timezone.utc); _CW['v'] = v.reshape(881, 921)      # from the south-west corner (115 E, 18 N)
        log('Taiwan', _CW['t'], 'dBZ massimo', float(v.max()), 'visto dai radar', round(float((v > -900).mean()), 2))
    if t is None: return _CW['t']
    if abs((t - _CW['t']).total_seconds()) > 60: return None
    i = np.clip(np.rint((LATS - 18) / .0125).astype(int), 0, 880); j = np.clip(np.rint((LONS - 115) / .0125).astype(int), 0, 920); a = _CW['v'][i][:, j]; w = (a >= 7) & (a < 80); few = ndimage.uniform_filter(w.astype(np.float32), 5) < .2; return np.where(a < -900, np.nan, np.where(w & ~few, (10 ** (np.minimum(a, 58) / 10) / 200) ** .625, 0)).astype(np.float32)
if REG == 'japan' and 'test' in sys.argv: jma_test(); sys.exit(0)
if REG == 'japan':
    _t = [v for b, v in jma_times('N1') if v.minute % 10 == 0]; STEP, N = 10, 18
    if not _t: log('nessun dato JMA'); sys.exit(0)
    last = max(_t); SOURCES = [jma]; SRC = 'Source: Japan Meteorological Agency website (https://www.jma.go.jp/bosai/nowc/), elaborato da Foreclime'
elif REG == 'taiwan':
    last = cwa(); STEP, N = 10, 18
    if not last: log('nessun dato CWA'); sys.exit(0)
    SOURCES = [cwa]; SRC = 'Central Weather Administration, Taiwan (Open Government Data License 1.0)'
elif REG in ('hawaii', 'carib', 'guam', 'alaska'):
    last = mrms_last(REG.upper()); STEP, N = 10, 12
    if not last: log('nessun dato MRMS', REG); sys.exit(0)
    last = last.replace(minute=last.minute // 10 * 10)
    SOURCES = [lambda t: mrms(t, REG.upper())]; SRC = 'NOAA MRMS (pubblico dominio)'
elif REG == 'na':
    last = eccc_last(); STEP, N = 12, 16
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
if (REG in ('japan', 'na') and meta.get('cov') != 2) or meta.get('w') not in (None, W): meta = {'frames': []}
have = {f['t']: f for f in meta.get('frames', []) if not f.get('fc') and f.get('ns', f.get('ch', 0) + 1) >= full and os.path.exists(os.path.join(LIVE, 'radar', f['f'])) and os.path.exists(os.path.join(LIVE, 'radar', 'v' + f['f']))}
frames = []
_T0 = time.time()
for t in want[::-1]:       # newest first, and what does not fit in two minutes comes at the next round
    ms = int(t.timestamp() * 1000)
    if ms in have: frames.append(have[ms]); continue
    if time.time() - _T0 > 120: break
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
try: frames += jma_forecast(last) if REG == 'japan' else [] if REG == 'taiwan' else NS['nowcast'](frames)
except Exception as e: log('previsione non fatta', repr(e)[:200])
try: NS['lightning'](frames, (LON0, LAT0, LON1, LAT1))
except Exception as e: log('fulmini non aggiunti', repr(e)[:200])
if REG in ('japan', 'taiwan', 'carib', 'guam', 'alaska'):      # the app reads only the pictures of the values: the coloured ones are kept as an empty dot
    for f in frames: Image.new('L', (1, 1)).save(os.path.join(LIVE, 'radar', f['f']))
keep = {f['f'] for f in frames} | {'v' + f['f'] for f in frames}
for p in glob.glob(os.path.join(LIVE, 'radar', '*.png')):
    if os.path.basename(p) not in keep: os.remove(p)
json.dump({'v': 3, 'cov': 2, 'rmax': NS['RMAX'], 'src': SRC, 'lev': NS['LEV'],
           'col': ['#%02x%02x%02x' % c[:3] for c in NS['COL']], 'w': W, 'h': H, **NS['lt_split'](frames, LIVE), 'frames': frames}, open(meta_p, 'w'))
log('fotogrammi', len(frames))

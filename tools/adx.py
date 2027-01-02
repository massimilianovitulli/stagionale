"""The one map of the page "Adesso": rain, snow and freezing rain now over a very large rectangle (Atlantic, Iceland, North Africa, Turkey, European Russia),
the last 3 hours and the next 2, every 15 minutes, plus the clouds by height.   python tools/adx.py OUTDIR      python tools/adx.py test

Rain     radar where there is one (EUMETNET OPERA, CC BY 4.0: the 1 km composite of the strongest echo, from 4 dBZ, joined with the 2 km rain rate from 0.03 mm/h. Against the airports that
         report rain, 25 Dec 2026: the rate alone from 0.1 mm/h saw 66 of 100, this 80-90, with false alarms on 8 dry airports of 100 instead of 2), elsewhere the estimate from the satellites at 2 km (NOAA Enterprise Rain Rate, blended; if it is missing H SAF H40B from Meteosat-12, EUMETSAT,
         CC BY 4.0: rain rate from the cloud temperature, calibrated by the microwave satellites). The satellite picture has classes, not values: each class takes the mean
         rate the radars measure under it. It arrives about 35 minutes late: the last one is carried forward with the motion of its own clouds.
Kind     share of snow and of freezing rain from ICON-EU (DWD, CC BY 4.0) and GFS (NOAA) temperatures brought to the height of the ground.
Next 2 h every point moves with the speed and direction measured in the last 45 minutes; growth and decay along the way from the hourly rain of ICON-EU, which knows the
         mountains: rain grows on the windward slope and dies on the lee.
Clouds   cloud top height every 15 minutes (EUMETSAT, CC BY 4.0) carried in the same way; under a high top the lower layers come from the models. No infrared picture is used.
All pictures share one Mercator box, so the map draws them without distortion. Files:
  r<time>.webp  grey, half as fine as 0.02 degrees: 0 dry, 1-254 rain rate on the log scale of the radars (tools/radar.py)
  k<hour>.png   RGB, a quarter of the size: R share of snow, G share of freezing rain (0-255), B air temperature at the height of the ground, (T + 52) * 2.5
  w<hour>.png   RGB, the whole world 720x361 (0.5 degrees, north at the top, from -180): R and G wind at 10 m, 128 + 2 * (m/s east, north); B temperature as above (GFS)
  c<time>.webp  RGB, half of the size (e<time>.webp: a quarter): R low, G middle, B high cloud (0-255)
  cov.png       grey, a quarter of the size: how much of the last frame is radar (255) or satellite estimate (0)
  index.json"""
import os, sys, io, re, json, time, glob, math, datetime as dt, urllib.request, urllib.parse
import numpy as np
from PIL import Image
from scipy import ndimage
HERE = os.path.dirname(os.path.abspath(__file__)); UTC = dt.timezone.utc; D2R = math.pi / 180
LO0, LO1, LA0, LA1 = -45.0, 62.0, 20.0, 74.0; PX = 0.04
merc = lambda la: np.log(np.tan(np.pi / 4 + np.asarray(la) * D2R / 2)) / D2R; inv = lambda y: (2 * np.arctan(np.exp(np.asarray(y) * D2R)) - np.pi / 2) / D2R
W = int(round((LO1 - LO0) / PX / 4)) * 4; H = int(round((merc(LA1) - merc(LA0)) / PX / 4)) * 4
RMAX = 150.0; PAST, FUT, STEP = 12, 8, 15
def lonlat(w, h): return LO0 + (np.arange(w) + .5) * (LO1 - LO0) / w, inv(merc(LA1) - (np.arange(h) + .5) * (merc(LA1) - merc(LA0)) / h)
def log(*a): print('[adx]', *a, flush=True)
UA = {'User-Agent': 'Foreclime/1.0 (github.com/massimilianovitulli/stagionale)'}
def get(url, timeout=90, tries=2):
    for k in range(tries):
        try: return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout).read()
        except urllib.error.HTTPError as e:
            if e.code in (400, 404): return None
            log('riprovo', url[:60], e.code)
        except Exception as e: log('riprovo', url[:60], str(e)[:60])
        time.sleep(3)
    return None
def enc(r): v = np.round(1 + 253 * np.log1p(np.clip(np.nan_to_num(r), 0, RMAX)) / np.log1p(RMAX)); return np.where(np.nan_to_num(r) < 0.05, 0, v).astype(np.uint8)
def dec(v): r = np.expm1((v.astype(np.float32) - 1) / 253 * np.log1p(RMAX)); r[v == 0] = 0; return r
def save(a, p): Image.fromarray(a).save(p, optimize=True)
def webp(a, p): Image.fromarray(a).save(p, 'WEBP', lossless=True, method=4, exact=True)      # the same numbers in 15-25% fewer bytes than PNG
def shrink(a, k): h, w = a.shape; return a[:h // k * k, :w // k * k].reshape(h // k, k, w // k, k).mean((1, 3))
def small(e, k=4):
    """the picture for the map seen from far: a plain average with the dry points around makes half of the light rain disappear; here a square with rain in at least a sixth keeps a rain between its mean and its strongest"""
    h, w = e.shape; b = e[:h // k * k, :w // k * k].reshape(h // k, k, w // k, k).astype(np.float32); n = (b > 0).sum((1, 3)); m = b.sum((1, 3)) / np.maximum(n, 1); return np.where(n >= 3, np.round(.5 * m + .5 * b.max((1, 3))), np.where(n > 0, 1, 0)).astype(np.uint8)
small2 = lambda e: (lambda b, n: np.where(n > 0, np.round(.5 * b.sum((1, 3)) / np.maximum(n, 1) + .5 * b.max((1, 3))), 0).astype(np.uint8))(e.reshape(e.shape[0] // 2, 2, e.shape[1] // 2, 2).astype(np.float32), (e.reshape(e.shape[0] // 2, 2, e.shape[1] // 2, 2) > 0).sum((1, 3)))
def grow(a, h, w): return np.array(Image.fromarray(a.astype(np.float32)).resize((w, h), Image.BILINEAR))
iso = lambda t: f'{t:%Y-%m-%dT%H:%M}:00Z'

# ------------------------------------------------------------------ radar: OPERA
_OPL, _MAP = {}, {}
def opera_links(now):
    q = urllib.parse.urlencode({'datetime': f'{iso(now - dt.timedelta(hours=4))[:16]}Z/{iso(now)[:16]}Z', 'standard_name': 'DBZH', 'format': 'ODIM'}); raw = get('https://api.meteogate.eu/eu-eumetnet-weather-radar/collections/observations/locations/0-20010-0-OPERA?' + q)
    for l in (json.loads(raw).get('links', []) if raw else []):
        m = re.search(r'OPERA@(\d{8}T\d{4})@0@DBZH\.h5$', l.get('href', ''))
        if m: _OPL[dt.datetime.strptime(m.group(1), '%Y%m%dT%H%M').replace(tzinfo=UTC)] = l['href']
def odim(t, kind):
    """one OPERA composite on our grid: value (-99 dry), NaN where no radar sees"""
    raw = (kind == 'DBZH' and t in _OPL and get(_OPL[t])) or get(f'https://s3.r1.cloud.eumetsat.int/openradar-24h/{t:%Y/%m/%d}/OPERA/COMP/OPERA@{t:%Y%m%dT%H%M}@0@{kind}.h5')
    if not raw: return None
    import h5py, pyproj
    f = h5py.File(io.BytesIO(raw), 'r'); A = lambda g: {k: (v.decode() if isinstance(v, bytes) else v) for k, v in g.attrs.items()}; wh = A(f['where']); ds = f['dataset1']; d1 = ds['data1']; w = {**(A(ds['what']) if 'what' in ds else {}), **(A(d1['what']) if 'what' in d1 else {})}; a = d1['data'][()].astype(np.float32); nod = a == w.get('nodata'); dry = a == w.get('undetect', -8888000.0); v = a * float(w.get('gain', 1)) + float(w.get('offset', 0)); v[nod | dry] = -99
    if a.shape[0] > 3000:      # 1 km: our squares are 3-4 km: the rain (not the decibels) averaged on 3 km; an echo alone in its 5 km is noise
        wet = (v >= 4) & (v < 70); few = ndimage.uniform_filter(wet.astype(np.float32), 5) < .2; q = np.where(wet & ~few, (10 ** (np.minimum(v, 58) / 10) / 200) ** .625, 0).astype(np.float32); v = ndimage.uniform_filter(q, 3)
    else: v = np.where(v >= .03, v, 0)
    if kind not in _MAP:
        P = pyproj.Proj(wh['projdef']); x0, y0 = P(wh['UL_lon'], wh['UL_lat']); lo, la = lonlat(W, H); GX, GY = np.meshgrid(lo, la); xs, ys = P(GX, GY); j = np.floor((xs - x0) / wh['xscale']); i = np.floor((y0 - ys) / wh['yscale']); ok = np.isfinite(i) & np.isfinite(j) & (i >= 0) & (i < a.shape[0]) & (j >= 0) & (j < a.shape[1]); _MAP[kind] = (np.where(ok, i, 0).astype(int), np.where(ok, j, 0).astype(int), ok)
    i, j, ok = _MAP[kind]; return np.where(ok & ~nod[i, j], v[i, j], np.nan).astype(np.float32)
def opera(t):
    """rain rate mm/h on our grid, NaN where no radar sees"""
    a, b = odim(t, 'DBZH'), odim(t, 'RATE')
    if a is None or b is None: return a if b is None else b
    return np.where(np.isfinite(a), np.where(np.isfinite(b), np.maximum(b, .85 * a), a), b)

# the national radars that our own app already has every 5 minutes (branch live): Italy (Radar-DPC, CC BY-SA 4.0) is missing from the European composite, so its picture is laid over it; box = west, width, north, height in degrees
NAT = {'it': ('', 5.99, 13.2, 47.4075, 11.115)}
def national(now, cache):
    """downloads the pictures not yet kept, one every 15 minutes"""
    for r, (d, *_) in NAT.items():
        try: J = json.loads(get(f'https://raw.githubusercontent.com/massimilianovitulli/stagionale/live/{d}radar.json?t={int(time.time() // 120)}'))
        except Exception as e: log('radar', r, 'non letto', repr(e)[:60]); continue
        for f in J['frames']:
            t = dt.datetime.fromtimestamp(f['t'] / 1000, UTC); q = os.path.join(cache, f'i{r}{t:%Y%m%d%H%M}.png')
            if f.get('fc') or t.minute % 15 or os.path.exists(q) or now - t > dt.timedelta(hours=4): continue
            raw = get(f'https://raw.githubusercontent.com/massimilianovitulli/stagionale/live/{d}radar/v{f["f"]}?v={f["t"]}')
            if raw: open(q, 'wb').write(raw)
    for f in glob.glob(os.path.join(cache, 'i*.png')):
        if now - dt.datetime.strptime(os.path.basename(f)[-16:-4], '%Y%m%d%H%M').replace(tzinfo=UTC) > dt.timedelta(hours=4): os.remove(f)
_NM = {}
def nat_pic(q, r):
    """one national picture on our grid: window, rain, where the radars see"""
    d, w0, dw, n0, dh = NAT[r]; lo, la = lonlat(W, H); a = np.array(Image.open(q).convert('RGB'))[..., 0]; h, w = a.shape; j, i = np.floor((lo - w0) / dw * w).astype(int), np.floor((n0 - la) / dh * h).astype(int); J, I = np.nonzero((j >= 0) & (j < w))[0], np.nonzero((i >= 0) & (i < h))[0]
    see = a != 255; k = max(1, round(PX / (dw / w))); v = ndimage.uniform_filter(dec(np.where(see, a, 0)), k); return np.s_[I[0]:I[-1] + 1, J[0]:J[-1] + 1], v[i[I]][:, j[J]], see[i[I]][:, j[J]]
def overlay(R, C, t, cache):
    """the national pictures over the rain R (mm/h) and the mask C of what the radars see. A picture that is late (up to an hour) is replaced by the last one carried forward along its own motion"""
    T = lambda f: dt.datetime.strptime(os.path.basename(f)[-16:-4], '%Y%m%d%H%M').replace(tzinfo=UTC)
    for r in NAT:
        q = os.path.join(cache, f'i{r}{t:%Y%m%d%H%M}.png'); late = 0
        if not os.path.exists(q):
            F = sorted(f for f in glob.glob(os.path.join(cache, f'i{r}*.png')) if T(f) < t)
            if not F or t - T(F[-1]) > dt.timedelta(minutes=60): continue
            q = F[-1]; late = (t - T(q)).total_seconds() / 60
            if q not in _NM:
                _NM[q] = None
                if len(F) > 2: a, b = nat_pic(F[-3], r)[1], nat_pic(q, r)[1]; _NM[q] = flow.flow(np.log1p(a), np.log1p(b), (T(q) - T(F[-3])).total_seconds() / 60)
        S, v, m = nat_pic(q, r)
        if late and _NM.get(q): v = carry(v, *_NM[q], late)
        R[S] = np.where(m, v, R[S]); C[S] |= m
    return R, C

# ------------------------------------------------------------------ satellite: EUMETView pictures, always with their time (without it the tiles of two times are mixed)
EV = 'https://view.eumetsat.int/geoserver/wms?service=WMS&version=1.3.0&request='
R_E = 6378137 * D2R
def times():
    t = (get(EV + 'GetCapabilities') or b'').decode('utf8', 'ignore'); o = {}
    for n in ('mtg_fd:h40b', 'msg_fes:cth'):
        i = t.find('<Name>' + n + '</Name>'); m = re.search(r'default="(\d{4}-\d\d-\d\dT\d\d:\d\d)', t[i:t.find('</Layer>', i)]) if i > 0 else None; o[n] = dt.datetime.strptime(m.group(1), '%Y-%m-%dT%H:%M').replace(tzinfo=UTC) if m else None
    return o
def wms(layer, t, w, h):
    raw = get(EV + 'GetMap&crs=EPSG:3857&styles=&transparent=true&format=image/png&tiled=false&layers=%s&time=%s&width=%d&height=%d&bbox=%.1f,%.1f,%.1f,%.1f' % (layer, iso(t), w, h, LO0 * R_E, float(merc(LA0)) * R_E, LO1 * R_E, float(merc(LA1)) * R_E), 120)
    return np.array(Image.open(io.BytesIO(raw)).convert('RGBA')) if raw and raw[:4] == b'\x89PNG' else None
_NK = {}
def noaa(t):
    """rain rate mm/h of the NOAA blended satellites (GOES, Himawari, Meteosat; 2 km, every 10 minutes, 12 minutes late, public domain) on our grid, None when there is no picture within 6 minutes.
    Against the European radars (25 Dec 2026, 11 pictures, 34-49 N): share of the rainy area found (IoU at 0.2 mm/h) 0.18 against 0.01 of H40B, detail four times finer: it takes the place of H40B where no radar sees"""
    import h5py
    B = 'https://noaa-enterprise-rainrate-pds.s3.amazonaws.com/'; h = f'{t:%Y/%m/%d/%H}'
    if h not in _NK or t > dt.datetime.now(UTC) - dt.timedelta(minutes=75): _NK[h] = re.findall(r'<Key>([^<]+GLB-5[^<]+)</Key>', (get(B + f'?list-type=2&prefix=BLEND/RainRate-Blend-INST/{h}/') or b'').decode('utf8', 'ignore'))
    T = lambda k: dt.datetime.strptime(re.search(r'_s(\d{12})', k).group(1), '%Y%m%d%H%M').replace(tzinfo=UTC); K = [k for k in _NK[h] if abs((T(k) - t).total_seconds()) <= 360]
    raw = K and get(B + min(K, key=lambda k: abs((T(k) - t).total_seconds())), 120)
    if not raw: return None
    d = h5py.File(io.BytesIO(raw), 'r')['RRQPE']; lo, la = lonlat(W, H); i0, i1 = int((70 - LA1) / .02), int((70 - LA0) / .02) + 3; i0 = max(i0, 0); j0, j1 = int((LO0 + 180) / .02) - 2, int((LO1 + 180) / .02) + 3; v = d[i0:i1, j0:j1]; k = v >= 0
    m = ndimage.uniform_filter(k.astype(np.float32), 2); q = np.where(m > .4, ndimage.uniform_filter(np.where(k, v * np.float32(.1), 0), 2) / np.maximum(m, .01), 0); i = np.round((70 - la) / .02).astype(int) - i0; j = np.clip(np.round((lo + 180) / .02).astype(int) - j0, 0, v.shape[1] - 1); o = np.zeros((H, W), np.float32); g = (i >= 0) & (i < v.shape[0]); o[g] = q[i[g]][:, j]; return o
HCOL = np.array([[204, 255, 204], [153, 230, 153], [102, 204, 102], [51, 179, 51], [51, 153, 204], [51, 102, 255], [0, 0, 255], [102, 0, 204], [153, 51, 204], [204, 0, 153], [128, 0, 128]], np.float32)
HVAL = np.array([0.6, 2.6, 5, 8, 12, 17, 22, 27, 34, 44, 55], np.float32)       # rates of the classes until the radars have corrected them
def h40_classes(a):
    """0 dry, 1-11 the class of the legend (0-2, 2-4, 4-7, 7-10, ... mm/h)"""
    c = a[..., :3].astype(np.float32); k = ((c[..., None, :] - HCOL) ** 2).sum(-1).argmin(-1) + 1; return np.where(a[..., 3] > 120, k, 0).astype(np.uint8)
# the colours of the cloud top height, from 320 m to 16 km in equal steps (read from the legend of the service)
CLEG = np.array([(0, 0, 0), (26, 11, 0), (52, 23, 0), (79, 35, 0), (103, 47, 0), (122, 36, 42), (141, 32, 60), (157, 18, 117), (177, 8, 160), (192, 0, 192), (149, 0, 221), (117, 0, 216), (80, 0, 230), (41, 0, 241), (0, 0, 255), (0, 19, 255), (0, 45, 255), (0, 69, 255), (0, 95, 255), (0, 121, 255), (0, 147, 255), (0, 169, 255), (0, 195, 255), (0, 220, 255), (0, 255, 255), (0, 248, 226), (0, 237, 180), (0, 224, 128), (0, 211, 80), (0, 199, 36), (15, 195, 0), (34, 200, 0), (55, 205, 0), (77, 210, 0), (102, 217, 0), (125, 223, 0), (150, 229, 0), (174, 234, 0), (197, 240, 0), (220, 246, 0), (255, 255, 0), (254, 241, 0), (254, 217, 0), (254, 193, 0), (254, 170, 0), (254, 148, 0), (254, 125, 0), (254, 102, 0), (254, 78, 0), (254, 53, 0), (254, 28, 0), (254, 3, 0), (236, 30, 30), (218, 58, 58), (200, 90, 90), (183, 120, 120), (169, 169, 169), (181, 181, 181), (193, 193, 193), (205, 205, 205), (218, 218, 218), (230, 230, 230), (243, 243, 243)], np.float32)
def cth_km(a):
    """height of the cloud top in km, 0 where the sky is clear"""
    c = a[..., :3].reshape(-1, 3); u, ix = np.unique(c, axis=0, return_inverse=True); k = np.concatenate([((u[i:i + 4000, None].astype(np.float32) - CLEG) ** 2).sum(-1).argmin(1) for i in range(0, len(u), 4000)]); z = (0.32 + k * (15.68 / (len(CLEG) - 1)))[ix.ravel()].reshape(a.shape[:2]); return np.where(a[..., 3] > 120, z, 0).astype(np.float32)

# ------------------------------------------------------------------ motion
import flow
from flow import carry

# ------------------------------------------------------------------ models: kind of precipitation, clouds, hourly rain
_D2 = []
def icon(run, h, names):
    """ICON-EU fields on a 0.0625 grid {name: (array, first latitude, first longitude, step)}, with the reader of the ICON-EU maps (tools/icon_d2.py)"""
    if not _D2:
        sys.path.insert(0, HERE); os.environ['MODEL'] = 'eu'; dem = os.environ.get('DEM', '/tmp'); av = sys.argv; sys.argv = [av[0], '/tmp/adx_unused']
        try: import icon_d2 as D2
        finally: sys.argv = av; os.environ['DEM'] = dem      # icon_d2 switches the relief off
        D2.LAT = np.arange(29.5, 70.51, .0625); D2.LON = np.arange(-23.5, 62.01, .0625); D2._IDX = None; _D2.append(D2)
    D2 = _D2[0]; D2.RUN = run.replace(tzinfo=None); o = {}
    for n in names:
        try: f = D2.field(D2.RUN, n, 0 if n == 'hsurf' else h)
        except Exception as e: log('ICON-EU', n, 'non letto', repr(e)[:90]); f = None
        if f is not None: o[n] = (np.asarray(f[2], np.float32).reshape(D2.LAT.size, D2.LON.size), float(D2.LAT[0]), float(D2.LON[0]), .0625)
        elif n == 't_2m': break
    return o
def gfs(run, h):
    import eccodes
    raw = get('https://nomads.ncep.noaa.gov/cgi-bin/filter_gfs_0p25.pl?dir=%2Fgfs.' + f'{run:%Y%m%d}%2F{run:%H}%2Fatmos&file=gfs.t{run:%H}z.pgrb2.0p25.f{h:03d}&var_TMP=on&var_DPT=on&var_LCDC=on&var_MCDC=on&var_HCDC=on&var_HGT=on&var_PRATE=on&lev_2_m_above_ground=on&lev_850_mb=on&lev_500_mb=on&lev_low_cloud_layer=on&lev_middle_cloud_layer=on&lev_high_cloud_layer=on&lev_surface=on&subregion=&leftlon={LO0 - 1}&rightlon={LO1 + 1}&toplat={LA1 + 1}&bottomlat={LA0 - 1}')
    if not raw or raw[:4] != b'GRIB': return {}
    p = f'/tmp/adx_{os.getpid()}.grb'; open(p, 'wb').write(raw); o = {}
    with open(p, 'rb') as fh:
        while True:
            g = eccodes.codes_grib_new_from_file(fh)
            if g is None: break
            s, lv, tl = eccodes.codes_get(g, 'shortName'), eccodes.codes_get(g, 'level'), eccodes.codes_get(g, 'typeOfLevel'); k = {'2t': 't_2m', '2d': 'td_2m', 'lcc': 'clcl', 'mcc': 'clcm', 'hcc': 'clch'}.get(s) or ('t850' if s == 't' and lv == 850 else 't500' if s == 't' and lv == 500 else 'hsurf' if s == 'orog' else 'rain' if s == 'prate' and eccodes.codes_get(g, 'stepType') == 'instant' else None)
            if k and k not in o: ni, nj = eccodes.codes_get(g, 'Ni'), eccodes.codes_get(g, 'Nj'); la, lo = eccodes.codes_get(g, 'latitudeOfFirstGridPointInDegrees'), eccodes.codes_get(g, 'longitudeOfFirstGridPointInDegrees'); v = eccodes.codes_get_values(g).reshape(nj, ni).astype(np.float32); la2 = eccodes.codes_get(g, 'latitudeOfLastGridPointInDegrees'); o[k] = (v if la < la2 else v[::-1], min(la, la2), lo - 360 if lo > 180 else lo, .25)
            eccodes.codes_release(g)
    return o
def onto(f, w, h):
    v, la0, lo0, st = f; lo, la = lonlat(w, h); y, x = np.meshgrid((la - la0) / st, (lo - lo0) / st, indexing='ij'); return ndimage.map_coordinates(v, [y, x], order=1, mode='constant', cval=np.nan)
def both(E, G, k, w, h):
    """ICON-EU where it is, GFS around it, with a soft join"""
    a = onto(E[k], w, h) if k in E else None; b = onto(G[k], w, h) if k in G else None
    if a is None or b is None: return a if b is None else b
    m = ndimage.uniform_filter(np.isfinite(a).astype(np.float32), 25); m = np.clip(2 * m - 1, 0, 1) * np.isfinite(a); return m * np.nan_to_num(a) + (1 - m) * b
_DEM = {}
def ground(w, h):
    """height of the ground on a grid of ours, from the reliefs of the app (static-data)"""
    if (w, h) not in _DEM:
        lo, la = lonlat(w, h); z = np.zeros((h, w), np.float32); D = os.environ.get('DEM', '/tmp')
        for f in ('dem_world', 'dem_eu'):
            try: q = np.load(f'{D}/{f}.npz')
            except Exception: continue
            La, Lo = q['lat'].astype(float), q['lon'].astype(float); A = q['z'].astype(np.float32); k = max(1, int((LO1 - LO0) / w / (Lo[1] - Lo[0]))); A = ndimage.uniform_filter(A, k); i, j = (la - La[0]) / (La[1] - La[0]), (lo - Lo[0]) / (Lo[1] - Lo[0]); v = ndimage.map_coordinates(A, np.meshgrid(i, j, indexing='ij'), order=1, mode='constant', cval=np.nan); z = np.where(np.isfinite(v), np.maximum(v, 0), z)
        _DEM[(w, h)] = z
    return _DEM[(w, h)]
def graupel(t2, t850, t500):
    """share of the showers that fall as graupel (soft hail), 0-1: cold air aloft over a milder ground (steep cooling between 850 and 500 hPa), frost already at 850 hPa, 0 to 7 degrees at the ground. All in Celsius"""
    up = lambda x, a, b: np.clip((x - a) / (b - a), 0, 1)
    return up(t850 - t500, 25, 28.5) * up(-t850, .5, 3) * up(t2, -.5, 1.2) * up(-t2, -8, -6)
def pack(s, fr, T, g):
    """picture of the kinds, two halves one over the other: above R snow, G freezing rain, B temperature; below R graupel"""
    a = np.stack([np.round(np.nan_to_num(s) * 255), np.round(np.nan_to_num(fr) * 255), tbyte(T)], -1); b = np.zeros_like(a); b[..., 0] = np.round(np.nan_to_num(g) * 255); return np.concatenate([a, b]).astype(np.uint8)
def kind(t2, td, t850, zm, z):
    """share of snow and of freezing rain. Temperature brought from the height of the model to the ground (6.5 °C/km), then the wet bulb (Tw = T - (T - Td) / 3): all snow below 0.5 °C, all rain above
    2 °C. Freezing rain: below zero at the ground with air above zero at 850 hPa (or higher than the ground at that level)"""
    T = t2 - .0065 * (z - zm); D = np.minimum(td - .0065 * (z - zm), T); Tw = T - (T - D) / 3; s = np.clip((2 - Tw) / 1.5, 0, 1); warm = np.clip((t850 - .3) / 1.2, 0, 1) * (z < 1200); fr = np.clip((.2 - T) / .7, 0, 1) * warm; return s * (1 - fr), fr

tbyte = lambda T: np.clip(np.round((np.nan_to_num(T) + 52) * 2.5), 0, 255)
# ------------------------------------------------------------------ the whole world: wind, temperature, centres of the lows, areas where tornadoes are possible (GFS, once an hour)
WF = {'10u': 'u', '10v': 'v', '2t': 't', '2d': 'd', 'prmsl': 'p', 'cape': 'cape', 'cin': 'cin', 'hlcy': 'srh', 'prate': 'rain', 'orog': 'z'}
def gfs_world(now):
    import eccodes
    for bk in (4, 10):
        run = now - dt.timedelta(hours=bk); run = run.replace(hour=run.hour // 6 * 6, minute=0, second=0, microsecond=0); h = round((now - run).total_seconds() / 3600)
        raw = get('https://nomads.ncep.noaa.gov/cgi-bin/filter_gfs_0p50.pl?dir=%2Fgfs.' + f'{run:%Y%m%d}%2F{run:%H}%2Fatmos&file=gfs.t{run:%H}z.pgrb2full.0p50.f{h // 3 * 3:03d}&' + '&'.join(f'var_{v}=on' for v in ('UGRD', 'VGRD', 'TMP', 'DPT', 'PRMSL', 'CAPE', 'CIN', 'HLCY', 'PRATE', 'HGT')) + '&' + '&'.join(f'lev_{l}=on' for l in ('10_m_above_ground', '2_m_above_ground', 'mean_sea_level', 'surface', '3000-0_m_above_ground', '500_mb', '850_mb')), 120)
        if not raw or raw[:4] != b'GRIB': continue
        f = f'/tmp/adxw_{os.getpid()}.grb'; open(f, 'wb').write(raw); o = {}
        with open(f, 'rb') as fh:
            while True:
                g = eccodes.codes_grib_new_from_file(fh)
                if g is None: break
                s, lv = eccodes.codes_get(g, 'shortName'), eccodes.codes_get(g, 'level'); k = {'u': 'u5', 'v': 'v5', 't': 't5'}.get(s) if lv == 500 else 't8' if s == 't' and lv == 850 else None if lv == 850 else WF.get(s)
                if k and k not in o and not (s == 'prate' and eccodes.codes_get(g, 'stepType') != 'instant'): o[k] = np.roll(eccodes.codes_get_values(g).reshape(361, 720).astype(np.float32), 360, 1)       # north at the top, from -180
                eccodes.codes_release(g)
        os.remove(f)
        if all(k in o for k in ('u', 'v', 't', 'p')): return o, run + dt.timedelta(hours=h // 3 * 3)
    return None, None
WLO, WLA = np.arange(720) * .5 - 180, 90 - np.arange(361) * .5
def lows_now(p, z):
    """closed lows of the sea-level pressure (Pa): [lon, lat, hPa, how deep in hPa against the circle at 500 km]"""
    q = ndimage.gaussian_filter(p / 100, 1.2, mode=('nearest', 'wrap')); mn = q == ndimage.minimum_filter(q, 11, mode=('nearest', 'wrap')); o = []
    for i, j in zip(*np.nonzero(mn)):
        la, lo = WLA[i], WLO[j]
        if abs(la) > 76 or z[i, j] > 900: continue
        a = np.arange(0, 360, 15) * D2R; y, x = i - np.sin(a) * 9, j + np.cos(a) * 9 / max(.25, math.cos(la * D2R)); ring = ndimage.map_coordinates(q, [y, x % 720], order=1, mode='nearest'); d = float(ring.min() - q[i, j])
        if d >= 1.2: o.append([float(lo), float(la), int(round(p[max(0, i - 1):i + 2, max(0, j - 1):j + 2].min() / 100)), round(d, 1)])
    o.sort(key=lambda r: -r[3]); return o[:60]
def tornado_zones(w):
    """Areas where a tornado is possible NOW: energy (CAPE), rotation of the low-level wind (helicity 0-3 km), shear up to 500 hPa, a low cloud base and rain at the same time. Index = CAPE * helicity / 160000 (the
    energy-helicity index of the US storm centre): level 1 from 0.6, level 2 from 1.5, level 3 from 3. Not a warning, not a sighting: [lon, lat, level]"""
    if not all(k in w for k in ('cape', 'srh', 'u5', 'v5', 'd', 'rain')): return []
    sg = np.where(WLA[:, None] < 0, -1, 1); base = 125 * np.maximum(w['t'] - w['d'], 0); sh = np.hypot(w['u5'] - w['u'], w['v5'] - w['v']); e = w['cape'] * np.maximum(w['srh'] * sg, 0) / 160000
    ok = (w['cape'] > 300) & (sh > 14) & (base < 1500) & (ndimage.maximum_filter(w['rain'], 3) * 3600 > .3) & (w.get('cin', 0 * e) > -150) & (np.abs(WLA)[:, None] < 65); e = np.where(ok, e, 0); lab, n = ndimage.label(e >= .6, np.ones((3, 3))); o = []
    for k in range(1, n + 1):
        i, j = np.nonzero(lab == k); v = e[i, j]; m = int(v.argmax()); lv = 3 if v.max() >= 3 else 2 if v.max() >= 1.5 else 1
        if len(v) < 2 and lv < 2: continue
        o.append([float(WLO[j[m]]), float(WLA[i[m]]), lv])
    o.sort(key=lambda r: -r[2]); return o[:40]

def model_rain(now):
    """hourly ICON-EU rain of our branch raingrid (mm/h) on the grid of the motion"""
    try:
        B = 'https://raw.githubusercontent.com/massimilianovitulli/stagionale/raingrid/eu/'; I = json.loads(get(B + 'index.json')); return I, B
    except Exception as e: log('pioggia oraria non disponibile', repr(e)[:80]); return None, None

def main(out):
    os.makedirs(out, exist_ok=True); cache = os.path.join(out, 'src'); os.makedirs(cache, exist_ok=True); now = dt.datetime.now(UTC); T0 = time.time(); w2, h2, w4, h4 = W // 2, H // 2, W // 4, H // 4
    opera_links(now); q15 = lambda t: t.replace(minute=t.minute // 15 * 15, second=0, microsecond=0); last = max(_OPL) if _OPL else None; last = q15(last) if last and now - last < dt.timedelta(minutes=50) else q15(now - dt.timedelta(minutes=12)); base = [last - dt.timedelta(minutes=15 * k) for k in range(PAST, -1, -1)]
    # ---- what we have not yet: radar and satellite at every step, kept in src/ until they are 4 hours old
    p = lambda k, t: os.path.join(cache, f'{k}{t:%Y%m%d%H%M}.npz')
    for t in base:
        if not os.path.exists(p('q', t)):
            F = opera(t)
            if F is not None: np.savez_compressed(p('q', t), v=enc(F), m=np.packbits(np.isfinite(F)))
    national(now, cache)
    have0 = lambda k: glob.glob(os.path.join(cache, k + '*.npz'))
    TT = times(); th, tc = TT['mtg_fd:h40b'], TT['msg_fes:cth']; log('ultimi dati: radar', max(_OPL) if _OPL else None, 'satellite pioggia', th, 'nubi', tc)
    sat = [th - dt.timedelta(minutes=10 * k) for k in range(0, 21)] if th else []; cl = [q15(tc) - dt.timedelta(minutes=15 * k) for k in range(0, 13)] if tc else []
    no = 0
    for L, k, lay, fn in ((sat, 'h', 'mtg_fd:h40b', h40_classes), (cl, 'c', 'msg_fes:cth', lambda a: np.round(cth_km(a) * 15).astype(np.uint8))):
        for t in L:
            if os.path.exists(p(k, t)): continue
            if time.time() - T0 > 420: log('tempo: rimando il resto delle immagini da satellite'); break
            if no >= 3: log('EUMETView rifiuta: riprovo al prossimo giro'); break       # a polite client: a pause between pictures, stop after three refusals, the rest at the next round
            time.sleep(2.5); a = wms(lay, t, w2, h2); no = no + 1 if a is None else 0
            if a is not None: np.savez_compressed(p(k, t), v=fn(a))
    for k in range(1, 23):      # the satellite rain at 2 km, every 10 minutes
        t = now.replace(minute=now.minute // 10 * 10, second=0, microsecond=0) - dt.timedelta(minutes=10 * k)
        if os.path.exists(p('n', t)): continue
        if time.time() - T0 > 420: break
        try: v = noaa(t)
        except Exception as e: v = None; log('NOAA', f'{t:%H:%M}', repr(e)[:90])
        if v is not None: np.savez_compressed(p('n', t), v=enc(v))
        elif k > 3 and not have0('n'): break
    have = lambda k: {dt.datetime.strptime(os.path.basename(f)[1:-4], '%Y%m%d%H%M').replace(tzinfo=UTC): f for f in glob.glob(os.path.join(cache, k + '*.npz'))}
    for k in 'oqhcn':
        for t, f in have(k).items():
            if now - t > dt.timedelta(hours=4): os.remove(f)
    HO, HH, HC, HN = have('q'), have('h'), have('c'), have('n'); base = [t for t in base if t in HO]
    if not base: log('nessun radar: resta quello che è pubblicato'); return False
    ld = lambda f: np.load(f)['v']; cov = lambda f: np.unpackbits(np.load(f)['m'])[:W * H].reshape(H, W).astype(bool)
    # ---- rate of the satellite classes = what the radars measure under them, on the pictures at the same time (shrunk towards the first guess)
    val = HVAL.copy(); num, den = np.zeros(12), np.zeros(12)
    for t in base:
        if t not in HH: continue
        R = shrink(np.where(cov(HO[t]), dec(ld(HO[t])), np.nan), 2); K = ld(HH[t])[:h2, :w2]; ok = np.isfinite(R)
        num += np.bincount(K[ok], R[ok], 12); den += np.bincount(K[ok], minlength=12)
    val = (num[1:] + 3000 * HVAL) / (den[1:] + 3000); val = np.maximum.accumulate(np.clip(val, .15, 60)); log('classi del satellite in mm/h', np.round(val, 1).tolist())
    LUT = np.concatenate([[0], val]).astype(np.float32); sat_f = {t: grow(ndimage.gaussian_filter(LUT[ld(f)[:h2, :w2]], 1.0), H, W) for t, f in HH.items()} if len(HN) < 4 else {}
    if not sat_f: sat_f = {t: ndimage.gaussian_filter(dec(ld(f)), .6) for t, f in HN.items()}
    fine = len(HN) >= 4; log('pioggia da satellite:', 'NOAA 2 km' if fine else 'H40B', len(sat_f), 'immagini, ultima', max(sat_f) if sat_f else None)
    lg = lambda r: np.log1p(r)
    def sat_at(t):
        """the satellite rain at a time: the nearest picture carried there"""
        if not sat_f: return np.zeros((H, W), np.float32)
        s = min(sat_f, key=lambda x: abs((x - t).total_seconds())); m = (t - s).total_seconds() / 60; return sat_f[s] if abs(m) < 1 else carry(sat_f[s], SU, SV, m)
    st = sorted(sat_f); SU = SV = np.zeros((H, W), np.float32)
    if len(st) >= 4:
        q = [shrink(lg(sat_f[x]), 4) for x in st[-4:]]; u, v = flow.mean([flow.flow(q[i], q[i + 1], (st[i - 3] - st[i - 4]).total_seconds() / 60) for i in range(3)]); SU, SV = 4 * grow(u, H, W), 4 * grow(v, H, W); log('moto dal satellite da', len(q), 'immagini')
    # ---- kind of precipitation and clouds of the models, hour by hour
    end = base[-1] + dt.timedelta(minutes=15 * FUT); hours = [base[0].replace(minute=0) + dt.timedelta(hours=k) for k in range(12)]; hours = [t for t in hours if t <= end + dt.timedelta(hours=1)]; MG = {}; z = ground(w4, h4); ML = {}; run = now.replace(minute=0, second=0, microsecond=0)
    for v_ in hours:
        f = os.path.join(out, f'k{v_:%Y%m%d%H}.png'); g = p('m', v_)
        q = np.load(g) if os.path.exists(f) and os.path.exists(g) else {}
        if 'g2' in q and os.path.exists(f.replace('/k2', '/K2')): ML[v_] = q['c'].astype(np.float32) / 255; MG[v_] = q['g2'].astype(np.float32); continue
        E, G = {}, {}
        for bk in (3, 9):
            r = now - dt.timedelta(hours=bk); r = r.replace(hour=r.hour // 6 * 6, minute=0, second=0, microsecond=0)
            if v_ < r: r -= dt.timedelta(hours=6)
            E = icon(r, int((v_ - r).total_seconds() // 3600), ['t_2m', 'td_2m', 'clcl', 'clcm', 'clch'] + (['hsurf'] if 'hs' not in _MAP else []))
            if 't_2m' in E: break
        if 'hsurf' in E: _MAP['hs'] = E['hsurf']
        if 'hs' in _MAP: E['hsurf'] = _MAP['hs']
        for bk in (4, 10):
            r = now - dt.timedelta(hours=bk); r = r.replace(hour=r.hour // 6 * 6, minute=0, second=0, microsecond=0)
            if v_ < r: r -= dt.timedelta(hours=6)
            G = gfs(r, int((v_ - r).total_seconds() // 3600))
            if 't_2m' in G: break
        X = {n_: both(E, G, n_, w4, h4) for n_ in ('t_2m', 'td_2m', 't850', 't500', 'hsurf', 'clcl', 'clcm', 'clch')}      # the height of the ground is joined in the same way as the temperature, so the pair stays consistent
        if any(X[n_] is None for n_ in ('t_2m', 'td_2m', 't850', 'hsurf')): log('tipo di precipitazione non disponibile per', v_, sorted(E), sorted(G)); continue
        s, fr = kind(X['t_2m'] - 273.15, X['td_2m'] - 273.15, X['t850'] - 273.15, X['hsurf'], z); TT_ = X['t_2m'] - 273.15 - .0065 * (z - X['hsurf']); save(np.concatenate([np.round(np.nan_to_num(np.stack([s, fr], -1)) * 255), tbyte(TT_)[..., None]], -1).astype(np.uint8), f); gr = graupel(TT_, X['t850'] - 273.15, X['t500'] - 273.15) if X['t500'] is not None else 0 * TT_; save(pack(s, fr, TT_, gr), f.replace('/k2', '/K2'))
        if all(X[n_] is not None for n_ in ('clcl', 'clcm', 'clch')): c = np.clip(np.nan_to_num(np.stack([X['clcl'], X['clcm'], X['clch']], -1)) / 100, 0, 1); ML[v_] = c.astype(np.float32); MG[v_] = ndimage.gaussian_filter(np.maximum(np.nan_to_num(onto(G['rain'], w4, h4)) * 3600, 0), 1.5) if 'rain' in G else np.zeros((h4, w4), np.float32); np.savez_compressed(g, c=np.round(c * 255).astype(np.uint8), g2=MG[v_].astype(np.float16))
        log('tipo e nubi', v_, 'ICON' if 't_2m' in E else '-', 'GFS' if 't_2m' in G else '-', round(time.time() - T0), 's')
    I, Bu = model_rain(now); MH, MR_ = {}, {}
    lx, ly = lonlat(w4, h4); inside = ndimage.gaussian_filter(((lx[None, :] > -22) & (lx[None, :] < 34) & (ly[:, None] > 31) & (ly[:, None] < 70)).astype(np.float32), 8)
    def mod(t):
        """rain of the models at a time, mm/h: ICON-EU in its area, GFS around it"""
        a = eu(t); h0 = t.replace(minute=0); g0, g1 = MG.get(h0), MG.get(h0 + dt.timedelta(hours=1)); g0 = g1 if g0 is None else g0; g1 = g0 if g1 is None else g1
        if g0 is None: return a
        g = g0 + (g1 - g0) * t.minute / 60; return g if a is None else inside * a + (1 - inside) * g
    def eu(t):
        if not I: return None
        ms = t.timestamp() * 1000; i = next((i for i, x in enumerate(I['hours']) if x - 3600e3 <= ms < x), None)
        if i is None: return None
        if i not in MH:
            raw = get(Bu + f'{dt.datetime.fromtimestamp(I["hours"][i] / 1000, UTC):%Y%m%d%H}.png'); MH[i] = None
            if raw:      # R rain, G snow on the log scale, B 255 = outside
                g = np.array(Image.open(io.BytesIO(raw)).convert('RGB')); q = np.where(g[..., 2] == 255, 0, dec(g[..., 0]) + dec(g[..., 1])); MR_[i] = q[::-1]; MH[i] = ndimage.gaussian_filter(np.nan_to_num(onto((q[::-1], I['box'][3], I['box'][0], I['step'][0]), w4, h4)), 1.5)
        return MH[i]
    MF_ = {}
    def mod2(t):
        """the same rain with the detail of ICON-EU (7 km), for the areas without radars"""
        a = mod(t)
        if not I or a is None: return None
        ms = t.timestamp() * 1000; i = next((i for i, x in enumerate(I['hours']) if x - 3600e3 <= ms < x), None)
        if i is None or eu(t) is None: return None
        if i not in MF_: MF_[i] = ndimage.gaussian_filter(np.nan_to_num(onto((MR_[i], I['box'][3], I['box'][0], I['step'][0]), w2, h2)), .7)
        k = grow(inside, h2, w2); return k * MF_[i] + (1 - k) * grow(a, h2, w2)
    lo_, la_ = lonlat(w2, h2); view = np.cos(la_ * D2R)[:, None] * np.cos(lo_ * D2R)[None]; disc = lambda lim: ndimage.gaussian_filter((view > lim).astype(np.float32), 14); eye, seen = disc(.35), disc(.46)      # cosine of the angle from the point under the satellite (0°, 0°): beyond it the picture is too slanted
    # the rain of the 2 km models (ICON-D2, ICON-2I-RUC) from Morocco to Denmark: where no radar sees, and for the next two hours, the same grain as the radars
    import nowfine
    try: FN = nowfine.Fine('/tmp/rain2k.npz', *lonlat(W, H), old=4 * 3600)
    except Exception as e: FN = None; log('modelli a 2 km non disponibili', repr(e)[:80])
    def frame(t):
        C = cov(HO[t]); R, C = overlay(np.where(C, dec(ld(HO[t])), 0), C, t, cache); e = np.clip(ndimage.distance_transform_edt(shrink(C.astype(np.float32), 4) > .5) / 6, 0, 1); m = grow(e, H, W) * C; S = sat_at(t); A = mod(t)
        # cold cloud shields of winter fronts look like heavy rain to the infrared: the estimate cannot go far beyond the models (3 times their rain plus 1.2 mm/h, and light rain only where they have
        # none within 100 km). Where the satellite looks too low on the horizon the models alone
        if A is not None: near = ndimage.gaussian_filter(ndimage.maximum_filter(A, 13), 3); lim = np.where(near > .05, 2.5, .8) + 4 * near if fine else np.where(near > .05, 1.2, .5) + 3 * near; A2 = mod2(t); A2 = grow(grow(A, h2, w2) if A2 is None else A2, H, W); f2 = FN.at(t.timestamp()) if FN else None; A2 = A2 if f2 is None else np.where(f2[1], f2[0], A2); e_ = grow(eye, H, W); S = np.minimum(S, grow(lim, H, W)); S = e_ * np.maximum(S, np.where(A2 < .12, 0, .6 * A2)) + (1 - e_) * np.where(A2 < .1, 0, A2)      # low rain and snow clouds are not cold: the satellite misses them, part of the model stays
        return m * R + (1 - m) * S, m
    P, meta = {}, []
    for t in base: P[t], M = frame(t)
    # ---- the next two hours
    # the motion of the last half hour: two pairs of pictures, the latest weighs more
    b = base[-1]; hf = lambda t: shrink(lg(P[t]), 2); near2 = [t for t in base[-3:] if b - t <= dt.timedelta(minutes=46)]; PF = {}
    def pair(t0, t1):
        if (t0, t1) not in PF: PF[t0, t1] = flow.flow(hf(t0), hf(t1), (t1 - t0).total_seconds() / 60)
        return PF[t0, t1]
    if len(near2) > 1: u2, v2_ = flow.mean([pair(x, y) for x, y in zip(near2, near2[1:])]); u2, v2_ = flow.cap(u2, v2_, 170 / 60 / (2 * PX * 111 * .65))
    else: u2 = v2_ = np.zeros((h2, w2), np.float32)
    U, V = 2 * grow(u2, H, W), 2 * grow(v2_, H, W); u, v = shrink(u2, 2) / 2, shrink(v2_, 2) / 2; wet = shrink(lg(P[b]), 4) > .1; kmh = float(np.median(np.hypot(u, v)[wet])) * 4 * PX * 111 * .65 * 60 if wet.any() else 0; log('moto delle piogge da', len(near2), 'immagini, velocità tipica', round(kmh), 'km/h')
    NW = nowfine.Now('/tmp/rain2k.npz', *lonlat(W, H), P[b], M > .5, U, V, b.timestamp(), PX * 111 * .68); log('modelli a 2 km nella previsione:', 'sì' if NW.F else 'no')
    for k in range(1, FUT + 1):
        t = b + dt.timedelta(minutes=15 * k); F = carry(P[b], U, V, 15 * k) * .97 ** k; A = mod(t)
        if A is not None: g = np.clip((A + .3) / (carry(A, u, v, 15 * k) + .3), .3, 2.5) ** .7; g = grow(g, H, W); F = F * (g if NW.F is None else np.where(NW.A > 0, 1, g))
        P[t] = NW.at(F, flow.path(P[b].shape, U, V, 15 * k), 15 * k)      # no blur that grows with the time: the grain stays the same from now to two hours
    # ---- clouds: what the satellite sees on top, the layers below from the models
    ct = sorted(HC); CU = CV = np.zeros((h2, w2), np.float32); cz = {t: ld(HC[t])[:h2, :w2].astype(np.float32) / 15 for t in ct}
    CF = {}
    def cpair(x, y):
        if (x, y) not in CF: CF[x, y] = tuple(2 * grow(q, h2, w2) for q in flow.flow(shrink(cz[x], 2), shrink(cz[y], 2), (y - x).total_seconds() / 60, 11, ss=8, edge=True))
        return CF[x, y]
    if len(ct) >= 2: L = [t for t in ct[-3:] if ct[-1] - t <= dt.timedelta(minutes=46)]; L = L if len(L) > 1 else ct[-2:]; CU, CV = flow.mean([cpair(x, y) for x, y in zip(L, L[1:])]); log('moto delle nubi da', len(L), 'immagini')
    def clouds(t):
        h0 = t.replace(minute=0); w_ = t.minute / 60; A, B_ = ML.get(h0), ML.get(h0 + dt.timedelta(hours=1)); A = B_ if A is None else A; B_ = A if B_ is None else B_
        if A is None: return None
        m = np.stack([grow((1 - w_) * A[..., i] + w_ * B_[..., i], h2, w2) for i in range(3)], -1)
        if not cz: return m
        s = min(cz, key=lambda x: abs((x - t).total_seconds())); d = (t - s).total_seconds() / 60; Z = cz[s] if abs(d) < 1 else carry(cz[s], CU, CV, d, order=0); Z = ndimage.gaussian_filter(Z, .8); up = lambda a, b: np.clip((Z - a) / (b - a), 0, 1); anyc, over2, over6 = up(.1, .7), up(2, 3), up(6, 7)
        # each height is seen from above: the layer on top is certain, those hidden below it come from the models
        o = np.stack([np.maximum(anyc * (1 - over2), m[..., 0] * over2), np.maximum(over2 * (1 - over6), m[..., 1] * over6), over6], -1); return seen[..., None] * o + (1 - seen[..., None]) * m
    old = set(glob.glob(os.path.join(out, '[rkKcsmze][0-9]*.*'))) - {os.path.join(out, 'cov.png')}; keep = set()
    for t in sorted(P):
        f = f'r{t:%Y%m%d%H%M}.png'; e_ = enc(P[t]); w_ = f[:-3] + 'webp'; webp(e_, os.path.join(out, w_)); keep.add(w_); g_ = f.replace('r', 's'); save(small(e_), os.path.join(out, g_)); keep.add(g_); it = {'t': int(t.timestamp() * 1000), 'r': w_, 's': g_, 'k': f'k{(t + dt.timedelta(minutes=30)):%Y%m%d%H}.png', **({'fc': 1} if t > b else {})}; keep.add(it['k'])
        if t.minute in (0, 30):
            c = clouds(t)
            if c is not None: c = np.clip(c, 0, 1); g, e = f'c{t:%Y%m%d%H%M}.webp', f'e{t:%Y%m%d%H%M}.webp'; q16 = lambda x: np.round(x * 15).astype(np.uint8) * 17; webp(q16(c), os.path.join(out, g)); webp(q16(np.stack([shrink(c[..., i], 2) for i in range(3)], -1)), os.path.join(out, e)); keep |= {g, e}; it['c'], it['e'] = g, e      # e: half the detail, for slow lines and for the first look
        if not os.path.exists(os.path.join(out, it['k'])): it.pop('k')
        elif os.path.exists(os.path.join(out, 'K' + it['k'][1:])): 
            K_ = os.path.join(out, 'K' + it['k'][1:]); Kw = K_[:-3] + 'webp'; keep |= {os.path.basename(K_), os.path.basename(Kw)}; it['kk'] = os.path.basename(Kw)
            if not os.path.exists(Kw) or os.path.getmtime(Kw) < os.path.getmtime(K_): webp(np.array(Image.open(K_)), Kw)
        if t <= b and t.minute in (0, 30): z_ = f.replace('r', 'z'); save(enc(shrink(np.nan_to_num(P[t]), 2)), os.path.join(out, z_)); keep.add(z_)      # measured rain at half the detail, one picture each half hour: kept 30 hours for "Com'è andato il tuo viaggio"
        meta.append(it)
    # the motion between each picture and the next, for the app: rain above, clouds below (full pixels a minute x 50 + 128). From the last picture on, the motion of the forecast
    def mpic(f, r, c): q = np.concatenate([np.stack([x[0], x[1], 0 * x[0]], -1)[::4, ::4] for x in (r, c)]); save(np.clip(np.round(q * 2 * 50) + 128, 0, 255).astype(np.uint8), os.path.join(out, f))
    mpic('mf.png', (u2, v2_), (CU, CV))
    for i, it in enumerate(meta):
        t = sorted(P)[i]
        if t >= b: it['m'] = 'mf.png'; continue
        f = f'm{t:%Y%m%d%H%M}.png'; it['m'] = f; keep.add(f); t1 = sorted(P)[i + 1]; c0 = t.replace(minute=t.minute // 30 * 30); c1 = c0 + dt.timedelta(minutes=30)
        x, y = (min(cz, key=lambda q: abs((q - k).total_seconds())) for k in (c0, c1)) if cz else (None, None); mpic(f, pair(t, t1), cpair(x, y) if cz and y > x and abs((y - x).total_seconds() - 1800) < 600 else (CU, CV))
    save(np.round(shrink(M.astype(np.float32), 4) * 255).astype(np.uint8), os.path.join(out, 'cov.png')); uv = os.path.join(out, 'mot.png'); save(np.clip(np.round(np.stack([u, v, 0 * u], -1)[::4, ::4] * 4 * 60 / 1.2) + 128, 0, 255).astype(np.uint8), uv)      # the older format, one for all
    for f in old:
        q_ = os.path.basename(f)
        if q_[0] == 'z' and q_[1:13] >= f'{b - dt.timedelta(hours=30):%Y%m%d%H%M}': keep.add(q_)
        if q_ not in keep: os.remove(f)
    wh = now.replace(minute=0, second=0, microsecond=0); wf = os.path.join(out, 'world.json'); WJ = json.load(open(wf)) if os.path.exists(wf) else None
    if not WJ or 'f2' not in WJ or WJ['h'] != f'{wh:%Y%m%d%H}' or not os.path.exists(os.path.join(out, WJ['f'])):
        try:
            w_, vt = gfs_world(wh)
            if w_ is not None:
                f = f'w{wh:%Y%m%d%H}.png'; save(np.stack([np.clip(np.round(w_['u'] * 2 + 128), 0, 255), np.clip(np.round(w_['v'] * 2 + 128), 0, 255), tbyte(w_['t'] - 273.15)], -1).astype(np.uint8), os.path.join(out, f)); f2 = 'V' + f[1:]; C_ = lambda k: w_[k] - 273.15
                if all(k in w_ for k in ('t', 'd', 't8', 't5')): z_ = w_.get('z', 0 * w_['p']); s_, r_ = kind(C_('t'), C_('d'), C_('t8'), z_, z_); save(pack(s_, r_, C_('t'), graupel(C_('t'), C_('t8'), C_('t5'))), os.path.join(out, f2))
                L = lows_now(w_['p'], w_.get('z', 0 * w_['p'])); Z = tornado_zones(w_)
                [os.remove(os.path.join(out, x)) for x in ((WJ or {}).get('f'), (WJ or {}).get('f2')) if x and x not in (f, f2) and os.path.exists(os.path.join(out, x))]
                WJ = {'h': f'{wh:%Y%m%d%H}', 'f': f, **({'f2': f2} if os.path.exists(os.path.join(out, f2)) else {}), 't': int(vt.timestamp() * 1000), 'lows': L, 'tor': Z}; json.dump(WJ, open(wf, 'w')); log('mondo:', len(L), 'minimi,', len(Z), 'zone a rischio tornado, valido', vt, sorted(w_))
        except Exception as e: log('mondo non riuscito', repr(e)[:160])
    json.dump({'v': 1, 'old': sorted(q[1:13] for q in keep if q[0] == 'z'), 'world': WJ, 'box': [LO0, LA0, LO1, LA1], 'w': W, 'h': H, 'rmax': RMAX, 'made': int(time.time() * 1000), 'last': int(b.timestamp() * 1000), 'sat': th and int(th.timestamp() * 1000), 'cth': tc and int(tc.timestamp() * 1000), 'kmh': round(kmh), 'frames': meta,
               'src': 'EUMETNET OPERA · Radar-DPC (CC BY-SA 4.0) · NOAA Enterprise Rain Rate · EUMETSAT H SAF e Meteosat · Deutscher Wetterdienst ICON-EU (CC BY 4.0) · NOAA GFS'}, open(os.path.join(out, 'index.json'), 'w'), separators=(',', ':'))
    log('fatto', len(meta), 'immagini in', round(time.time() - T0), 's,', round(sum(os.path.getsize(os.path.join(out, f)) for f in keep if os.path.exists(os.path.join(out, f))) / 1e6, 1), 'MB'); return True

def test():
    ok = [0, 0]
    def chk(c, n): ok[0] += bool(c); ok[1] += 1; print('ok ' if c else 'NO ', n)
    lo, la = lonlat(W, H); chk(abs(la[0] - LA1) < .02 and abs(la[-1] - LA0) < .05 and abs(lo[0] + 45) < .03, f'grid {W}x{H}, corners'); r = np.array([[0, .02, .5, 5, 80]], np.float32); d = dec(enc(r)); chk(d[0, 0] == 0 and d[0, 1] == 0 and np.allclose(d[0, 2:], r[0, 2:], rtol=.03), 'rates back within 3 %')
    y, x = np.mgrid[0:400, 0:600]; blob = lambda cx, cy: 2 * np.exp(-((x - cx) ** 2 + (y - cy) ** 2) / 300) + np.exp(-((x - cx - 60) ** 2 + (y - cy + 90) ** 2) / 500); a, b = blob(250, 200).astype(np.float32), blob(262, 194).astype(np.float32); U, V = flow.flow(a, b, 45); chk(abs(U[200, 262] * 45 - 12) < 1.5 and abs(V[200, 262] * 45 + 6) < 1.5, 'motion: 12 east, 6 north'); F = carry(b, U, V, 45); i = np.unravel_index(F.argmax(), F.shape); chk(abs(i[1] - 274) < 3 and abs(i[0] - 188) < 3, 'carried on in the same direction')
    im = np.zeros((2, 3, 4), np.uint8); im[0, 0] = (204, 255, 204, 255); im[0, 1] = (102, 204, 102, 255); chk(h40_classes(im)[0].tolist() == [1, 3, 0], 'classes of the satellite rain'); im[1, 0] = (0, 0, 255, 255); im[1, 1] = (254, 3, 0, 255); q = cth_km(im)[1]; chk(3.3 < q[0] < 4.6 and 12 < q[1] < 14 and q[2] == 0, 'cloud top height from the colours')
    k = lambda t, td, t8, zm, z: [round(float(v), 2) for v in kind(*(np.float32(v) for v in (t, td, t8, zm, z)))]; chk(k(5, 3, 0, 0, 0) == [0, 0], 'rain at 5 °C'); chk(k(5, 4, -2, 100, 1300)[0] == 1, 'snow 1200 m higher'); chk(k(-1, -1.5, 4, 50, 50)[1] == 1, 'freezing rain'); chk(k(-1, -1.5, -5, 50, 50) == [1, 0], 'snow in a cold column'); 
    q = np.full((361, 720), 101500., np.float32); yy, xx = np.meshgrid(WLA, WLO, indexing='ij'); q -= 2500 * np.exp(-((yy - 45) ** 2 + ((xx - 10) * .7) ** 2) / 20); L = lows_now(q, 0 * q); chk(len(L) == 1 and abs(L[0][0] - 10) < .6 and abs(L[0][1] - 45) < .6 and 988 <= L[0][2] <= 992, f'one low found {L}')
    b = np.exp(-((yy - 35) ** 2 + (xx + 95) ** 2) / 6); w = {'cape': 2500 * b, 'srh': 300 * b, 'u': 0 * b, 'v': 0 * b, 'u5': 25 + 0 * b, 'v5': 0 * b, 't': 298 + 0 * b, 'd': 293 + 0 * b, 'rain': b / 900}; Z = tornado_zones(w); chk(len(Z) == 1 and Z[0][2] == 3 and Z[0][:2] == [-95, 35], f'tornado area {Z}')
    f_ = lambda *a: float(graupel(*map(np.float32, a))); chk(f_(3, -6, -36) > .9 and f_(3, 2, -20) == 0 and f_(-6, -12, -42) == 0 and f_(12, 1, -30) == 0 and pack(*[np.ones((3, 4))] * 4).shape == (6, 4, 3), 'graupel: cold air aloft over a mild ground')
    import tempfile; D = tempfile.mkdtemp(); a = np.zeros((600, 700), np.uint8); a[:, :350] = 255; a[300:340, 500:540] = enc(np.array([[10.]]))[0, 0]; t = dt.datetime(2026, 1, 1, tzinfo=UTC); Image.fromarray(a).save(D + '/iit202601010000.png'); R, C = overlay(np.zeros((H, W), np.float32), np.zeros((H, W), bool), t, D); lo, la = lonlat(W, H); i, j = np.argmin(abs(la - (47.4075 - 320 / 600 * 11.115))), np.argmin(abs(lo - (5.99 + 520 / 700 * 13.2))); chk(abs(R[i, j] - 10) < .5 and C[i, j] and not C[i, np.argmin(abs(lo - 8))], 'Italian radar laid in its place, no-radar part left out')
    print(ok[0], 'su', ok[1]); return ok[0] == ok[1]
if __name__ == '__main__':
    if sys.argv[1:] == ['test']: sys.exit(0 if test() else 1)
    sys.exit(0 if main(sys.argv[1]) else 1)

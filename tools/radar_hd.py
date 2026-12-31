"""The radars at their own resolution (1 km) for the zoomed map "Adesso", in squares: the phone asks only for those it shows. Branch 'radarhd', no history.
  eu  the European composite OPERA (EUMETNET, CC BY 4.0), 0.0125 x 0.01 degrees, every 15 minutes, last 3 hours: reflectivity at 1 km, with the rain rate of the 2 km product as a floor
  na  Canada and the northern United States from ECCC (Open Government Licence - Canada), United States from NOAA MRMS (public domain), 0.01 degrees, every 12 minutes, last 2 hours
OUT/<reg>/<yyyymmddHHMM>_<row><col>.webp, lossless grey: 0 dry, 1-254 rain (log scale of tools/radar.py), 255 where no radar sees. Squares with one value alone are not
written: the index says which value ('x'). OUT/index.json = {regs: {reg: {box [west, north, degrees east, degrees south], w, h, co, ro, frames: [{t, n, x: {square: value}}]}}}.
Usage: python tools/radar_hd.py OUT MINUTES (keeps going, publishing after every round) | test"""
import os, sys, io, re, json, time, glob, gzip, subprocess, urllib.request, urllib.parse, datetime as dt
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image
from scipy import ndimage
UTC = dt.timezone.utc; UA = {'User-Agent': 'Foreclime/1.0 (github.com/massimilianovitulli/stagionale)'}; RMAX = 150.
REG = {'eu': dict(box=(-25.0, 72.0, 70.0, 42.0), w=5600, h=4200, co=6, ro=5, step=15, n=13), 'na': dict(box=(-140.0, 72.0, 88.0, 50.0), w=8800, h=5000, co=9, ro=5, step=12, n=11)}
for r in REG.values(): r['w'] = r['w'] // r['co'] * r['co']; r['h'] = r['h'] // r['ro'] * r['ro']
def log(*a): print('[radar_hd]', *a, flush=True)
def get(u, t=60, v4=False):
    if v4: r = subprocess.run(['curl', '-4', '-s', '-f', '-m', str(t), '-A', UA['User-Agent'], u], capture_output=True); return r.stdout if r.returncode == 0 else None
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t) as r: return r.read()
    except Exception as e:
        if getattr(e, 'code', 0) != 404: log('errore', u[-70:], repr(e)[:70])
def axes(r): R = REG[r]; w, n, dw, dh = R['box']; return w + (np.arange(R['w']) + .5) * dw / R['w'], n - (np.arange(R['h']) + .5) * dh / R['h']
def enc(F): v = np.nan_to_num(F); q = np.where(v < .1, 0, np.clip(np.round(1 + 253 * np.log1p(np.clip(v, 0, RMAX)) / np.log1p(RMAX)), 1, 254)); return np.where(np.isfinite(F), q, 255).astype(np.uint8)

# ---------------- Europe
_IJ, _L = {}, {}
def links():
    now = dt.datetime.now(UTC); q = urllib.parse.urlencode({'datetime': f'{now - dt.timedelta(hours=1):%Y-%m-%dT%H:%MZ}/{now:%Y-%m-%dT%H:%MZ}', 'standard_name': 'DBZH', 'format': 'ODIM'})
    raw = get('https://api.meteogate.eu/eu-eumetnet-weather-radar/collections/observations/locations/0-20010-0-OPERA?' + q, 90)
    for l in (json.loads(raw).get('links', []) if raw else []):
        m = re.search(r'OPERA@(\d{8}T\d{4})@0@DBZH\.h5$', l.get('href', ''))
        if m: _L[dt.datetime.strptime(m.group(1), '%Y%m%dT%H%M').replace(tzinfo=UTC)] = l['href']
def odim(t, kind):
    raw = (kind == 'DBZH' and t in _L and get(_L[t], 120)) or get(f'https://s3.r1.cloud.eumetsat.int/openradar-24h/{t:%Y/%m/%d}/OPERA/COMP/OPERA@{t:%Y%m%dT%H%M}@0@{kind}.h5', 120)
    if not raw: return None
    import h5py, pyproj
    f = h5py.File(io.BytesIO(raw), 'r'); A = lambda g: {k: (v.decode() if isinstance(v, bytes) else v) for k, v in g.attrs.items()}; wh = A(f['where']); ds = f['dataset1']; d1 = ds['data1']
    w = {**(A(ds['what']) if 'what' in ds else {}), **(A(d1['what']) if 'what' in d1 else {})}; a = d1['data'][()].astype(np.float32); nod = a == w.get('nodata'); dry = a == w.get('undetect', -8888000.); v = a * np.float32(w.get('gain', 1)) + np.float32(w.get('offset', 0)); v[nod | dry] = -99
    if kind == 'DBZH':      # an echo alone in its 5 km is noise; the rest keeps its own 1 km (Marshall-Palmer, lightly smoothed over the grain of the single cells)
        wet = (v >= 4) & (v < 70); few = ndimage.uniform_filter(wet.astype(np.float32), 5) < .2; v = np.where(wet & ~few, (10 ** (np.minimum(v, 58) / 10) / 200) ** .625, 0).astype(np.float32); v = ndimage.gaussian_filter(v, .6)
    else: v = ndimage.gaussian_filter(np.where(v >= .03, v, 0).astype(np.float32), .7)
    if kind not in _IJ:
        log(kind, a.shape, 'passo', wh['xscale']); P = pyproj.Proj(wh['projdef']); x0, y0 = P(wh['UL_lon'], wh['UL_lat']); lo, la = axes('eu'); I, J, K = [], [], []
        for b in np.array_split(la, 12): X, Y = np.meshgrid(lo, b); xs, ys = P(X, Y); j = np.floor((xs - x0) / wh['xscale']); i = np.floor((y0 - ys) / wh['yscale']); ok = np.isfinite(i) & np.isfinite(j) & (i >= 0) & (i < a.shape[0]) & (j >= 0) & (j < a.shape[1]); I.append(np.where(ok, i, 0).astype(np.int32)); J.append(np.where(ok, j, 0).astype(np.int32)); K.append(ok)
        _IJ[kind] = np.concatenate(I), np.concatenate(J), np.concatenate(K)
    i, j, ok = _IJ[kind]; return np.where(ok & ~nod[i, j], v[i, j], np.nan).astype(np.float32)
def eu(t):
    a = odim(t, 'DBZH')
    if a is None: return None
    b = odim(t, 'RATE')
    if b is None: return a
    # the 2 km product has its own corrections: where it gives more, the 1 km picture is raised by that much, keeping its detail
    k = np.clip((ndimage.uniform_filter(np.nan_to_num(b), 5) + .05) / (.85 * ndimage.uniform_filter(np.nan_to_num(a), 5) + .05), 1, 3) * .85; return np.where(np.isfinite(a), a * k, b).astype(np.float32)

# ---------------- North America
GM = 'https://geo.weather.gc.ca/geomet?'; TOPCUT = 40.0      # the Canadian composite is asked for only north of here: further south MRMS is better and complete
S = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'radar_dach.py')).read(); _N = {'np': np}; exec(S[S.index('ECOL = np.array'):S.index('def eccc_last')], _N); ECOL, EVAL = _N['ECOL'], _N['EVAL']      # the colours of the Canadian legend, kept in one place
def pieces():
    R = REG['na']; w0, n0, dw, dh = R['box']; pw, ph = R['w'] // 6, R['h'] // 4
    return [(i * ph, j * pw, ph, pw, (n0 - (i + 1) * ph * dh / R['h'], w0 + j * pw * dw / R['w'], n0 - i * ph * dh / R['h'], w0 + (j + 1) * pw * dw / R['w'])) for i in range(4) for j in range(6) if n0 - i * ph * dh / R['h'] > TOPCUT]
def wms(layer, style, b, w, h, t=None): q = dict(service='WMS', version='1.3.0', request='GetMap', layers=layer, styles=style, crs='EPSG:4326', bbox=','.join(f'{x:.5f}' for x in b), width=w, height=h, format='image/png', transparent='true', **({'time': f'{t:%Y-%m-%dT%H:%M}:00Z'} if t else {})); raw = get(GM + urllib.parse.urlencode(q), 60, True); return np.array(Image.open(io.BytesIO(raw)).convert('RGBA')) if raw and raw[:4] == b'\x89PNG' else None
_C = {}
def canada(t):
    R = REG['na']; L = pieces(); o = np.zeros((R['h'], R['w']), np.float32); bad = 0
    with ThreadPoolExecutor(5) as ex:
        if 'c' not in _C:
            c = np.zeros((R['h'], R['w']), bool); G = list(ex.map(lambda p: wms('RADAR_COVERAGE_RRAI.INV', '', p[4], p[3], p[2]), L))
            if any(g is None for g in G): log('area dei radar canadesi non letta'); return None
            for (i, j, h, w, _), g in zip(L, G): c[i:i + h, j:j + w] = g[..., 3] < 60
            _C['c'] = c; log('area dei radar canadesi', round(float(c.mean()), 2))
        J = [(p, l) for p in L for l in EVAL]
        for ((i, j, h, w, _), l), a in zip(J, ex.map(lambda q: wms(q[1], EVAL[q[1]][0], q[0][4], q[0][3], q[0][2], t), J)):
            if a is None: bad += 1; continue
            on = a[..., 3] > 0
            if not on.any(): continue
            c = a[on][:, :3].astype(np.float32); d = ((c[:, None] - ECOL) ** 2).sum(-1); v = np.zeros((h, w), np.float32); v[on] = np.where(d.min(1) < 3000, np.array(EVAL[l][1], np.float32)[d.argmin(1)], 0); o[i:i + h, j:j + w] = np.maximum(o[i:i + h, j:j + w], v)
    if bad > 2: log('Canada: riquadri mancanti', bad, 'su', len(J)); return None
    # classes are steps: the edges between two of them become slopes, the edge of the rain stays where it is
    wet = o > 0; m = ndimage.uniform_filter(wet.astype(np.float32), 5); o = np.where(wet, np.exp(ndimage.uniform_filter(np.log(np.where(wet, o, 1)), 5) / np.maximum(m, 1e-3)), 0).astype(np.float32); return np.where(_C['c'] | wet, o, np.nan)
def usa(t):
    raw = get(f'https://noaa-mrms-pds.s3.amazonaws.com/CONUS/PrecipRate_00.00/{t:%Y%m%d}/MRMS_PrecipRate_00.00_{t:%Y%m%d-%H%M}00.grib2.gz')
    if not raw: return None
    import eccodes
    g = eccodes.codes_new_from_message(gzip.decompress(raw))
    try: v = eccodes.codes_get_values(g).astype(np.float32); ni, nj = eccodes.codes_get(g, 'Ni'), eccodes.codes_get(g, 'Nj'); la1, lo1 = eccodes.codes_get(g, 'latitudeOfFirstGridPointInDegrees'), eccodes.codes_get(g, 'longitudeOfFirstGridPointInDegrees')
    finally: eccodes.codes_release(g)
    lo1 -= 360 if lo1 > 180 else 0; v = v.reshape(nj, ni); lo, la = axes('na'); j, i = np.rint((lo - lo1) / .01).astype(int), np.rint((la1 - la) / .01).astype(int); oj, oi = (j >= 0) & (j < ni), (i >= 0) & (i < nj); o = np.full((len(la), len(lo)), np.nan, np.float32); q = v[i[oi]][:, j[oj]]; o[np.ix_(oi, oj)] = np.where(q >= 0, q, np.nan); return o
def na(t):
    a, b = canada(t), usa(t)
    if a is None or b is None: return None
    return np.where(np.isnan(a), b, np.where(np.isnan(b), a, np.maximum(a, b)))
def eccc_last():
    m = re.search(r'<Dimension name="time"[^>]*default="([^"]+)"', (get(GM + 'service=WMS&version=1.3.0&request=GetCapabilities&layer=RADAR_1KM_RRAI', 60, True) or b'').decode('utf8', 'ignore')); return dt.datetime.strptime(m.group(1)[:16], '%Y-%m-%dT%H:%M').replace(tzinfo=UTC) if m else None

# ---------------- rounds
def cut(out, r, n, V):
    R = REG[r]; tw, th = R['w'] // R['co'], R['h'] // R['ro']; x = {}; J = []
    for i in range(R['ro']):
        for j in range(R['co']):
            q = V[i * th:i * th + th, j * tw:j * tw + tw]
            if q.min() == q.max(): x[f'{i}{j}'] = int(q[0, 0])
            else: J.append((q, f'{out}/{r}/{n}_{i}{j}.webp'))
    with ThreadPoolExecutor(4) as ex: list(ex.map(lambda q: Image.fromarray(q[0]).convert('RGB').save(q[1], lossless=True, quality=30, method=2), J))
    return x
def round_(out, ix, budget=420):
    T0 = time.time(); new = 0
    for r, fn in (('eu', eu), ('na', na)):
        R = REG[r]; os.makedirs(f'{out}/{r}', exist_ok=True); st = R['step']
        if r == 'eu': links(); last = max(_L) if _L else dt.datetime.now(UTC) - dt.timedelta(minutes=12); last = last.replace(minute=last.minute // 15 * 15, second=0, microsecond=0)
        else:
            last = eccc_last()
            if not last: log('nessun dato ECCC'); continue
            last = last.replace(minute=last.minute // 12 * 12)
        was = ix['regs'].get(r, {}).get('frames', []); old = {f['t']: f for f in was if not f.get('fc')}; FC = [f for f in was if f.get('fc')]; keep = {}
        for k in range(R['n']):       # newest first: what does not fit in the time of a round comes at the next one
            t = last - dt.timedelta(minutes=st * k); ms = int(t.timestamp() * 1000)
            if ms in old: keep[ms] = old[ms]; continue
            if time.time() - T0 > (budget * .5 if r == 'eu' else budget): continue
            try: t0 = time.time(); F = fn(t)
            except Exception as e: log(r, t, 'errore', repr(e)[:160]); F = None
            if F is None: log(r, f'{t:%H:%M}', 'non disponibile'); continue
            n = f'{t:%Y%m%d%H%M}'; keep[ms] = {'t': ms, 'n': n, 'x': cut(out, r, n, enc(F))}; new += 1; log(r, f'{t:%H:%M}', f'copertura {np.isfinite(F).mean():.0%} pioggia {np.nanmean(F >= .1):.1%} max {np.nanmax(F):.0f} mm/h', len(keep[ms]['x']), 'riquadri uguali', round(time.time() - t0), 's')
        lim = last.timestamp() * 1000 - (st * R['n']) * 6e4; keep.update({t: f for t, f in old.items() if t > lim and t not in keep}); fr = [keep[t] for t in sorted(keep)][-R['n']:]; w, nn, dw, dh = R['box']
        if r == 'eu' and fr and (not FC or f"f{dt.datetime.fromtimestamp(fr[-1]['t'] / 1000, UTC):%H%M}" not in FC[0]['n'][12:]):
            try: t0 = time.time(); FC = ahead(out, dt.datetime.fromtimestamp(fr[-1]['t'] / 1000, UTC), fr); new += 1; log('in', round(time.time() - t0), 's')
            except Exception as e: FC = []; log('previsione a 1 km non riuscita', repr(e)[:200])
        fr = fr + FC
        ix['regs'][r] = {'box': [w, dw, nn, dh], 'w': R['w'], 'h': R['h'], 'co': R['co'], 'ro': R['ro'], 'frames': fr}; names = {f['n'] for f in fr}
        for p in glob.glob(f'{out}/{r}/*.webp'):
            if os.path.basename(p).rsplit('_', 1)[0] not in names: os.remove(p)
    ix['made'] = int(time.time() * 1000); json.dump(ix, open(f'{out}/index.json', 'w'), separators=(',', ':')); return new
LAST = {}
def ahead(out, last, fr):
    """the next two hours of Europe at 1 km, every 15 minutes: the last picture along its own motion, joined to the 2 km models (tools/nowfine.py). Names <time>f<hour of the last picture>, so that a forecast is never taken for a measure"""
    import flow, nowfine
    T = [last - dt.timedelta(minutes=m) for m in (30, 15, 0)]
    for t in T:
        if t not in LAST: LAST[t] = eu(t)
    for t in list(LAST):
        if t not in T: LAST.pop(t)
    if LAST[last] is None or LAST[T[1]] is None: return []
    if not os.path.exists('/tmp/rain2k.npz') or time.time() - os.path.getmtime('/tmp/rain2k.npz') > 4800: nowfine.make('/tmp/rain2k.npz')
    P = [np.nan_to_num(LAST[t]) for t in T if LAST[t] is not None]; K = 3; H_, W_ = P[-1].shape; sm = lambda a: np.log1p(a[:H_ // K * K, :W_ // K * K].reshape(H_ // K, K, W_ // K, K).mean((1, 3))); L = [sm(a) for a in P]
    u, v = flow.mean([flow.flow(L[i], L[i + 1], 15) for i in range(len(L) - 1)]); kmx = REG['eu']['box'][2] / W_ * 111 * .65 * K; u, v = flow.cap(u, v, 170 / 60 / kmx); import cv2; U, V = (K * cv2.resize(q, (W_, H_), interpolation=cv2.INTER_LINEAR) for q in (u, v))
    lo, la = axes('eu'); see = np.isfinite(LAST[last]); NW = nowfine.Now('/tmp/rain2k.npz', lo, la, P[-1], see, U, V, last.timestamp(), .01 * 111); y = None; o = []
    for k in range(1, 9):
        y = flow.path((H_, W_), U, V, 15, 10, y); F = cv2.remap(P[-1].astype(np.float32), y[1], y[0], cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0) * .97 ** k; F = NW.at(F, y, 15 * k); t = last + dt.timedelta(minutes=15 * k); n = f'{t:%Y%m%d%H%M}f{last:%H%M}'
        o.append({'t': int(t.timestamp() * 1000), 'n': n, 'fc': 1, 'x': cut(out, 'eu', n, enc(np.where(see, F, np.nan)))})
    log('previsione a 1 km', len(o), 'immagini, modelli', 'sì' if NW.F else 'no'); return o
def publish(out):
    sh = '''cd "$0" && (test -d .git || git init -q -b radarhd) && git config user.name "Foreclime bot" && git config user.email "massimilianovitulli@users.noreply.github.com" && (git checkout -q --orphan n$RANDOM$RANDOM || true) && git add -A && git commit -qm "Radar HD $(date -u +%H:%M)" && timeout 200 git push -q -f "https://x-access-token:${GH_TOKEN}@github.com/${GITHUB_REPOSITORY}.git" HEAD:radarhd && du -sh --exclude=.git .'''
    r = subprocess.run(['bash', '-c', sh, out], capture_output=True, text=True); log('pubblicato' if r.returncode == 0 else 'PUBBLICAZIONE NON RIUSCITA', (r.stdout + r.stderr).replace(os.environ.get('GH_TOKEN') or '\0', '***')[-160:].strip()); return r.returncode == 0
def test():
    import tempfile
    d = tempfile.mkdtemp(); os.makedirs(d + '/eu'); R = REG['eu']; lo, la = axes('eu'); F = np.zeros((R['h'], R['w']), np.float32); F[np.abs(la - 45.46)[:, None] + np.abs(lo - 9.19) < .05] = 12; F[:, lo > 40] = np.nan; V = enc(F); x = cut(d, 'eu', '202601010000', V)
    assert len(x) == R['co'] * R['ro'] - 1 - R['ro'] and x['00'] == 0, x; p = [q for q in glob.glob(d + '/eu/*') if np.array(Image.open(q))[..., 0].max() < 255 or True]; hit = 0
    for q in p:
        a = np.array(Image.open(q).convert('RGB'))[..., 0]; i, j = int(q[-7]), int(q[-6]); y, xx = np.nonzero((a > 0) & (a < 255))
        if len(y): hit += 1; assert abs(la[i * R['h'] // R['ro'] + y].mean() - 45.46) < .02 and abs(lo[j * R['w'] // R['co'] + xx].mean() - 9.19) < .02; assert abs(np.expm1((a[y[0], xx[0]] - 1) / 253 * np.log1p(150)) - 12) < .4
    assert hit == 1; L = pieces(); assert len(L) == 18 and L[0][4][2] == 72 and L[-1][4][0] < 40; assert len(EVAL) == 2; print('prove riuscite', len(x), 'riquadri uguali')
if __name__ == '__main__':
    if sys.argv[1] == 'test': test(); sys.exit(0)
    out, mins = sys.argv[1], float(sys.argv[2]); os.makedirs(out, exist_ok=True); T = time.time(); ok = 0
    try: ix = json.load(open(f'{out}/index.json')); assert all((ix['regs'][r]['w'], ix['regs'][r]['h'], ix['regs'][r]['co'], ix['regs'][r]['ro']) == (REG[r]['w'], REG[r]['h'], REG[r]['co'], REG[r]['ro']) for r in ix['regs'])
    except Exception: ix = {'v': 1, 'regs': {}}
    while True:
        t0 = time.time()
        if round_(out, ix): ok += publish(out)
        if time.time() - T > mins * 60: break
        time.sleep(max(5, 240 - (time.time() - t0)))
    sys.exit(0 if ok else 1)

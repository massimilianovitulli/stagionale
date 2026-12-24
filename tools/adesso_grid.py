"""Fields of the map "Adesso" prepared once an hour by our server, so that phones download one small file per region and never
ask Open-Meteo hundreds of points themselves: temperature reduced to sea level, gusts, rain since local midnight.
Regions and boxes are those of adsModel() in index.html: it, eu, na, ca, sa, af, me, as, oc.

Sources (free model files, nothing bought, nothing asked point by point):
  temperature and gusts, it            ICON-2I (ItaliaMeteo-ARPAE, 2.2 km, MeteoHub): T_2M, VMAX_10M and HSURF. MeteoHub has one file per variable
                                       with every hour of the run, so the file is downloaded once per run and the coming hours are kept in the cache
  temperature and gusts, eu            ICON-EU (Deutscher Wetterdienst, 7 km): t_2m and vmax_10m of the valid hour only, hsurf once
  temperature and gusts, elsewhere     NOAA GFS 0.25° (public domain): the forecast hour of the latest run that is valid now,
  (and it, eu when ICON is missing)    through the NOMADS grib filter (TMP 2 m, GUST, APCP and HGT surface in one request per hour)
  rain, it and eu                      the hourly grids our 'raingrid' branch already has (ICON-2I 2.2 km, ICON-EU 7 km; tools/rain_grid.py):
                                       read from the branch, not downloaded again from the weather services
  rain elsewhere, and any hole         GFS, hour by hour, each hour from the run that was the newest for it (hours +1..+6 of every cycle)
Temperature is reduced to sea level with the model's own height (T + 0.0065 * z), as adsModel does with Open-Meteo's elevation: the app
goes back to the height of each place with the same 6.5 °C/km, so a place as high as its model cell gets the model's own value, inversion or not.
The fine ICON cells are then put on our coarser grid (0.125° it, 0.5° eu). A plain mean would mix valley floors with the ridges above them, and
under an inversion (cold pool in the valley, mild air on the ridge) the ridges, pushed down 6.5 °C/km, would make the whole cell falsely warm
where people live. So each of our cells takes the mean of its LOWEST THIRD of fine cells (by model height): valleys, plains and coasts, where
towns and stations are. The price: with an inversion the peaks of that cell are shown too cold. The app then adds what the stations say.

Rain since midnight = the sum of the hourly amounts of the hours that have really passed: every hour that ends after local midnight
and not after the valid hour. Local midnight: Europe/Rome for it; elsewhere the solar time zone of each cell, UTC + round(lon / 15) h
(index.json says which: "mid"). The civil time of a country can differ by an hour from it (Spain, France, western China).
Every hourly field is kept in OUT/cache, so each hour is downloaded once; the cache goes with the branch and is pruned after 30 h.

Writes OUT/<r>.png and OUT/index.json, published on the branch 'adesso' (one commit, force push). Each PNG is RGB, north at the top,
twice as tall as the grid:
  top half      R, G = temperature: 256 * R + G = round((T + 90) * 10), T in °C at sea level (0 = no data); B = gusts in km/h (255 = no data)
  bottom half   R, G = rain since midnight: 256 * R + G = round(mm * 10); B = 255 where there is no data
Usage: python tools/adesso_grid.py OUTDIR [--test]      env NOW=YYYYMMDDHH for a fixed hour (tests)"""
import os, sys, io, json, glob, time, datetime as dt, urllib.request, urllib.error
import numpy as np
OUT = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('--') else '/tmp/adesso'; TEST = '--test' in sys.argv
REPO = os.environ.get('GITHUB_REPOSITORY', 'massimilianovitulli/stagionale'); RAW = f'https://raw.githubusercontent.com/{REPO}/'
UA = {'User-Agent': 'Foreclime/1.0 (github.com/massimilianovitulli/stagionale)'}
UTC = dt.timezone.utc
# lat1, lat2, lon1, lon2 as in adsModel; step of our file in degrees
REG = {'it': (36, 47.5, 6, 19, 0.125), 'eu': (32, 72, -26, 46, 0.5), 'na': (26, 72, -140, -52, 0.5), 'ca': (7, 32.5, -118, -59, 0.25), 'sa': (-56, 13, -82, -34, 0.5),
       'af': (-36, 38, -18, 52, 0.5), 'me': (12, 46, 24.5, 78.5, 0.25), 'as': (-5, 55, 60, 140, 0.5), 'oc': (-49, -9, 110, 180, 0.5)}
RAINGRID = {'it': 'ICON-2I', 'eu': 'ICON-EU'}      # regions whose rain comes from our own hourly grids
OBS = {'it': '', 'eu': '', 'na': 'na', 'ca': 'am', 'sa': 'am', 'af': '', 'me': '', 'as': 'as', 'oc': 'oc'}     # station file of the branch 'live' for each region ('' = obs.json)
BACK = 25             # hours of rain kept behind the valid hour: enough for any local midnight
def log(*a): print('[adesso]', *a, flush=True)
def get(u, timeout=120, tries=3):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=timeout) as r: return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            log('riprovo', u[-70:], e); time.sleep(8 * (k + 1))
        except Exception as e: log('riprovo', u[-70:], str(e)[:80]); time.sleep(8 * (k + 1))
    return None

# ---------------------------------------------------------------- GFS
GLAT = np.arange(90, -90.01, -0.25); GLON = np.arange(0, 360, 0.25)        # the 0.25° grid: north first, from Greenwich eastwards
def gfs_url(run, f):
    return ('https://nomads.ncep.noaa.gov/cgi-bin/filter_gfs_0p25.pl?dir=%2Fgfs.' + run.strftime('%Y%m%d') + '%2F' + run.strftime('%H') + '%2Fatmos'
            f'&file=gfs.t{run:%H}z.pgrb2.0p25.f{f:03d}&var_TMP=on&var_GUST=on&var_APCP=on&var_HGT=on&var_UGRD=on&var_VGRD=on&lev_2_m_above_ground=on&lev_10_m_above_ground=on&lev_surface=on')
def gfs_decode(raw):
    """GRIB2 bytes -> {'t': 2 m temperature °C, 'g': gusts km/h, 'z': model height m, 'acc': rain from the start of the run mm} on the 0.25° grid.
    The rain total is the message that starts at hour 0 ('0-7 hour acc'), not the 6-hour bucket ('6-7 hour acc') that the same file carries."""
    import eccodes
    p = f'/tmp/adesso_{os.getpid()}.grib2'; open(p, 'wb').write(raw); o = {}
    with open(p, 'rb') as fh:
        while True:
            g = eccodes.codes_grib_new_from_file(fh)
            if g is None: break
            try:
                key = (eccodes.codes_get(g, 'discipline'), eccodes.codes_get(g, 'parameterCategory'), eccodes.codes_get(g, 'parameterNumber')); lev = eccodes.codes_get_long(g, 'typeOfFirstFixedSurface')
                nm = {(0, 0, 0): 't', (0, 2, 22): 'g', (0, 3, 5): 'z', (0, 1, 8): 'acc', (0, 2, 2): 'u', (0, 2, 3): 'v'}.get(key)
                if nm in ('u', 'v') and (lev != 103 or eccodes.codes_get_long(g, 'scaledValueOfFirstFixedSurface') != 10): continue      # the wind at 10 m only
                if nm is None or (nm == 't' and lev != 103) or (nm in ('g', 'z', 'acc') and lev != 1): continue
                if nm == 'acc' and not str(eccodes.codes_get(g, 'stepRange')).startswith('0-'): continue
                ni, nj = eccodes.codes_get(g, 'Ni'), eccodes.codes_get(g, 'Nj')
                if (nj, ni) != (GLAT.size, GLON.size): raise ValueError(f'griglia {ni}x{nj} inattesa')
                v = eccodes.codes_get_values(g).astype(np.float32).reshape(nj, ni)
                if eccodes.codes_get(g, 'latitudeOfFirstGridPointInDegrees') < 0: v = v[::-1]
                o[nm] = v - 273.15 if nm == 't' else v * 3.6 if nm == 'g' else v
            finally: eccodes.codes_release(g)
    os.remove(p); return o
_GFS = {}
def gfs(run, f):
    """one download per (run, hour) in a process; None if it is not there"""
    if (run, f) not in _GFS:
        raw = FETCH(gfs_url(run, f)); d = None
        if raw and raw[:4] == b'GRIB':
            try: d = gfs_decode(raw); log(f'GFS {run:%d %HZ} +{f:03d}', len(raw) // 1024, 'kB', sorted(d))
            except Exception as e: log(f'GFS {run:%d %HZ} +{f} non leggibile:', str(e)[:100])
        _GFS[(run, f)] = d
    return _GFS[(run, f)]
FETCH = get
def cyc(t): return t.replace(hour=t.hour // 6 * 6, minute=0, second=0, microsecond=0)
def latest_run(now):
    """newest run that already has the hour valid now (about 4 hours after its start)"""
    for back in (4, 10, 16, 22):
        r = cyc(now - dt.timedelta(hours=back)); f = int((now - r).total_seconds() // 3600)
        d = gfs(r, f)
        if d and 't' in d: return r
    return None
def cpath(kind, v): return os.path.join(OUT, 'cache', f'{kind}_{v:%Y%m%d%H}.npz')
def cload(kind, v):
    try: return np.load(cpath(kind, v))['a'].astype(np.float32) / 10
    except Exception: return None
def csave(kind, v, a):
    os.makedirs(os.path.join(OUT, 'cache'), exist_ok=True); np.savez_compressed(cpath(kind, v), a=np.clip(np.round(np.nan_to_num(a) * 10), 0, 65535).astype(np.uint16))
def gfs_hour(v, R):
    """rain of the hour that ends at v (mm, 0.5° world grid), from the cache or from the run that was the newest for that hour"""
    a = cload('gfs', v)
    if a is not None: return a
    run = R if v > R else cyc(v - dt.timedelta(hours=1)); f = int((v - run).total_seconds() // 3600)
    if f < 1 or f > 120: return None
    d1 = gfs(run, f); d0 = gfs(run, f - 1) if f > 1 else {'acc': 0}
    if not d1 or 'acc' not in d1 or not d0 or 'acc' not in d0: return None
    a = np.maximum(d1['acc'] - d0['acc'], 0)[::2, ::2]; csave('gfs', v, a); return a

# ---------------------------------------------------------------- our own hourly rain grids (branch 'raingrid')
_RG = {}
def rg_index(r):
    if r not in _RG:
        try: _RG[r] = json.loads(FETCH(RAW + f'raingrid/{r}/index.json'))
        except Exception: _RG[r] = None
    return _RG[r]
def rg_hour(r, v, la, lo):
    """rain + melted snow of the hour that ends at v from our ICON grid, averaged on the cells of the region's grid (NaN outside the model)"""
    a = cload('rg' + r, v)
    if a is not None: a = a.reshape(la.size, lo.size); a[a > 6000] = np.nan; return a
    I = rg_index(r)
    if not I or int(v.timestamp() * 1000) not in I.get('hours', []): return None
    raw = FETCH(RAW + f'raingrid/{r}/{v:%Y%m%d%H}.png')
    if not raw: return None
    from PIL import Image
    im = np.asarray(Image.open(io.BytesIO(raw)).convert('RGB')); rmax = I.get('rmax', 150.0)
    dec = lambda b: np.where(b == 0, 0, np.expm1((b.astype(np.float32) - 1) / 253 * np.log1p(rmax)))
    mm = dec(im[..., 0]) + dec(im[..., 1]); out = im[..., 2] == 255
    w, n = I['box'][0], I['box'][1]; sx, sy = I['step']; ny, nx = mm.shape
    slo = w + np.arange(nx) * sx; sla = n - np.arange(ny) * abs(sy)           # centres of the source cells, north first
    st = lo[1] - lo[0]; j = np.round((slo - lo[0]) / st).astype(int); i = np.round((sla - la[0]) / st).astype(int)
    J, Ii = np.meshgrid(j, i); ok = (J >= 0) & (J < lo.size) & (Ii >= 0) & (Ii < la.size) & ~out; k = (Ii * lo.size + J)[ok]
    s = np.bincount(k, mm[ok], la.size * lo.size); c = np.bincount(k, None, la.size * lo.size)
    with np.errstate(all='ignore'): a = np.where(c > 0, s / c, np.nan).reshape(la.size, lo.size).astype(np.float32)
    b = a.copy(); b[~np.isfinite(b)] = 6553.5; csave('rg' + r, v, b); return a

# ---------------------------------------------------------------- ICON-2I (Italy) and ICON-EU (Europe): temperature and gusts
HERE = os.path.dirname(os.path.abspath(__file__))
def grid_of(r):
    la1, la2, lo1, lo2, st = REG[r]; return la1 + np.arange(int(round((la2 - la1) / st)) + 1) * st, lo1 + np.arange(int(round((lo2 - lo1) / st)) + 1) * st
def low_third(la, lo, flat, flon, z):
    """for every fine cell its cell of our grid, and which fine cells are the lowest third of their cell (see the top of the file)"""
    st = lo[1] - lo[0]; i = np.round((flat - la[0]) / st).astype(int); j = np.round((flon - lo[0]) / st).astype(int)
    ok = (i >= 0) & (i < la.size) & (j >= 0) & (j < lo.size) & np.isfinite(z); ix = np.flatnonzero(ok); k = (i * lo.size + j)[ix]
    o = np.lexsort((z[ix], k)); ix, k = ix[o], k[o]; cnt = np.bincount(k, minlength=la.size * lo.size); first = np.concatenate([[0], np.cumsum(cnt)[:-1]])
    rank = np.arange(k.size) - first[k]; low = rank < np.ceil(cnt[k] / 3)
    return ix, k, low
def to_cells(sel, n, T, z, G):
    """sea-level temperature (lowest third) and gusts (all the fine cells) of every cell of our grid; NaN where the model has nothing"""
    ix, k, low = sel; t0 = (T + 0.0065 * np.maximum(z, 0))[ix]; okt = low & np.isfinite(t0)
    with np.errstate(all='ignore'):
        Tc = np.bincount(k[okt], t0[okt], n) / np.bincount(k[okt], None, n); Gc = None
        if G is not None: g = G[ix]; okg = np.isfinite(g); Gc = np.bincount(k[okg], g[okg], n) / np.bincount(k[okg], None, n)
    return Tc.astype(np.float32), None if Gc is None else Gc.astype(np.float32)
def i2_download(now):
    """ICON-2I from MeteoHub with the download code of the other ICON-2I pipelines (tools/mvdeep.py): {run, lat, lon, z, T: {valid hour: °C}, G: {valid hour: km/h}}
    on the model's own cells (flat arrays). The hours kept go from now to 15 hours ahead: enough until the next run is out."""
    sys.path.insert(0, HERE); av = sys.argv; sys.argv = [av[0], '/tmp/adesso_unused']
    try: import mvdeep as MVD
    finally: sys.argv = av
    DS = 'ICON-2I_SURFACE_PRESSURE_LEVELS'
    def var(run, name, steps):
        d = MVD.I2.get(f'{MVD.NWP}{DS}/{run}/{name}/').decode('utf8', 'replace'); f = __import__('re').findall(r'href="([^"]+\.grib2?)"', d)[0]
        p = f'/tmp/adesso_i2_{name}.grib'; open(p, 'wb').write(MVD.I2.get(f'{MVD.NWP}{DS}/{run}/{name}/{f}'))
        try: return MVD.read_inst(p, steps)
        finally: os.remove(p)
    for r in reversed(MVD.runs_of(DS)[-3:]):
        run = dt.datetime.strptime(r, '%Y%m%d%H').replace(tzinfo=UTC); h = int((now - run).total_seconds() // 3600)
        if h < 0 or h > 60: continue
        try:
            lat, lon, T = var(r, 'T_2M', set(range(h, h + 16)))
            if h not in T: log('ICON-2I', r, 'senza il passo', h); continue
            if lat.ndim == 1: lon, lat = np.meshgrid(lon, lat)
            _, _, Z = var(r, 'HSURF', {0}); z = next(iter(Z.values())).ravel(); G = {}
            try: _, _, G = var(r, 'VMAX_10M', set(range(h, h + 16)))
            except Exception as e: log('ICON-2I raffiche non lette:', str(e)[:100])
            K = lambda a: np.where(a > 150, a - 273.15, a)
            return {'run': run, 'lat': lat.ravel(), 'lon': lon.ravel(), 'z': np.where(np.abs(z) > 9000, np.nan, z), 'T': {run + dt.timedelta(hours=s): K(a.ravel()) for s, a in T.items()}, 'G': {run + dt.timedelta(hours=s): a.ravel() * 3.6 for s, a in G.items()}}
        except Exception as e: log('ICON-2I', r, 'non leggibile:', repr(e)[:160])
    return None
def eu_download(now):
    """ICON-EU from the DWD open data with the reader of the ICON-EU maps (tools/icon_d2.py): only the valid hour of t_2m and vmax_10m, hsurf from the cache when it is there"""
    sys.path.insert(0, HERE); os.environ['MODEL'] = 'eu'; av = sys.argv; sys.argv = [av[0], '/tmp/adesso_unused']
    try: import icon_d2 as D2
    finally: sys.argv = av
    la1, la2, lo1, lo2, _ = REG['eu']; D2.LAT = np.arange(la1 - 0.25, la2 + 0.25, 0.0625); D2.LON = np.arange(lo1 - 0.25, lo2 + 0.25, 0.0625); D2._IDX = None
    for back in (3, 9, 15):
        run = cyc(now - dt.timedelta(hours=back)); h = int((now - run).total_seconds() // 3600); D2.RUN = run.replace(tzinfo=None)
        try:
            t = D2.field(D2.RUN, 't_2m', h)
            if t is None: continue
            LO, LA = np.meshgrid(D2.LON, D2.LAT); zp = os.path.join(OUT, 'cache', 'eu_hsurf.npz'); z = None
            try: z = np.load(zp)['a'].astype(np.float32); z = z if z.shape == LA.shape else None
            except Exception: pass
            if z is None:
                zz = D2.field(D2.RUN, 'hsurf', 0)
                if zz is None: log('ICON-EU senza hsurf'); return None
                z = zz[2]; os.makedirs(os.path.join(OUT, 'cache'), exist_ok=True); np.savez_compressed(zp, a=z.astype(np.float32))
            g = None
            try: g = D2.field(D2.RUN, 'vmax_10m', h)
            except Exception as e: log('ICON-EU raffiche non lette:', str(e)[:100])
            T = t[2]; T = np.where(T > 150, T - 273.15, T); v = now
            return {'run': run, 'lat': LA.ravel(), 'lon': LO.ravel(), 'z': z.ravel(), 'T': {v: T.ravel()}, 'G': {v: g[2].ravel() * 3.6} if g is not None else {}}
        except Exception as e: log('ICON-EU', f'{run:%d %HZ}', 'non leggibile:', repr(e)[:160])
    return None
ICON = {'it': ('ICON-2I', lambda now: i2_download(now)), 'eu': ('ICON-EU', lambda now: eu_download(now))}
def icon_fields(r, now):
    """(T at sea level, gusts or None, run) on our grid for the valid hour, from the cache or with one download; None when ICON is not there"""
    la, lo = grid_of(r); n = la.size * lo.size; tag = 'ic' + r
    for f in sorted(glob.glob(os.path.join(OUT, 'cache', f'{tag}_*_{now:%Y%m%d%H}.npz')), reverse=True):      # newest run first
        try: d = np.load(f); return d['t'].reshape(la.size, lo.size), (d['g'].reshape(la.size, lo.size) if 'g' in d.files else None), os.path.basename(f).split('_')[1]
        except Exception: pass
    try: D = ICON[r][1](now)
    except Exception as e: log(ICON[r][0], 'non disponibile:', repr(e)[:160]); D = None
    if not D or now not in D['T']: return None
    sel = low_third(la, lo, D['lat'], D['lon'], D['z']); os.makedirs(os.path.join(OUT, 'cache'), exist_ok=True); out = None
    for v, T in D['T'].items():
        Tc, Gc = to_cells(sel, n, T, D['z'], D['G'].get(v)); k = dict(t=Tc)
        if Gc is not None: k['g'] = Gc
        np.savez_compressed(os.path.join(OUT, 'cache', f"{tag}_{D['run']:%Y%m%d%H}_{v:%Y%m%d%H}.npz"), **k)
        if v == now: out = (Tc.reshape(la.size, lo.size), None if Gc is None else Gc.reshape(la.size, lo.size), f"{D['run']:%Y%m%d%H}")
    log(f"{ICON[r][0]} corsa {D['run']:%d %HZ}: {len(D['T'])} ore messe da parte, celle coperte {np.isfinite(out[0]).mean() * 100:.0f}%")
    return out

# ---------------------------------------------------------------- wind at 10 m for the radar map (layer "Vento")
# One small picture per radar area, from the same GFS file as the rest (two more fields in the same request: no other download).
# wind_<area>.png: RGB, north at the top; R = u (towards east), G = v (towards north), both as round(m/s * 2) + 128; B = 255 where there is no value.
# It is MODEL wind of the valid hour, and the app says so. Boxes: west, east, south, north, step (degrees), a little wider than the radar maps.
WIND = {'it': (5.5, 20.0, 35.5, 48.0, 0.25), 'dach': (5.0, 18.0, 45.0, 55.5, 0.25), 'ukie': (-11.5, 3.0, 49.0, 61.5, 0.25), 'europa': (-12.5, 36.5, 34.0, 72.0, 0.25), 'na': (-140.0, -52.0, 24.0, 72.0, 0.5), 'hawaii': (-161.0, -154.5, 18.5, 23.0, 0.25)}
def wind_files(d, now, R):
    from PIL import Image
    out = {}
    if 'u' not in d or 'v' not in d: log('vento a 10 m assente nel file GFS: niente file del vento'); return out
    for a, (w, e, so, no, st) in WIND.items():
        la = so + np.arange(int(round((no - so) / st)) + 1) * st; lo = w + np.arange(int(round((e - w) / st)) + 1) * st
        U = sample(d['u'], la[::-1], lo); V = sample(d['v'], la[::-1], lo)      # north first
        img = np.zeros((la.size, lo.size, 3), np.uint8); ok = np.isfinite(U) & np.isfinite(V)
        img[..., 0] = np.clip(np.round(np.nan_to_num(U) * 2) + 128, 0, 255); img[..., 1] = np.clip(np.round(np.nan_to_num(V) * 2) + 128, 0, 255); img[..., 2] = np.where(ok, 0, 255)
        fn = os.path.join(OUT, f'wind_{a}.png'); Image.fromarray(img, 'RGB').save(fn, optimize=True)
        out[a] = {'model': 'GFS 0.25°', 'run': R.strftime('%Y-%m-%dT%HZ'), 'time': now.strftime('%Y-%m-%dT%H:00Z'), 'lat1': so, 'lon1': w, 'st': st, 'nx': int(lo.size), 'ny': int(la.size), 'bytes': os.path.getsize(fn)}
    log('vento a 10 m per il radar:', ' '.join(f"{a} {v['bytes'] / 1024:.1f} kB" for a, v in out.items()))
    return out

# ---------------------------------------------------------------- the region
def sample(F, la, lo, st=0.25):
    """bilinear value of a world field (north first, from 0° east, step st) at the nodes la x lo"""
    y = (90 - la) / st; x = (np.asarray(lo) % 360) / st; i0 = np.clip(np.floor(y).astype(int), 0, F.shape[0] - 2); j0 = np.floor(x).astype(int) % F.shape[1]; j1 = (j0 + 1) % F.shape[1]
    fy = (y - i0)[:, None]; fx = (x - np.floor(x))[None, :]
    return (F[i0][:, j0] * (1 - fy) * (1 - fx) + F[i0][:, j1] * (1 - fy) * fx + F[i0 + 1][:, j0] * fy * (1 - fx) + F[i0 + 1][:, j1] * fy * fx).astype(np.float32)
def offsets(r, lo, now):
    """hours to add to UTC for the local time of each column of the grid"""
    if r == 'it':
        from zoneinfo import ZoneInfo
        return np.full(lo.size, int(now.astimezone(ZoneInfo('Europe/Rome')).utcoffset().total_seconds() // 3600))
    return np.round(((lo + 180) % 360 - 180) / 15).astype(int)
def since_midnight(hours, off, now):
    """hours = {valid hour: field (ny, nx)}; sum, column by column, of the hours that end after local midnight and not after now.
    Returns the sum and how many of the wanted hours were missing at worst."""
    n = (now.hour + off) % 24                       # full hours passed since local midnight, for each column
    tot = None; miss = np.zeros(off.size, int)
    for k in range(int(n.max())):                    # k = 0: the hour that ends now
        v = now - dt.timedelta(hours=k); a = hours.get(v); want = n > k
        if a is None: miss += want; continue
        if tot is None: tot = np.zeros(a.shape, np.float32)
        tot += np.where(want[None, :], a, 0)
    if tot is None: tot = np.zeros((1, off.size), np.float32) if not int(n.max()) else None
    return tot, int(miss.max())
def encode(T, G, P):
    """the PNG of a region (see the top of the file); arrays south first, as the app's grid"""
    ny, nx = T.shape; img = np.zeros((2 * ny, nx, 3), np.uint8)
    t = np.where(np.isfinite(T), np.clip(np.round((T + 90) * 10), 1, 65535), 0).astype(np.uint16); p = np.clip(np.round(np.nan_to_num(P) * 10), 0, 65535).astype(np.uint16)
    img[:ny, :, 0] = (t >> 8)[::-1]; img[:ny, :, 1] = (t & 255)[::-1]; img[:ny, :, 2] = np.where(np.isfinite(G), np.clip(np.round(G), 0, 254), 255).astype(np.uint8)[::-1]
    img[ny:, :, 0] = (p >> 8)[::-1]; img[ny:, :, 1] = (p & 255)[::-1]; img[ny:, :, 2] = np.where(np.isfinite(P), 0, 255).astype(np.uint8)[::-1]
    return img
def decode(img):
    """what the app does with the PNG: T, G, P south first, NaN where there is no data"""
    ny = img.shape[0] // 2; a = img.astype(np.float32); t = a[:ny, :, 0] * 256 + a[:ny, :, 1]
    T = np.where(t > 0, t / 10 - 90, np.nan)[::-1]; G = np.where(a[:ny, :, 2] < 255, a[:ny, :, 2], np.nan)[::-1]; P = np.where(a[ny:, :, 2] < 255, (a[ny:, :, 0] * 256 + a[ny:, :, 1]) / 10, np.nan)[::-1]
    return T, G, P
def stations(r, la, lo, T, G, P, now):
    """bias and mean absolute error of the fields against the stations of the branch 'live' (same reduction to sea level); for the log and the index"""
    try: O = json.loads(FETCH(RAW + 'live/obs' + ('_' + OBS[r] if OBS[r] else '') + '.json'))
    except Exception: return None
    age0 = max(0, (now - dt.datetime.fromisoformat(O['t'].replace('Z', '+00:00'))).total_seconds() / 60) if O.get('t') else 0; st = lo[1] - lo[0]; D = {'t': [], 'g': [], 'p': []}
    for s in O.get('s', []):
        if not (la[0] <= s[1] <= la[-1] and lo[0] <= s[2] <= lo[-1]) or s[8] + age0 > 120: continue
        i, j = int(round((s[1] - la[0]) / st)), int(round((s[2] - lo[0]) / st))
        if s[4] is not None and s[3] is not None and -450 <= s[3] <= 6500 and np.isfinite(T[i, j]): D['t'].append(T[i, j] - (s[4] + 0.0065 * s[3]))      # a height outside the Earth's range is a broken record
        if s[5] is not None and np.isfinite(G[i, j]): D['g'].append(G[i, j] - s[5])
        if len(s) > 9 and s[9] is not None and np.isfinite(P[i, j]): D['p'].append(P[i, j] - s[9])
    o = {k: {'n': len(v), 'bias': round(float(np.mean(v)), 1), 'median': round(float(np.median(v)), 1), 'mae': round(float(np.mean(np.abs(v))), 1), 'medae': round(float(np.median(np.abs(v))), 1)} for k, v in D.items() if len(v) >= 5}
    log(f'{r}: stazioni contro campo (campo − stazione): ' + (' · '.join(f"{ {'t': 'temperatura °C', 'g': 'raffiche km/h', 'p': 'pioggia mm'}[k]} n={v['n']} bias {v['bias']:+} (mediana {v['median']:+}) errore medio {v['mae']} (mediano {v['medae']})" for k, v in o.items()) or 'troppo poche stazioni recenti'))
    return o or None
def region(r, now, R, d):
    from PIL import Image
    la1, la2, lo1, lo2, st = REG[r]; la, lo = grid_of(r)
    T = sample(d['t'] + 0.0065 * np.maximum(d['z'], 0), la[::-1], lo)[::-1]; G = sample(d['g'], la[::-1], lo)[::-1]
    mt = mg = 'GFS 0.25°'; irun = None
    if r in ICON:
        ic = icon_fields(r, now)
        if ic is not None:
            Ti, Gi, irun = ic; full = np.isfinite(Ti).all(); T = np.where(np.isfinite(Ti), Ti, T); mt = ICON[r][0] + ('' if full else ' + GFS dove manca')
            if Gi is not None: G = np.where(np.isfinite(Gi), Gi, G); mg = mt
    off = offsets(r, lo, now); H = {}; src = {'gfs': 0, 'icon': 0}
    for k in range(BACK):
        v = now - dt.timedelta(hours=k)
        if k >= int(((now.hour + off) % 24).max()): break         # no column needs hours this old
        a = rg_hour(r, v, la, lo) if r in RAINGRID else None
        if a is None or not np.isfinite(a).all():
            g = gfs_hour(v, R); g = sample(g, la[::-1], lo, 0.5)[::-1] if g is not None else None
            if a is None: a = g; src['gfs'] += g is not None
            elif g is not None: a = np.where(np.isfinite(a), a, g); src['icon'] += 1
            else: a = np.nan_to_num(a); src['icon'] += 1
        else: src['icon'] += 1
        if a is not None: H[v] = a
    P, miss = since_midnight(H, off, now)
    if P is None: P = np.full(T.shape, np.nan, np.float32)
    elif P.shape != T.shape: P = np.zeros(T.shape, np.float32)       # just after midnight everywhere: nothing has fallen yet
    fn = os.path.join(OUT, r + '.png'); Image.fromarray(encode(T, G, P), 'RGB').save(fn, optimize=True)
    pm = (RAINGRID[r] + (' + GFS dove manca' if src['gfs'] else '')) if r in RAINGRID and src['icon'] else 'GFS 0.25°'
    I = {'model': {'t': mt, 'g': mg, 'p': pm}, 'run': (dt.datetime.strptime(irun, '%Y%m%d%H') if irun else R).strftime('%Y-%m-%dT%HZ'), 'run_gfs': R.strftime('%Y-%m-%dT%HZ'), 'reduction': '6.5 °C/km' + (', lowest third of the model cells in each cell' if irun else ''), 'time': now.strftime('%Y-%m-%dT%H:00Z'), 'lat1': la1, 'lon1': lo1, 'st': st, 'nx': int(lo.size), 'ny': int(la.size),
         'mid': 'Europe/Rome' if r == 'it' else 'UTC + round(lon/15) h', 'rain_hours_missing': miss, 'bytes': os.path.getsize(fn)}
    chk = stations(r, la, lo, T, G, P, now)
    if chk: I['check'] = chk
    log(f"{r}: {lo.size}x{la.size}, {I['bytes'] / 1024:.1f} kB, T {np.nanmin(T):.1f}..{np.nanmax(T):.1f} °C, raffiche fino a {np.nanmax(G):.0f} km/h, pioggia fino a {np.nanmax(np.nan_to_num(P)):.1f} mm ({pm}), ore di pioggia mancanti {miss}, temperatura {mt}, raffiche {mg}")
    return I
WIND_IDX = {}
def main(now=None):
    now = now or (dt.datetime.strptime(os.environ['NOW'], '%Y%m%d%H').replace(tzinfo=UTC) if os.environ.get('NOW') else dt.datetime.now(UTC).replace(minute=0, second=0, microsecond=0))
    os.makedirs(OUT, exist_ok=True); R = latest_run(now)
    if R is None: log('nessuna corsa GFS con l\'ora di adesso: restano i file di prima'); return False
    d = gfs(R, int((now - R).total_seconds() // 3600))
    if 'g' not in d or 'z' not in d: log('mancano raffiche o quota nel file GFS: restano i file di prima'); return False
    try: old = json.load(open(os.path.join(OUT, 'index.json')))
    except Exception: old = {}
    regs = dict(old.get('regions', {}))
    def save(): json.dump({'v': 1, 'updated': dt.datetime.now(UTC).strftime('%Y-%m-%dT%H:%MZ'), 'credit': 'NOAA GFS · ICON-2I ItaliaMeteo-ARPAE (CC BY 4.0) · ICON-EU Deutscher Wetterdienst (CC BY 4.0)',
               'enc': 'PNG RGB, north at the top, height 2*ny. Top: 256*R+G = round((T+90)*10) °C at sea level (0 none), B = gusts km/h (255 none). Bottom: 256*R+G = round(mm*10) since local midnight, B 255 = none',
               'regions': regs, 'wind': dict(WIND_IDX) or old.get('wind') or {}}, open(os.path.join(OUT, 'index.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
    for r in sorted(REG, key=lambda q: (q == 'it', q == 'eu')):      # the regions that need only GFS first, Italy last: its ICON-2I file is the large download, and the index is written after every region
        try: regs[r] = region(r, now, R, d); save()
        except Exception as e: log(r, 'non scritto, resta il file di prima:', repr(e)[:200])
    try: W_ = wind_files(d, now, R)
    except Exception as e: log('vento non scritto:', repr(e)[:160]); W_ = None
    if W_: WIND_IDX.clear(); WIND_IDX.update(W_)
    save()
    for f in glob.glob(os.path.join(OUT, 'cache', '*.npz')):      # the cache keeps 30 hours
        try:
            if now - dt.datetime.strptime(f[-14:-4], '%Y%m%d%H').replace(tzinfo=UTC) > dt.timedelta(hours=30): os.remove(f)
        except Exception: pass
    return True

# ---------------------------------------------------------------- test with invented grids (no network)
def test():
    global FETCH, OUT
    import tempfile, eccodes
    from PIL import Image
    OUT = tempfile.mkdtemp(); ok = True
    def chk(name, c):
        nonlocal ok; print(('ok  ' if c else 'NO  ') + name); ok &= bool(c)
    now = dt.datetime(2026, 7, 15, 14, tzinfo=UTC); LO, LA = np.meshgrid(GLON, GLAT)
    Z = np.maximum(0, 1500 * np.sin(np.radians(LO * 3)) * np.cos(np.radians(LA * 2))).astype(np.float32)            # invented mountains
    T0 = (30 * np.cos(np.radians(LA)) - 5).astype(np.float32)                                                         # sea-level temperature: depends on latitude only
    RATE = lambda v: (2.0 if v.hour % 2 == 0 else 0.5)                                                                # mm in the hour that ends at v, everywhere (GFS)
    def msg(cat, num, lev, levv, vals, step=None, f=0, run=None):
        g = eccodes.codes_grib_new_from_samples('regular_ll_sfc_grib2')
        for k, v in dict(Ni=1440, Nj=721, latitudeOfFirstGridPointInDegrees=90, longitudeOfFirstGridPointInDegrees=0, latitudeOfLastGridPointInDegrees=-90, longitudeOfLastGridPointInDegrees=359.75,
                         iDirectionIncrementInDegrees=0.25, jDirectionIncrementInDegrees=0.25, dataDate=int(run.strftime('%Y%m%d')), dataTime=run.hour * 100, discipline=0).items(): eccodes.codes_set(g, k, v)
        if step is not None: eccodes.codes_set(g, 'productDefinitionTemplateNumber', 8)
        eccodes.codes_set(g, 'parameterCategory', cat); eccodes.codes_set(g, 'parameterNumber', num); eccodes.codes_set(g, 'typeOfFirstFixedSurface', lev); eccodes.codes_set(g, 'scaledValueOfFirstFixedSurface', levv); eccodes.codes_set(g, 'scaleFactorOfFirstFixedSurface', 0)
        if step is not None: eccodes.codes_set(g, 'stepRange', f'{step}-{f}'); eccodes.codes_set(g, 'typeOfStatisticalProcessing', 1)
        else: eccodes.codes_set(g, 'forecastTime', f)
        eccodes.codes_set(g, 'bitsPerValue', 16); eccodes.codes_set_values(g, vals.astype(np.float64).ravel()); b = eccodes.codes_get_message(g); eccodes.codes_release(g); return b
    calls = []
    def fake(u):
        calls.append(u)
        if 'filter_gfs' in u:
            run = dt.datetime.strptime(u.split('gfs.')[1][:8] + u.split('%2F')[2], '%Y%m%d%H').replace(tzinfo=UTC); f = int(u.split('.f')[1][:3])
            if run > dt.datetime(2026, 7, 15, 6, tzinfo=UTC): return None                       # the 12 UTC run is not out yet
            acc = sum(RATE(run + dt.timedelta(hours=k)) for k in range(1, f + 1)); b = msg(0, 0, 103, 2, T0 - 0.0065 * Z + 273.15, f=f, run=run) + msg(0, 0, 1, 0, T0 * 0 + 300, f=f, run=run)   # 2 m, and the skin temperature that must be ignored
            b += msg(2, 22, 1, 0, np.full(Z.shape, 10.0) + (LA > 0) * 5, f=f, run=run) + msg(3, 5, 1, 0, Z, f=f, run=run)
            b += msg(2, 2, 103, 10, np.full(Z.shape, 5.0), f=f, run=run) + msg(2, 3, 103, 10, np.full(Z.shape, -3.0) + (LO > 180) * 10, f=f, run=run) + msg(2, 2, 103, 80, np.full(Z.shape, 40.0), f=f, run=run)   # wind at 10 m (u 5, v -3 east of Greenwich, +7 west); the wind at 80 m must be ignored
            if f: b += msg(1, 8, 1, 0, np.full(Z.shape, 99.0), step=(f - 1) // 6 * 6, f=f, run=run) if f > 6 else b''      # the 6-hour bucket: must be ignored
            if f: b += msg(1, 8, 1, 0, np.full(Z.shape, acc), step=0, f=f, run=run)
            return b
        if 'raingrid/it/index.json' in u: return json.dumps({'box': [5.0, 48.0, 20.0, 35.0], 'step': [0.02, 0.02], 'rmax': 150.0, 'hours': [int((now - dt.timedelta(hours=k)).timestamp() * 1000) for k in range(0, 10)]}).encode()
        if 'raingrid/it/' in u:      # ICON-2I: 3 mm/h everywhere it covers, a corner outside the domain
            im = np.zeros((651, 751, 3), np.uint8); im[..., 0] = int(round(1 + 253 * np.log1p(3.0) / np.log1p(150.0))); im[:, :60, 2] = 255; im[:, :60, 0] = 0; bio = io.BytesIO(); Image.fromarray(im, 'RGB').save(bio, 'PNG'); return bio.getvalue()
        if 'raingrid/eu/index.json' in u: return None
        if 'live/obs.json' in u: return json.dumps({'t': now.strftime('%Y-%m-%dT%H:%MZ'), 's': [[f'S{k}', 41 + k * 0.3, 12 + k * 0.2, 500, float(30 * np.cos(np.radians(41 + k * 0.3)) - 5 - 0.0065 * 500 + 1.0), 20, 10, 'x', 5, 30.0] for k in range(8)]}).encode()
        return None
    FETCH = fake; ICON['it'] = ('ICON-2I', lambda now: None); ICON['eu'] = ('ICON-EU', lambda now: None)      # first without ICON temperature: everything from GFS
    chk('run completes', main(now)); I = json.load(open(os.path.join(OUT, 'index.json')))
    wi = I.get('wind', {}); im = np.asarray(Image.open(os.path.join(OUT, 'wind_it.png'))).astype(float); im2 = np.asarray(Image.open(os.path.join(OUT, 'wind_na.png'))).astype(float)
    chk(f"wind for the six radar areas ({' '.join(f'{k} {v["bytes"] // 1024} kB' for k, v in wi.items())}), Italy u 5 v -3 m/s at 10 m (the 80 m wind ignored), America v +7", sorted(wi) == sorted(WIND) and np.allclose((im[..., 0] - 128) / 2, 5) and np.allclose((im[..., 1] - 128) / 2, -3) and np.allclose((im2[..., 1] - 128) / 2, 7) and im.shape[:2] == (wi['it']['ny'], wi['it']['nx']) and wi['it']['time'] == '2026-07-15T14:00Z')
    chk('all nine regions written', sorted(I['regions']) == sorted(REG)); chk('latest run is 06 UTC (12 UTC not out), valid 14 UTC', I['regions']['it']['run'] == '2026-07-15T06Z' and I['regions']['it']['time'] == '2026-07-15T14:00Z')
    sz = {r: I['regions'][r]['bytes'] for r in REG}; chk('every file under 60 kB: ' + ' '.join(f'{r} {v / 1024:.0f}' for r, v in sz.items()), max(sz.values()) < 60000)
    def rd(r): J = I['regions'][r]; T, G, P = decode(np.asarray(Image.open(os.path.join(OUT, r + '.png')))); la = J['lat1'] + np.arange(J['ny']) * J['st']; lo = J['lon1'] + np.arange(J['nx']) * J['st']; return T, G, P, la, lo
    for r in REG:
        T, G, P, la, lo = rd(r); exp = 30 * np.cos(np.radians(la))[:, None] - 5 + 0 * lo[None, :]
        chk(f'{r}: temperature back at sea level within 0.15 °C although the model has mountains (max error {np.nanmax(np.abs(T - exp)):.2f})', np.nanmax(np.abs(T - exp)) < 0.15)
        chk(f'{r}: gusts 10 m/s = 36 km/h south, 54 north of the equator', np.allclose(G[la < -0.5], 36, atol=1) if (la < -0.5).any() else True and np.allclose(G[la > 0.5], 54, atol=1))
    # rain since midnight: Rome is UTC+2 in July, so 16 hours have passed: hours ending 23..14 UTC -> ICON for the last 10 (3 mm each), GFS before
    T, G, P, la, lo = rd('it'); gfs6 = sum(RATE(now - dt.timedelta(hours=k)) for k in range(10, 16)); inside = lo > 6.5
    chk(f'it: 16 local hours = 10 of ICON (3 mm) + 6 of GFS ({gfs6} mm) = {30 + gfs6} mm (read {np.nanmedian(P[:, inside]):.1f})', np.allclose(P[:, inside], 30 + gfs6, atol=0.3))
    west = lo < 6.1; allg = sum(RATE(now - dt.timedelta(hours=k)) for k in range(16)); chk(f'it: outside the ICON domain all 16 hours from GFS = {allg} mm (read {np.nanmedian(P[:, west]):.1f})', np.allclose(P[:, west], allg, atol=0.3))
    T, G, P, la, lo = rd('na'); off = np.round(lo / 15).astype(int); n = (14 + off) % 24; exp = np.array([sum(RATE(now - dt.timedelta(hours=k)) for k in range(int(q))) for q in n])
    chk('na: each column sums the hours since its own midnight (UTC-9 … UTC-3)', np.allclose(P, exp[None, :], atol=0.11) and n.min() >= 4 and n.max() <= 11)
    T, G, P, la, lo = rd('oc'); n = (14 + np.round(lo / 15).astype(int)) % 24; chk('oc: midnight crosses the region: 21-23 hours passed in the west, 0-2 in the east (0 mm where the day has just begun)', n.max() == 23 and n.min() == 0 and np.allclose(P[0], [sum(RATE(now - dt.timedelta(hours=k)) for k in range(int(q))) for q in n], atol=0.11))
    chk('hours from the newest run for each hour: 06 UTC run for the hours after 06, 00 UTC run for 01..06, 18 UTC run before', any('gfs.20260715%2F00' in u for u in calls) and any('gfs.20260714%2F18' in u for u in calls))
    chk('station check in the index: field 1 °C colder than the stations, rain compared', I['regions']['it'].get('check', {}).get('t', {}).get('bias') == -1.0 and 'p' in I['regions']['it']['check'])
    n1 = len(calls); _GFS.clear(); _RG.clear(); main(now + dt.timedelta(hours=1)); g2 = [u for u in calls[n1:] if 'filter_gfs' in u]
    chk(f'an hour later only the new hour is downloaded ({len(g2)} GFS files, the rest from the cache)', len(g2) <= 3)
    chk('cache holds the hourly fields', len(glob.glob(os.path.join(OUT, 'cache', 'gfs_*.npz'))) >= 16)
    _GFS.clear(); FETCH = lambda u: None; chk('no GFS at all: nothing is overwritten', main(now + dt.timedelta(hours=2)) is False and json.load(open(os.path.join(OUT, 'index.json')))['regions']['it']['time'] == '2026-07-15T15:00Z')
    # ICON-2I for Italy: valleys at 100 m with a cold pool (-2 °C), ridges at 1500 m in mild air (+3 °C), east of 8° E only
    _GFS.clear(); FETCH = fake; n3 = now + dt.timedelta(hours=3); dl = []
    def fake_i2(t):
        dl.append(t); fla, flo = np.meshgrid(np.arange(36, 47.5, 0.02), np.arange(8, 19, 0.02), indexing='ij'); ridge = (np.round(flo / 0.02).astype(int) % 6) >= 3      # valley floors are half of the cells, ridges the other half
        z = np.where(ridge, 1500.0, 100.0); T = np.where(ridge, 3.0, -2.0); run = dt.datetime(2026, 7, 15, 12, tzinfo=UTC)
        return {'run': run, 'lat': fla.ravel(), 'lon': flo.ravel(), 'z': z.ravel(), 'T': {t + dt.timedelta(hours=k): T.ravel() for k in range(0, 4)}, 'G': {t + dt.timedelta(hours=k): np.full(T.size, 72.0) for k in range(0, 4)}}
    ICON['it'] = ('ICON-2I', fake_i2); chk('run with ICON-2I completes', main(n3)); I = json.load(open(os.path.join(OUT, 'index.json'))); T, G, P, la, lo = rd('it'); J = I['regions']['it']
    east = lo > 8.3; plain = (-2 + 3) / 2 + 0.0065 * 800       # what a plain mean of all the fine cells would give at sea level
    chk(f'it: cold pool kept: sea-level value {np.nanmedian(T[:, east]):.2f} °C = valley -2 + 0.65, not the {plain:.1f} °C of a plain mean', np.allclose(T[:, east], -1.35, atol=0.11))
    chk('it: a town at 100 m gets -2.0 °C back, as the model has in the valley', abs(np.nanmedian(T[:, east]) - 0.0065 * 100 + 2.0) < 0.06)
    chk('it: gusts from ICON (72 km/h) where it covers, GFS west of it', np.allclose(G[:, east], 72, atol=1) and np.allclose(G[:, lo < 7.7], 54, atol=1))
    chk('it: west of the ICON cells the temperature is still the GFS one', np.allclose(T[:, lo < 7.7], (30 * np.cos(np.radians(la)) - 5)[:, None], atol=0.15))
    chk(f"index: model {J['model']['t']} · run {J['run']} · GFS run kept apart", J['model']['t'].startswith('ICON-2I') and J['run'] == '2026-07-15T12Z' and J['run_gfs'] == '2026-07-15T12Z' or J['run_gfs'] == '2026-07-15T06Z')
    chk('eu and the others unchanged (GFS)', I['regions']['eu']['model']['t'] == 'GFS 0.25°')
    _GFS.clear(); main(n3 + dt.timedelta(hours=1)); chk(f'next hour: ICON-2I comes from the cache, no second download ({len(dl)} download)', len(dl) == 1)
    ICON['it'] = ('ICON-2I', lambda t: (_ for _ in ()).throw(RuntimeError('MeteoHub down'))); _GFS.clear(); chk('MeteoHub down and hour not in the cache: Italy falls back to GFS, the run still completes', main(n3 + dt.timedelta(hours=9)) and json.load(open(os.path.join(OUT, 'index.json')))['regions']['it']['model']['t'] == 'GFS 0.25°')
    print('TUTTO BENE' if ok else 'ERRORI'); return ok
if __name__ == '__main__':
    if TEST: sys.exit(0 if test() else 1)
    try: main()
    except Exception as e: log('non completato, restano i file di prima:', repr(e)[:300])

"""Synoptic charts from NOAA GFS 0.25° (public domain): mean sea-level pressure (isobars, L/H centres), precipitation type and
intensity (rain, snow, mixed, freezing rain) and the 850 hPa isotherms, every 6 hours up to 10 days, for Europe, Italy and North America.
Writes <dir>/{eu,it,na}_FFF.png and <dir>/index.json; published on the branch 'synop'.
Usage: python tools/synop.py OUTDIR [--test]   (--test draws one frame per area from synthetic fields, no download)"""
import os, sys, json, time, datetime as dt, urllib.request
import numpy as np
from scipy import ndimage
import matplotlib
import matplotlib.patheffects
matplotlib.use('Agg')
import matplotlib.pyplot as plt
OUT = sys.argv[1] if len(sys.argv) > 1 else '/tmp/synop'; TEST = '--test' in sys.argv
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import mapstyle as MS
GEO = json.load(open(os.path.join(HERE, 'synop_geo.json')))
LAND = {k: json.load(open(os.path.join(HERE, '..', 'data', 'geo', f))) for k, f in (('50', 'land50.json'), ('10', 'land10_med.json'))}
def land_rings(b, src):
    R = LAND[src]; R = R if isinstance(R, list) else R.get('rings', R)
    out = [r for r in R if any(b[0] - 2 <= q[0] <= b[1] + 2 and b[2] - 2 <= q[1] <= b[3] + 2 for q in r[::3])]
    if b[1] > 180:   # areas across the date line: longitudes beyond 180° are the western ones shifted by 360°
        out += [[[q[0] + 360, q[1]] for q in r] for r in R if any(b[0] - 2 <= q[0] + 360 <= b[1] + 2 and b[2] - 2 <= q[1] <= b[3] + 2 for q in r[::3])]
    return out
UA = {'User-Agent': 'Foreclime/1.0 (github.com/massimilianovitulli/stagionale)'}
AREAS = {'eu': dict(b=(-35, 45, 25, 72), w=1000, iso=4, lab='Europa'), 'it': dict(b=(4, 21, 35, 48.5), w=1000, iso=2, lab='Italia'), 'med': dict(b=(-9, 37, 29.5, 51.5), w=1000, iso=4, lab='Mediterraneo'), 'naf': dict(b=(-18, 12, 25, 40.5), w=1000, iso=2, lab='Nord Africa e Marocco'), 'na': dict(b=(-135, -50, 18, 65), w=1000, iso=4, lab='Nord America')}
# world areas (tools/synop_mv.py with MV_WORLD=1, 0.5° grid); 'g' = hemisphere group whose indices choose the scenarios
AREAS.update({
    'afr': dict(b=(-20, 55, -36, 24), w=1000, iso=4, lab='Africa centrale, occidentale e meridionale', g='trop'),
    'mad': dict(b=(40, 62, -28, -10), w=1000, iso=2, lab='Madagascar, Mauritius e Riunione', g='sh'),
    'mo': dict(b=(24, 64, 10, 42), w=1000, iso=4, lab='Medio Oriente', g='nh'),
    'ind': dict(b=(60, 100, 2, 38), w=1000, iso=4, lab='India, Pakistan, Bangladesh, Sri Lanka, Nepal e Tibet', g='trop'),
    'eas': dict(b=(95, 150, 18, 55), w=1000, iso=4, lab='Asia orientale (Cina, Mongolia, Giappone, Coree)', g='nh'),
    'sea': dict(b=(90, 132, -12, 26), w=1000, iso=4, lab='Sud-est asiatico', g='trop'),
    'cas': dict(b=(45, 140, 38, 75), w=1000, iso=4, lab='Asia centrale e Siberia', g='nh'),
    'sam': dict(b=(-84, -32, -56, 14), w=1000, iso=4, lab='Sud America', g='sh'),
    'cam': dict(b=(-118, -58, 5, 33), w=1000, iso=4, lab='America centrale e Caraibi', g='trop'),
    'aus': dict(b=(108, 180, -48, -8), w=1000, iso=4, lab='Australia e Nuova Zelanda', g='sh'),
    'pacn': dict(b=(130, 245, 8, 62), w=1000, iso=4, lab='Pacifico settentrionale e Hawaii', g='nh'),
    'pacs': dict(b=(150, 235, -45, 2), w=1000, iso=4, lab='Pacifico meridionale e isole (Fiji, Samoa, Tahiti)', g='sh'),
    'atl': dict(b=(-82, 15, -50, 66), w=1000, iso=4, lab='Oceano Atlantico', g='nh'),
    'ioc': dict(b=(25, 120, -45, 28), w=1000, iso=4, lab='Oceano Indiano', g='trop'),
    'ant': dict(b=(-180, 180, -90, -30), w=1000, iso=4, lab='Antartide e oceani australi (Polo Sud)', g='sh', polar=True)})
DL = {'eu': (-35, 45, 25, 72), 'na': (-135, -50, 18, 65)}          # download boxes (Italy is cut from Europe)
STEPS = list(range(6, 241, 6))
def log(*a): print('[synop]', *a, flush=True)

# ---- colours: rain light blue → blue → violet, snow green → yellow → red, mixed pink-violet, freezing rain magenta (mm/h)
def stops(S):
    v = np.array([s[0] for s in S], float); c = np.array([s[1] for s in S], float) / 255
    return lambda x: np.stack([np.interp(x, v, c[:, k]) for k in range(4)], -1)
def steps(S):   # discrete bands, no gradients: value -> colour of the highest threshold it passes
    v = np.array([q[0] for q in S], float); c = np.array([q[1] + (240,) for q in S], float) / 255
    return lambda x: c[np.clip(np.searchsorted(v, x, 'right') - 1, 0, len(v) - 1)]
RAIN_S = [(0.1, (190, 235, 255)), (0.5, (120, 200, 255)), (1, (60, 140, 240)), (2, (30, 80, 220)), (4, (25, 35, 140)), (7, (110, 50, 210)), (12, (170, 30, 190))]; RAIN = steps(RAIN_S)
SNOW_S = [(0.1, (160, 225, 150)), (0.3, (80, 190, 80)), (0.7, (20, 140, 50)), (1.5, (250, 220, 40)), (3, (250, 150, 20)), (6, (230, 50, 30))]; SNOW = steps(SNOW_S)
MIX_S = [(0.1, (235, 170, 225)), (1, (200, 90, 200)), (3, (140, 30, 150))]; MIX = steps(MIX_S)
FZR_S = [(0.1, (255, 140, 170)), (1, (230, 30, 90)), (3, (150, 0, 50))]; FZR = steps(FZR_S)

def nomads(cyc, f, box):
    lo0, lo1, la0, la1 = box
    u = ('https://nomads.ncep.noaa.gov/cgi-bin/filter_gfs_0p25.pl?dir=%2Fgfs.' + cyc.strftime('%Y%m%d') + '%2F' + cyc.strftime('%H') + '%2Fatmos'
         f'&file=gfs.t{cyc:%H}z.pgrb2.0p25.f{f:03d}&var_PRMSL=on&var_TMP=on&var_PRATE=on&var_CRAIN=on&var_CSNOW=on&var_CFRZR=on&var_CICEP=on'
         f'&lev_mean_sea_level=on&lev_850_mb=on&lev_surface=on&subregion=&leftlon={lo0}&rightlon={lo1}&toplat={la1}&bottomlat={la0}')
    for k in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120) as r: g = r.read()
            if g[:4] == b'GRIB': return g
        except Exception as e: log('riprovo', f, str(e)[:100])
        time.sleep(5 * (k + 1))
    return None
def read(g):
    import cfgrib
    p = '/tmp/synop_tmp.grib2'; open(p, 'wb').write(g); F = {}
    for ds in cfgrib.open_datasets(p, backend_kwargs={'indexpath': ''}):
        for k, v in ds.data_vars.items():
            lev = ds[k].attrs.get('GRIB_typeOfLevel'); F[(k, lev)] = v.values.astype(np.float32); lat, lon = ds.latitude.values, ds.longitude.values
    lon = np.where(lon > 180, lon - 360, lon); o = np.argsort(lon); la = np.argsort(lat)
    pick = lambda *names: next((F[k] for k in F if k[0] in names), None)
    fix = lambda a: None if a is None else a[np.ix_(la, o)]
    return dict(lat=lat[la], lon=lon[o], msl=fix(pick('prmsl')) / 100, t850=fix(pick('t')) - 273.15, prate=fix(pick('prate')) * 3600,
                crain=fix(pick('crain')), csnow=fix(pick('csnow')), cfrzr=fix(pick('cfrzr')), cicep=fix(pick('cicep')))

def ptype_rgba(D, up=4):
    """one precipitation type per pixel: each type's intensity is interpolated separately (x4) and the strongest one wins"""
    P = np.nan_to_num(D['prate']); f = lambda a: np.nan_to_num(a) if a is not None else np.zeros_like(P)
    rain, snow, fz, ip = f(D['crain']), f(D['csnow']), f(D['cfrzr']), f(D['cicep'])
    mix = np.maximum(ip, rain * snow); I = [P * rain * (1 - snow), P * snow * (1 - rain), P * mix, P * fz]
    Z = [ndimage.zoom(a, up, order=1) for a in I]; S = np.stack(Z); k = S.argmax(0); v = S.max(0)
    out = np.zeros(v.shape + (4,)); m = v >= 0.1
    for j, fn in enumerate((RAIN, SNOW, MIX, FZR)):
        mm = m & (k == j)
        if mm.any(): out[mm] = fn(v[mm])
    return out

def extrema(lat, lon, msl, size):
    mn = ndimage.minimum_filter(msl, size=size, mode='nearest'); mx = ndimage.maximum_filter(msl, size=size, mode='nearest'); res = []
    edge = size // 2
    for kind, M in (('L', (msl == mn) & (msl < 1006)), ('H', (msl == mx) & (msl > 1022))):
        got = []   # a flat top (quantized fields) gives many equal cells: one label per centre, the strongest first
        for i, j in sorted(zip(*np.where(M)), key=lambda q: msl[q] if kind == 'L' else -msl[q]):
            if not (edge <= i < msl.shape[0] - edge and edge <= j < msl.shape[1] - edge): continue
            if any(abs(i - a) < size * 0.6 and abs(j - b) < size * 0.6 for a, b in got): continue
            got.append((i, j)); res.append((kind, lon[j], lat[i], msl[i, j]))
    return res


def fronts(lat, lon, T, P, area):
    """Fronts found from the fields, in the manner of Hewson (1998): the thermal front parameter on the smoothed 850 hPa
    temperature marks the warm edge of the frontal zones; the geostrophic wind from the sea-level pressure says whether
    the cold air advances (cold front) or retreats (warm front); near the centre of a deep low the two meet (occlusion).
    Returns a list of (kind, [(lon, lat), ...]) with kind 'c', 'w' or 'o'. An objective analysis: an aid, not a forecaster's chart."""
    R = 6.371e6; dy = np.radians(lat[1] - lat[0]) * R; cl = np.cos(np.radians(lat))[:, None]; dx = np.radians(lon[1] - lon[0]) * R * cl
    tau = ndimage.gaussian_filter(T, 2.0 if area != 'it' else 1.6)
    gy, gx = np.gradient(tau, axis=0) / dy, np.gradient(tau, axis=1) / dx; G = np.hypot(gx, gy) + 1e-12   # K/m
    e = 5; G[:e] = G[-e:] = 1e-12; G[:, :e] = G[:, -e:] = 1e-12   # no fronts on the edges of the data grid: smoothing there is one-sided
    G[np.abs(lat) < 18] = 1e-12   # no fronts in the tropics: weak temperature contrasts, other kinds of weather systems
    Gy, Gx = np.gradient(G, axis=0) / dy, np.gradient(G, axis=1) / dx
    tfp = -(Gx * gx + Gy * gy) / G   # K/m^2
    Ps = ndimage.gaussian_filter(P, 2.0) * 100; f = 2 * 7.292e-5 * np.sign(lat + 1e-9)[:, None] * np.sin(np.radians(np.clip(np.abs(lat), 10, 90)))[:, None]   # negative in the southern hemisphere
    py, px = np.gradient(Ps, axis=0) / dy, np.gradient(Ps, axis=1) / dx; ug, vg = -py / (1.25 * f), px / (1.25 * f)
    adv = -(ug * gx + vg * gy)   # K/s: >0 warm air arriving
    lows = [(x, y, v) for k_, x, y, v in extrema(lat, lon, ndimage.gaussian_filter(P, 2.0), 21) if k_ == 'L' and v < 1000]
    fig = plt.figure(); cs = plt.contour(lon, lat, tfp, levels=[0]); segs = cs.allsegs[0]; plt.close(fig)
    from scipy.interpolate import RegularGridInterpolator as RGI
    iG = RGI((lat, lon), G * 1e5, bounds_error=False, fill_value=0); iA = RGI((lat, lon), ndimage.gaussian_filter(adv, 1.5), bounds_error=False, fill_value=0)
    iT = RGI((lat, lon), tfp * 1e10, bounds_error=False, fill_value=0)
    out = []
    for sg in segs:
        if len(sg) < 4: continue
        pts = sg[:, ::-1]; g = iG(pts)   # (lat, lon)
        # keep the stretches of real frontal zone: strong gradient (>= 2.5 K per 100 km) where the gradient is also concentrating
        keep = g >= 2.5
        runs, cur = [], []
        for q, k_ in zip(sg, keep):
            if k_: cur.append(q)
            elif cur: runs.append(cur); cur = []
        if cur: runs.append(cur)
        for r in runs:
            r = np.array(r)
            if len(r) < 3: continue
            km = np.sum(np.hypot(np.diff(r[:, 0]) * np.cos(np.radians(r[:-1, 1])), np.diff(r[:, 1]))) * 111
            if km < 450: continue
            a = iA(r[:, ::-1]); a = np.convolve(a, np.ones(5) / 5, mode='same')
            occ = np.array([any(np.hypot((x - lx) * np.cos(np.radians(y)), y - ly) * 111 < 450 for lx, ly, _ in lows) for x, y in r])
            kind = np.where(occ, 'o', np.where(a > 0, 'w', 'c'))
            # split where the kind changes, dropping pieces too short to draw
            st_ = 0
            for i_ in range(1, len(r) + 1):
                if i_ == len(r) or kind[i_] != kind[st_]:
                    piece = r[max(0, st_ - 1):i_]
                    if len(piece) >= 3 and np.sum(np.hypot(np.diff(piece[:, 0]) * np.cos(np.radians(piece[:-1, 1])), np.diff(piece[:, 1]))) * 111 > 250: out.append((kind[st_], piece, gx, gy))
                    st_ = i_
    return out, (gx, gy)

def draw_fronts(ax, lat, lon, FR, lo0, lo1):
    """Front symbols: cold = blue triangles, warm = red half-circles, occluded = purple, both; symbols on the side the front moves to"""
    from scipy.interpolate import RegularGridInterpolator as RGI
    col = {'c': '#1d4ed8', 'w': '#dc2626', 'o': '#7e22ce'}; sz = (lo1 - lo0) / 120
    for kind, r, gx, gy in FR:
        ax.plot(r[:, 0], r[:, 1], color=col[kind], lw=2.4, solid_capstyle='round', zorder=8)
        cl = np.cos(np.radians(r[:, 1])); X, Y = r[:, 0] * cl.mean(), r[:, 1]
        d = np.concatenate([[0], np.cumsum(np.hypot(np.diff(X), np.diff(Y)))]); step = sz * 3.2
        iGx = RGI((lat, lon), gx, bounds_error=False, fill_value=0); iGy = RGI((lat, lon), gy, bounds_error=False, fill_value=0)
        for n_, s_ in enumerate(np.arange(step / 2, d[-1] - step / 4, step)):
            j = min(np.searchsorted(d, s_), len(r) - 1); j0 = max(j - 1, 0)
            tx, ty = X[j] - X[j0], Y[j] - Y[j0]; L = np.hypot(tx, ty) or 1; tx, ty = tx / L, ty / L
            nx, ny = -ty, tx
            wx, wy = iGx([[r[j, 1], r[j, 0]]])[0], iGy([[r[j, 1], r[j, 0]]])[0]   # towards the warm air
            if nx * wx * cl.mean() + ny * wy < 0: nx, ny = -nx, -ny
            k_ = kind if kind != 'o' else ('c' if n_ % 2 == 0 else 'w')
            if k_ == 'w': nx, ny = -nx, -ny   # a warm front advances into the cold air
            cx, cy = X[j], Y[j]
            if k_ == 'c': poly = [(cx - tx * sz, cy - ty * sz), (cx + tx * sz, cy + ty * sz), (cx + nx * sz * 1.5, cy + ny * sz * 1.5)]
            else:
                th = np.linspace(0, np.pi, 9); b = np.arctan2(ty, tx)
                poly = [(cx + sz * np.cos(b + t), cy + sz * np.sin(b + t)) for t in th]
                if (np.cos(b + np.pi / 2) * nx + np.sin(b + np.pi / 2) * ny) < 0: poly = [(cx + sz * np.cos(b - t), cy + sz * np.sin(b - t)) for t in th]
            ax.fill([q[0] / cl.mean() for q in poly], [q[1] for q in poly], color=col[kind], lw=0, zorder=8)

T8_LEV = np.round(np.arange(-32, 32.001, 0.5), 1)   # a colour every 0.5 °C
T8_COLS = ['#3b1f6e', '#4a3fb0', '#2f6fd8', '#55a7ee', '#9ed3f5', '#e6f3fb', '#fbf0d6', '#f9cf7c', '#f3a046', '#e2682b', '#c23224', '#8a1530', '#5b0f2a']
T8_CMAP = matplotlib.colors.LinearSegmentedColormap.from_list('t850', T8_COLS, N=len(T8_LEV) + 1)
T2_LEV = np.round(np.arange(-24, 40.001, 0.5), 1)   # 2 m temperature: same palette, shifted to the range of surface values
T2_CMAP = matplotlib.colors.LinearSegmentedColormap.from_list('t2m', T8_COLS, N=len(T2_LEV) + 1)
ZT_LEV = np.round(np.arange(-30, 30.001, 0.5), 1)   # 850 hPa temperature with 500 hPa heights: a livelier scale of its own, every 0.5 °C
ZT_CMAP = matplotlib.colors.LinearSegmentedColormap.from_list('zt', ['#2d1b69', '#3b2aa8', '#1d4ed8', '#0284c7', '#22b8d8', '#5ed6c4', '#8fe0a0', '#cdeb8b', '#fbe58a', '#fbbf3c', '#f7902a', '#e8551e', '#c42222', '#8e1230', '#4c0519'], N=len(ZT_LEV) + 1)
DEM, DEMW = {}, {}
def dem_eu():
    """Copernicus GLO-90 relief at 0.01° (release static-data, /tmp/dem_eu.npz): None if missing"""
    if 'z' not in DEM:
        p_ = os.environ.get('DEM_EU', '/tmp/dem_eu.npz')
        if not os.path.exists(p_): DEM['z'] = None; return None
        d = np.load(p_); DEM.update(z=d['z'].astype(np.float32), lat=d['lat'], lon=d['lon'])
    return DEM if DEM['z'] is not None else None
def dem_world():
    """NOAA ETOPO 2022 relief at 0.05° for the rest of the world (release static-data, /tmp/dem_world.npz): None if missing"""
    if 'z' not in DEMW:
        p_ = os.environ.get('DEM_WORLD', '/tmp/dem_world.npz')
        if not os.path.exists(p_): DEMW['z'] = None; return None
        d = np.load(p_); DEMW.update(z=d['z'].astype(np.float32), lat=d['lat'], lon=d['lon'])
    return DEMW if DEMW['z'] is not None else None
def dem_for(la0, la1, lo0, lo1):   # the finest relief that covers the whole map
    for G in (dem_eu(), dem_world()):
        if G is not None and G['lat'][0] <= la0 - 0.4 and G['lat'][-1] >= la1 + 0.4 and G['lon'][0] <= lo0 - 0.4 and G['lon'][-1] >= lo1 + 0.4: return G
    return None
def t2_downscaled(lat, lon, T2, la0, la1, lo0, lo1, step):
    """2 m temperature of the consensus brought down to the real relief: the model sees smoothed mountains, so each
    point gets 6.5 °C per km of difference between the model terrain (relief averaged over the model grid) and the real one"""
    from scipy.interpolate import RegularGridInterpolator as RGI
    la = np.arange(la0, la1 + 1e-9, step); lo = np.arange(lo0, lo1 + 1e-9, step)
    # holes or corrupt patches in a member's 2 m field (e.g. a missing piece of the download): nearest valid value; over
    # the open sea, anything more than 7 °C away from the median of its 6° neighbourhood is replaced by that median
    G = dem_for(la0, la1, lo0, lo1); T2 = np.array(T2, np.float32); bad = ~np.isfinite(T2)
    if bad.all(): T2 = np.zeros_like(T2)
    elif bad.any(): T2 = T2[tuple(ndimage.distance_transform_edt(bad, return_distances=False, return_indices=True))]
    out_ = np.zeros(T2.shape, bool); med = T2
    if G is not None:   # over the open sea the 2 m temperature is smooth: a patch far off its 6° surroundings is broken data
        r = float(G['lat'][1] - G['lat'][0]); s_ = max(1, int(round(0.25 / r)))
        sea = RGI((G['lat'][::s_], G['lon'][::s_]), G['z'][::s_, ::s_], bounds_error=False, fill_value=0)(np.stack(np.meshgrid(lat, lon, indexing='ij'), -1)) < 1
        sea = ndimage.binary_erosion(sea, iterations=2); med6 = ndimage.median_filter(T2, size=max(3, int(round(6 / abs(float(lat[1] - lat[0]))))))
        out_ |= sea & (np.abs(T2 - med6) > 7); med = np.where(sea, med6, med)
    if out_.any(): T2 = np.where(out_, med, T2)
    T = RGI((lat, lon), T2, bounds_error=False, fill_value=None)(np.stack(np.meshgrid(la, lo, indexing='ij'), -1))
    if G is None: return la, lo, T
    r = float(G['lat'][1] - G['lat'][0])
    i0, i1 = np.searchsorted(G['lat'], la0 - 0.5), np.searchsorted(G['lat'], la1 + 0.5); j0, j1 = np.searchsorted(G['lon'], lo0 - 0.5), np.searchsorted(G['lon'], lo1 + 0.5)
    Z = G['z'][i0:i1, j0:j1]; gla, glo = G['lat'][i0:i1], G['lon'][j0:j1]
    if Z.shape[0] < 20 or Z.shape[1] < 20: return la, lo, T
    k = max(1, int(round(step / r))); n0, n1 = Z.shape[0] // k * k, Z.shape[1] // k * k
    Zr = Z[:n0, :n1].reshape(n0 // k, k, n1 // k, k).mean((1, 3)); lar = gla[:n0].reshape(-1, k).mean(1); lor = glo[:n1].reshape(-1, k).mean(1)
    b = max(1, int(round(0.05 / r))); m0, m1 = Z.shape[0] // b * b, Z.shape[1] // b * b   # model-like terrain: 0.05° blocks averaged over one model grid cell
    Zm = ndimage.uniform_filter(Z[:m0, :m1].reshape(m0 // b, b, m1 // b, b).mean((1, 3)), size=max(1, int(round(abs(float(lat[1] - lat[0])) / (b * r)))))
    lam = gla[:m0].reshape(-1, b).mean(1); lom = glo[:m1].reshape(-1, b).mean(1)
    P = np.stack(np.meshgrid(la, lo, indexing='ij'), -1)
    zr = RGI((lar, lor), Zr, bounds_error=False, fill_value=0)(P); zm = RGI((lam, lom), Zm, bounds_error=False, fill_value=0)(P)
    land = zr > 1
    return la, lo, np.where(land, T + 0.0065 * (zm - zr), T)
Z5_CMAP = matplotlib.colors.LinearSegmentedColormap.from_list('z5a', ['#312e81', '#3b5bdb', '#74a7f0', '#c4dcf7', '#f1f1ee', '#f7d4b5', '#f0996a', '#d2462f', '#7f1d1d'], N=20)
# ---- one look for every map (tools/mapstyle.py): title with the valid time in Italian local time, product in plain words, run and credits small,
# A/B centres with one colour convention, a compact legend with units
PRODUCT = {'prec': 'Pressione al suolo e precipitazioni', 't850': 'Temperatura a 850 hPa (circa 1500 m) e pressione al suolo',
           'zt': 'Temperatura a 850 hPa (circa 1500 m) e geopotenziale a 500 hPa', 'z500': 'Geopotenziale a 500 hPa e anomalia rispetto al 1991-2020', 't2m': 'Temperatura a 2 m sul rilievo reale'}
def head(valid, run, f, who='', acc=None, place=None):
    """what a map is about, for its title: valid time and run (UTC datetimes), lead time in hours, who made it (model, members, scenario),
    acc = hours over which the precipitation intensity is averaged, place = name of the area when the outline does not say it (the poles)"""
    return dict(valid=valid, run=run, f=f, who=who, acc=acc, place=place)
def boxes(ax, title, credit, mode):
    if not isinstance(title, dict):   # a plain text title (tests, old callers)
        if title: MS.title(ax, title)
        if credit: MS.credit(ax, credit)
        return
    prod = PRODUCT[mode] + (f' (media delle {title["acc"]} ore precedenti)' if mode == 'prec' and title.get('acc') else '')
    MS.title(ax, MS.when(title['valid']), (title['place'] + ' · ' if title.get('place') else '') + prod, title.get('who') or None)
    MS.credit(ax, ' · '.join(x for x in (MS.stamp(title['run'], title['f']), 'ora italiana', credit) if x))
def legend(ax, mode, title=None, zoom=False, polar=False):
    acc = title.get('acc') if isinstance(title, dict) else None; pl = 'linee nere: pressione al suolo (hPa)'
    if mode == 'prec':
        rows = [('Pioggia', RAIN_S[:6] if polar else RAIN_S), ('Neve', SNOW_S)] + ([] if polar else [('Mista', MIX_S), ('Gelicidio', FZR_S)])
        MS.legend_bands(ax, 'Precipitazione · mm/h' + (f', media su {acc} ore' if acc else ''), rows, notes=(pl, 'tratteggio blu: 0 °C a 850 hPa (circa 1500 m)'))
    elif mode == 't850': MS.legend_bar(ax, 'Temperatura a 850 hPa · °C', T8_CMAP, matplotlib.colors.BoundaryNorm(T8_LEV, T8_CMAP.N, extend='both'), list(range(-32, 33, 8)), notes=(pl, 'tratteggio: isoterme, in blu 0 °C'))
    elif mode == 'zt': MS.legend_bar(ax, 'Temperatura a 850 hPa · °C', ZT_CMAP, matplotlib.colors.BoundaryNorm(ZT_LEV, ZT_CMAP.N, extend='both'), list(range(-30, 31, 10)), notes=('linee nere: geopotenziale a 500 hPa (dam), spessa 552', 'tratteggio: 0 °C e −5 °C a 850 hPa'))
    elif mode == 'z500': MS.legend_bar(ax, 'Anomalia del geopotenziale a 500 hPa · dam', Z5_CMAP, matplotlib.colors.BoundaryNorm(np.concatenate([[-400], np.arange(-36, 37, 4), [400]]), Z5_CMAP.N), list(range(-36, 37, 12)), notes=('linee nere: geopotenziale a 500 hPa (dam)', 'linee grigie: pressione al suolo (hPa)'))
    elif mode == 't2m': MS.legend_bar(ax, 'Temperatura a 2 m · °C', T2_CMAP, matplotlib.colors.BoundaryNorm(T2_LEV, T2_CMAP.N, extend='both'), list(range(-24, 41, 8)), notes=(pl, 'tratteggio blu: 0 °C a 2 m'))
def isobars(ax, lon, lat, P, iso, bold):
    """isobars every 4 hPa with their value; in between thin and unlabelled ones, every 1 hPa on the zoomed areas (iso < 4), every 2 hPa on the
    continents, none on the oceans (more than 90 degrees wide, where they would run into each other)"""
    st = 1 if iso < 4 else 2 if lon[-1] - lon[0] <= 90 else 4; v = np.arange(940, 1061, st)
    for lev, lw, al in ((v[v % 4 == 2], 0.55, 0.75), (v[v % 2 == 1], 0.35, 0.55)):
        if len(lev): ax.contour(lon, lat, P, levels=lev, colors='#1d232b', linewidths=lw, alpha=al, zorder=5)
    cs = ax.contour(lon, lat, P, levels=np.arange(940, 1061, 4), colors='#1d232b', linewidths=0.95 if bold else 0.7, alpha=1 if bold else 0.85, zorder=5)
    for t in ax.clabel(cs, fmt='%d', fontsize=7.5, inline=True, inline_spacing=3): t.set_path_effects(MS.halo(1.8, .8))
def finish(fig, fn):
    """256-colour PNG: 216 colours chosen on the picture (median cut) plus the exact colours of the legend, which are only a few
    pixels and would otherwise be merged into the colours of the map (legend and map must match)"""
    fig.savefig(fn + '.tmp.png', dpi=100); keep = list(dict.fromkeys(getattr(fig, '_ms_pal', [])))[:40]; plt.close(fig)
    from PIL import Image
    I = Image.open(fn + '.tmp.png').convert('RGB'); pal = I.quantize(colors=256 - len(keep), method=Image.MEDIANCUT).getpalette()[:(256 - len(keep)) * 3] + [v for c in keep for v in c]
    P = Image.new('P', (1, 1)); P.putpalette(pal + [0] * (768 - len(pal))); I.quantize(palette=P, dither=Image.Dither.NONE).save(fn); os.remove(fn + '.tmp.png')
def draw(D, area, title, fn, smooth=None, credit=None, mode='prec'):
    """title: head(...) (valid time, run, lead, who) or a plain text"""
    A = AREAS[area]; lo0, lo1, la0, la1 = A['b']
    i0, i1 = np.searchsorted(D['lat'], la0), np.searchsorted(D['lat'], la1, 'right'); j0, j1 = np.searchsorted(D['lon'], lo0), np.searchsorted(D['lon'], lo1, 'right')
    S = {k: (v[i0:i1, j0:j1] if isinstance(v, np.ndarray) and v.ndim == 2 else v) for k, v in D.items()}; lat, lon = D['lat'][i0:i1], D['lon'][j0:j1]
    asp = 1 / np.cos(np.radians((la0 + la1) / 2)); W = A['w'] / 100; H = W * (la1 - la0) * asp / (lo1 - lo0)
    fig = plt.figure(figsize=(W, H), dpi=100); ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(lo0, lo1); ax.set_ylim(la0, la1); ax.set_aspect(asp); ax.axis('off')
    if mode == 'fronts':   # transparent layer of fronts, laid over any map of the same area
        fig.patch.set_alpha(0)
        try: draw_fronts(ax, lat, lon, fronts(lat, lon, np.nan_to_num(S['t850'], nan=np.nanmean(S['t850'])), np.nan_to_num(S['msl'], nan=1013), area)[0], lo0, lo1)
        except Exception as e: log('fronti non disegnati', repr(e)[:120])
        fig.savefig(fn, dpi=100, transparent=True); plt.close(fig)
        from PIL import Image
        Image.open(fn).quantize(colors=16, method=Image.FASTOCTREE).save(fn); return
    ax.add_patch(plt.Rectangle((lo0, la0), lo1 - lo0, la1 - la0, color=MS.SEA, zorder=0))
    for r in land_rings(A['b'], '10' if area in ('it', 'naf') else '50'): a = np.array(r); ax.fill(a[:, 0], a[:, 1], color=MS.LAND, lw=0, zorder=1)
    if area == 'na':
        for r in json.load(open(os.path.join(HERE, '..', 'data', 'geo', 'na_lakes.json')))['lakes']: a = np.array(r); ax.fill(a[:, 0], a[:, 1], color=MS.SEA, lw=0, zorder=1)
    sm = lambda a, s: ndimage.gaussian_filter(a, s)
    k = smooth if smooth is not None else (1.2 if area == 'it' else 1.5 if area == 'naf' else 2.0)
    G = GEO.get(area, GEO['eu']); zoom = A['iso'] < 4; dy = (la1 - la0) * 0.025
    def frame():   # what every map has: coasts and borders, cities, title, credits, legend
        ax.set_xlim(lo0, lo1); ax.set_ylim(la0, la1); ax.set_aspect(asp)
        MS.lines(ax, G['coast'], G['border'], state=G.get('state', []), strong=True)
        span = lo1 - lo0; MS.world_towns(ax, A['b'], (W * 100, H * 100), keep=7 if span > 60 else 5 if span > 28 else 3, limit=14 if span > 60 else 16, dateline=lo1 > 180, boxed=isinstance(title, dict))
        boxes(ax, title, credit, mode); legend(ax, mode, title, zoom); finish(fig, fn)
    if mode == 'z500':     # 500 hPa: anomaly against ERA5 1991-2020 in colour, height every 6 dam, surface isobars thin; no 850 hPa lines
        Z5 = sm(np.nan_to_num(S['z500'], nan=np.nanmean(S['z500'])), k); ZA = sm(np.nan_to_num(S.get('z5a', np.zeros_like(Z5))), k)
        al = np.arange(-36, 37, 4); ax.contourf(lon, lat, ZA, levels=np.concatenate([[-400], al, [400]]), cmap=Z5_CMAP, norm=matplotlib.colors.BoundaryNorm(np.concatenate([[-400], al, [400]]), Z5_CMAP.N), alpha=0.85, zorder=2)
        zs = 4 if area != 'it' else 2; ax.contour(lon, lat, Z5, levels=np.arange(480 + zs / 2, 604, zs), colors='#111827', linewidths=0.45, alpha=0.7, zorder=5)
        cs = ax.contour(lon, lat, Z5, levels=np.arange(480, 604, zs), colors='#111827', linewidths=1.1, zorder=5); ax.clabel(cs, fmt='%d', fontsize=7.5, inline=True)
        P = sm(S['msl'], k); cs = ax.contour(lon, lat, P, levels=np.arange(940, 1061, A['iso']), colors='#475569', linewidths=0.45, alpha=0.7, zorder=4)
        # centres of the anomalies beyond ±12 dam, with the anomaly in dam
        MS.centres(ax, [(kd, x, y, (v - 1014) * 1.5) for kd, x, y, v in extrema(lat, lon, 1014 + ZA / 1.5, 33 if area != 'it' else 21)], fmt='{:+.0f}')
        return frame()
    if mode == 'zt':       # the classic chart: 850 hPa temperature in colour, 500 hPa heights as lines, highs and lows of the upper air
        T = sm(np.nan_to_num(S['t850']), k); Z5 = sm(np.nan_to_num(S['z500'], nan=np.nanmean(S['z500'])), k)
        ax.contourf(lon, lat, T, levels=np.concatenate([[-80], ZT_LEV, [80]]), cmap=ZT_CMAP, norm=matplotlib.colors.BoundaryNorm(ZT_LEV, ZT_CMAP.N, extend='both'), extend='both', alpha=0.95, zorder=2)
        tl = np.arange(-40, 41, 2 if area == 'it' else 4); tl = tl[tl != 0]
        cs = ax.contour(lon, lat, T, levels=tl, colors='#1f2937', linewidths=0.35, alpha=0.55, zorder=4); ax.clabel(cs, fmt='%d', fontsize=6.5, inline=True)
        for v, c, lw in ((0, '#0b2a6f', 1.5), (-5, '#3b1f8f', 1.0)):   # 0 °C and −5 °C at 850 hPa: snow to low levels with precipitation below about −5
            cs = ax.contour(lon, lat, T, levels=[v], colors=c, linewidths=lw, linestyles='--', zorder=4); ax.clabel(cs, fmt=f'{v}°', fontsize=7.5, inline=True)
        zs = 2 if area == 'it' else 4; ax.contour(lon, lat, Z5, levels=np.arange(480 + zs / 2, 604, zs), colors='#0f1115', linewidths=0.45, alpha=0.7, zorder=5)   # halfway lines, thin
        cs = ax.contour(lon, lat, Z5, levels=np.arange(480, 604, zs), colors='#0f1115', linewidths=1.15, zorder=5); ax.clabel(cs, fmt='%d', fontsize=8, inline=True)
        cs = ax.contour(lon, lat, Z5, levels=[552], colors='#0f1115', linewidths=2.2, zorder=5)   # 552 dam: the usual edge of cold air aloft in winter
        zm = np.nanmean(Z5)   # upper lows and highs well away from the mean height
        MS.centres(ax, [(kd, x, y, (v - 1014) / 0.8 + zm) for kd, x, y, v in extrema(lat, lon, 1014 + (Z5 - zm) * 0.8, 33 if area != 'it' else 21)])
        return frame()
    if mode == 't850':     # filled 850 hPa temperature, colour every 0.5 °C
        T = sm(np.nan_to_num(S['t850']), k); nm = matplotlib.colors.BoundaryNorm(T8_LEV, T8_CMAP.N, extend='both')
        ax.contourf(lon, lat, T, levels=np.concatenate([[-80], T8_LEV, [80]]), cmap=T8_CMAP, norm=nm, extend='both', alpha=0.92, zorder=2)
    elif mode == 't2m':    # 2 m temperature on the real relief (valleys, basins, coasts), colour every 0.5 °C
        st_ = {'it': 0.02, 'med': 0.04, 'naf': 0.03}.get(area, 0.08)
        la2, lo2, T2 = t2_downscaled(lat, lon, sm(np.nan_to_num(S['t2'], nan=np.nanmean(S['t2'])), 0.6), la0, la1, lo0, lo1, st_)
        nm = matplotlib.colors.BoundaryNorm(T2_LEV, T2_CMAP.N, extend='both')
        ax.contourf(lo2, la2, T2, levels=np.concatenate([[-80], T2_LEV, [80]]), cmap=T2_CMAP, norm=nm, extend='both', alpha=0.95, zorder=2)
        cs = ax.contour(lo2, la2, ndimage.gaussian_filter(T2, 1), levels=[0], colors='#1b4fa0', linewidths=1.2, linestyles='--', zorder=4); ax.clabel(cs, fmt='0°', fontsize=7, inline=True)
    else: ax.imshow(ptype_rgba(S, 10 if area == 'it' else 5), origin='lower', extent=(lon[0], lon[-1], lat[0], lat[-1]), interpolation='antialiased', aspect='auto', zorder=2)
    T = sm(S['t850'], k)
    if mode == 't850':     # the isotherms give the values of the colours; on the precipitation map only the 0 °C line is left, so the rain and the isobars can be read
        tl = np.arange(-40, 41, 4 if area != 'it' else 2)
        for lev, c in ((tl[tl < 0], '#1d2a44'), (tl[tl > 0], '#3a1a12')):
            cs = ax.contour(lon, lat, T, levels=lev, colors=c, linewidths=0.5, linestyles='--', zorder=4); ax.clabel(cs, fmt='%d', fontsize=7, inline=True)
    if mode != 't2m':
        cs = ax.contour(lon, lat, T, levels=[0], colors='#1b4fa0', linewidths=1.8, linestyles='--', zorder=4)
        for t in ax.clabel(cs, fmt='0 °C', fontsize=8, inline=True): t.set_fontweight('bold'); t.set_path_effects(MS.halo(2, .85))
    P = sm(S['msl'], k); isobars(ax, lon, lat, P, A['iso'], mode == 'prec')
    MS.centres(ax, extrema(lat, lon, P, 33 if area != 'it' else 21))
    frame()

def draw_polar(D, title, fn, credit=None, mode='prec', W=1000, south=False):
    """North Pole chart in polar stereographic projection (30°N to the pole, Europe at the bottom): pressure, 850 hPa temperature,
    precipitation (green rain, blue snow) or filled 850 hPa temperature."""
    if south:   # South Pole: the same chart on the mirrored latitudes, with the vertical axis turned over (seen from above the South Pole)
        D = {k: (v[::-1] if isinstance(v, np.ndarray) and v.ndim == 2 else v) for k, v in D.items()}; D['lat'] = -np.asarray(D['lat'])[::-1]
    keep = D['lat'] <= 89.5                                                # the pole row is a single point: left out
    lat, lon = D['lat'][keep], np.append(D['lon'], D['lon'][0] + 360)          # close the circle
    cyc = lambda a: np.concatenate([a[keep], a[keep][:, :1]], 1)
    LO, LA = np.meshgrid(np.radians(lon), lat); R = np.tan(np.radians(90 - LA) / 2); X, Y = R * np.sin(LO), -R * np.cos(LO)
    rmax = np.tan(np.radians(60) / 2)
    pj = lambda lo_, la_: (np.tan(np.radians(90 - np.asarray(la_)) / 2) * np.sin(np.radians(lo_)), -np.tan(np.radians(90 - np.asarray(la_)) / 2) * np.cos(np.radians(lo_)))
    fig = plt.figure(figsize=(W / 100, W / 100), dpi=100); ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(-rmax, rmax); ax.set_ylim(*((rmax, -rmax) if south else (-rmax, rmax))); ax.set_aspect(1); ax.axis('off')
    clip = plt.Circle((0, 0), rmax, transform=ax.transData)
    ax.add_patch(plt.Circle((0, 0), rmax, color=MS.SEA, zorder=0))
    # land: a 0.5° mask built in lon/lat (polygons crossing the date line would fill the wrong side once projected), then drawn projected
    global _PMASK, _PMASKS
    if south:
        if '_PMASKS' not in globals():
            from matplotlib.path import Path
            mla = np.arange(25, 89.76, 0.5); mlo = np.arange(-180, 180.01, 0.5); MO, MA = np.meshgrid(mlo, mla); pts = np.c_[MO.ravel(), MA.ravel()]; m = np.zeros(len(pts), bool)
            for r in json.load(open(os.path.join(HERE, '..', 'data', 'geo', 'land50.json'))):
                a = np.array(r, float)
                if a[:, 1].min() > -25: continue
                a[:, 1] = -a[:, 1]; m |= Path(a).contains_points(pts)
            m |= MA.ravel() >= 78.5   # the Antarctic ice shelves around the pole
            _PMASKS = (mla, mlo, m.reshape(MA.shape).astype(float))
        PM = _PMASKS
    elif '_PMASK' not in globals():
        from matplotlib.path import Path
        mla = np.arange(25, 89.76, 0.5); mlo = np.arange(-180, 180.01, 0.5); MO, MA = np.meshgrid(mlo, mla); pts = np.c_[MO.ravel(), MA.ravel()]; m = np.zeros(len(pts), bool)
        for r in json.load(open(os.path.join(HERE, '..', 'data', 'geo', 'land50.json'))):
            a = np.array(r)
            if a[:, 1].max() < 25: continue
            m |= Path(a).contains_points(pts)
        _PMASK = (mla, mlo, m.reshape(MA.shape).astype(float))
    mla, mlo, mk = PM if south else _PMASK; MO, MA = np.meshgrid(np.radians(mlo), mla); RR = np.tan(np.radians(90 - MA) / 2)
    q1 = ax.contourf(RR * np.sin(MO), -RR * np.cos(MO), mk, levels=[0.5, 2], colors=[MS.LAND], zorder=1)
    q0 = ax.contour(RR * np.sin(MO), -RR * np.cos(MO), mk, levels=[0.5], colors=['white'], linewidths=2.0 if mode == 't850' else 0, alpha=.45, zorder=3)
    q2 = ax.contour(RR * np.sin(MO), -RR * np.cos(MO), mk, levels=[0.5], colors=[MS.COAST], linewidths=0.9, zorder=3)
    for q in (q1, q0, q2):
        try: q.set_clip_path(clip)
        except Exception: pass
    sm = lambda a, s: ndimage.gaussian_filter(np.nan_to_num(a), (s, s), mode=('nearest', 'wrap'))
    T = cyc(sm(D['t850'], 1.2)); P = cyc(sm(D['msl'], 1.8)); arts = []   # more smoothing for the pressure: over Greenland and Siberia it is extrapolated below high ground
    if mode == 't850':
        nm = matplotlib.colors.BoundaryNorm(T8_LEV, T8_CMAP.N, extend='both')
        arts.append(ax.contourf(X, Y, T, levels=np.concatenate([[-80], T8_LEV, [80]]), cmap=T8_CMAP, norm=nm, extend='both', alpha=0.92, zorder=2))
        tl = np.arange(-40, 41, 4)   # the isotherms give the values of the colours; the precipitation chart keeps only the 0 °C line
        for lev, c in ((tl[tl < 0], '#1d2a44'), (tl[tl > 0], '#3a1a12')):
            cs = ax.contour(X, Y, T, levels=lev, colors=c, linewidths=0.6, linestyles='--', zorder=4); arts.append(cs)
    else:
        pr = cyc(sm(D['prate'], 0.7)); sn = cyc(np.nan_to_num(D['csnow']))
        lv = [0.1, 0.5, 1, 2, 4, 7, 99]
        arts.append(ax.contourf(X, Y, np.where(sn > 0.5, 0, pr), levels=lv, colors=['#a0e196', '#50be50', '#148c32', '#fadc28', '#fa9614', '#e6321e'], alpha=0.85, zorder=2))
        arts.append(ax.contourf(X, Y, np.where(sn > 0.5, pr, 0), levels=lv, colors=['#beebff', '#78c8ff', '#3c8cf0', '#1e50dc', '#6e32d2', '#aa1ebe'], alpha=0.85, zorder=2))
    cs = ax.contour(X, Y, T, levels=[0], colors='#1b4fa0', linewidths=1.5, linestyles='--', zorder=4); arts.append(cs)
    cs = ax.contour(X, Y, P, levels=np.arange(940, 1061, 4), colors='#1d232b', linewidths=0.8, zorder=5); ax.clabel(cs, fmt='%d', fontsize=7, inline=True); arts.append(cs)
    for a_ in arts:
        try: a_.set_clip_path(clip)
        except Exception:
            for c_ in getattr(a_, 'collections', []): c_.set_clip_path(clip)
    for la_ in (40, 50, 60, 70, 80):
        t = np.linspace(0, 2 * np.pi, 361); r_ = np.tan(np.radians(90 - la_) / 2); ax.plot(r_ * np.sin(t), -r_ * np.cos(t), color='#8b96a3', lw=0.35, ls=':', zorder=3)
    for lo_ in range(0, 360, 30):
        x0, y0 = pj(lo_, 30); ax.plot([0, x0], [0, y0], color='#8b96a3', lw=0.35, ls=':', zorder=3)
    E_, kept = sorted(extrema(lat, D['lon'], sm(D['msl'], 1.0)[keep], 15), key=lambda e: -abs(e[3] - 1013)), []
    gc = lambda a, b: np.degrees(np.arccos(np.clip(np.sin(np.radians(a[2])) * np.sin(np.radians(b[2])) + np.cos(np.radians(a[2])) * np.cos(np.radians(b[2])) * np.cos(np.radians(a[1] - b[1])), -1, 1)))
    for e in E_:                                   # one centre per 18° (about 2,000 km), at most 14
        if e[2] >= 33 and len(kept) < 14 and all(gc(e, k) > 18 for k in kept): kept.append(e)
    MS.centres(ax, kept, xy=pj)
    ax.add_patch(plt.Circle((0, 0), rmax, fill=False, ec=MS.COAST, lw=0.8, zorder=7))
    boxes(ax, title, credit, mode); legend(ax, mode, title, polar=True); finish(fig, fn)

def main():
    os.makedirs(OUT, exist_ok=True)
    if TEST:   # synthetic fields: a deep low over the Gulf of Genoa with cold air on its back
        lat = np.arange(18, 72.01, 0.25); lon = np.arange(-135, 45.01, 0.25); LO, LA = np.meshgrid(lon, lat)
        r = np.hypot((LO - 9) * 0.7, LA - 44); msl = 1018 - 30 * np.exp(-(r / 6) ** 2) + 6 * np.exp(-(np.hypot(LO + 20, LA - 50) / 10) ** 2)
        t850 = 22 - 0.55 * (LA - 25) - 6 * np.exp(-(np.hypot(LO - 2, LA - 47) / 7) ** 2) + 3 * np.sin(LO / 9)
        pr = np.clip(6 * np.exp(-(np.hypot(LO - 12, LA - 44) / 4) ** 2) + 2.5 * np.exp(-(np.hypot(LO - 6, LA - 46) / 3) ** 2) - 0.2, 0, None)
        cold = t850 < 0; D = dict(lat=lat, lon=lon, msl=msl, t850=t850, prate=pr, crain=(~cold).astype(float), csnow=cold.astype(float), cfrzr=((t850 > 0) & (t850 < 1.5) & (LA > 45.5)).astype(float), cicep=np.zeros_like(pr))
        for a in AREAS: draw(D, a, f'TEST · GFS 0,25° · {AREAS[a]["lab"]}', os.path.join(OUT, f'{a}_test.png')); log('test', a)
        return
    now = dt.datetime.now(dt.timezone.utc).replace(minute=0, second=0, microsecond=0); cyc = None
    for back in range(4, 30, 6):      # newest run whose +240 h file is already out (about 5 h after the run time)
        c = now - dt.timedelta(hours=back); c = c.replace(hour=c.hour // 6 * 6)
        if nomads(c, 240, (0, 1, 45, 46)): cyc = c; break
    if not cyc: log('nessuna corsa GFS completa disponibile'); return
    log('corsa', cyc.strftime('%Y-%m-%d %HZ')); frames = []
    for f in STEPS:
        ok = True
        for dom, box in DL.items():
            g = nomads(cyc, f, box)
            if not g: ok = False; log('manca', dom, f); continue
            D = read(g); valid = cyc + dt.timedelta(hours=f)
            title = head(valid, cyc, f, 'GFS 0,25°'); cr = 'NOAA GFS'
            for a in (['eu', 'it', 'med'] if dom == 'eu' else ['na']):
                draw(D, a, title, os.path.join(OUT, f'{a}_{f:03d}.png'), credit=cr)
                draw(D, a, title, os.path.join(OUT, f'{a}_{f:03d}_t.png'), mode='t850', credit=cr)
        if ok: frames.append([f, (cyc + dt.timedelta(hours=f)).strftime('%Y-%m-%dT%H:00Z')])
        time.sleep(1)
    json.dump({'made': int(time.time()), 'run': cyc.strftime('%Y-%m-%dT%HZ'), 'model': 'NOAA GFS 0,25°', 'frames': frames, 'areas': {k: v['lab'] for k, v in AREAS.items()}}, open(os.path.join(OUT, 'index.json'), 'w'))
    log('fatto', len(frames), 'passi')

if __name__ == '__main__': main()

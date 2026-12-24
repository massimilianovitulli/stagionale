"""Adriatic sea-effect ("Neve adriatica", ASE) at the resolution of the model: hourly cloud layers, rain, snow, cumulonimbus and the
precipitation bands ("trenini") from ICON-2I (ItaliaMeteo-ARPAE, about 2.2 km, CC BY 4.0, open data on MeteoHub), over the Adriatic and
the Italian side of it. Nothing is interpolated in time: every picture is one hourly output of the model.

Writes OUT/c_YYYYMMDDHH.png (R, G, B = low, middle, high cloud cover, 0-250 = 0-100 %), OUT/p_YYYYMMDDHH.png (R = rain, G = snow and graupel,
both mm/h on the logarithmic byte scale of tools/rain_grid.py; B = cumulonimbus score 0-250, a core from 125 up) and OUT/index.json
(grid, hours, and for every hour: bands with their axis, strength and landing place, cumulonimbus cores, low-level wind on a coarse grid,
snow and freezing levels of the towns). Published on the branch 'asehd' without history. File names = UTC hour at which the hour ends.

CUMULONIMBUS "previsti dal modello". ICON-2I resolves deep convection explicitly, so a cumulonimbus is looked for where the model itself
builds one, with a score in which independent signs add up (none of them alone is enough, except lightning):
  - LPI, lightning potential index (Yair et al. 2010, J. Geophys. Res. 115, D04205; Lynn & Yair 2010): updraught energy where graupel,
    ice and supercooled water coexist between 0 and -20 degC, i.e. the charging zone of a cumulonimbus. LPI >= 1 J/kg is a core by itself;
  - graupel reaching the ground (GRAU_GSP): riming in a vigorous updraught, the signature of winter sea-effect cumulonimbus, which are
    shallow (tops 4-6 km) and often give little lightning;
  - ascent through the depth of the cloud: OMEGA at 700 and 500 hPa (-3 Pa/s is about 0.4 m/s on the grid mean: only convective cells reach it);
  - intensity of the precipitation (>= 3 mm/h, >= 6 mm/h);
  - CAPE of the mixed layer, and low + middle cloud covering the cell (a tower, not a shallow shower).
The score is 0-1; >= 0.5 is a core. The criterion is printed in the index ('cb') so that the app can state it.

BANDS. Sea- and lake-effect precipitation organises in bands along the low-level wind when cold air crosses warmer water (Niziol 1987;
Steenburgh & Nakai 2020, Bull. Amer. Meteor. Soc. 101, on the Sea of Japan; for the Adriatic the bora jets that leave the gaps of the
Dinaric coast). Here the bands are not drawn from hypothetical gates: they are the elongated objects of precipitation (bridged by low-level
ascent under low cloud) that the model produces, roughly parallel to the mean 925-850 hPa wind. The axis is the median line of the object
across the wind, weighted by precipitation and cumulonimbus score, so that it passes through the embedded cores. Upstream the line follows
the wind back to the Balkan coast. Downstream it goes on along the low-level wind, inland, to the TOP OF THE RISE of the air within 100 km (see landing()):
landfalling bands intensify on the first relief, where the flow is lifted (Minder et al. 2015, Mon. Wea. Rev. 143; Campbell & Steenburgh
2017, Mon. Wea. Rev. 145; Veals et al. 2018), in Puglia the Murge. Ascent = orographic lift u . grad(h) on the model terrain plus the
low-level vertical motion of the model (OMEGA at 925-850 hPa); the search stops at the main crest. Bands keep their identity from one hour
to the next (nearest axis), so the lines do not jump in an animation. Where the flow is right but the model has no band, a "corridoio
possibile" from each gap of the Dinaric coast is given, marked as such.

Usage: python tools/ase_hd.py OUTDIR [--test]"""
import os, sys, re, json, shutil, datetime as dt
import numpy as np
from scipy import ndimage
OUT = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('--') else '/tmp/asehd'; TEST = '--test' in sys.argv
HERE = os.path.dirname(os.path.abspath(__file__))
DS = 'ICON-2I_SURFACE_PRESSURE_LEVELS'; CREDIT = 'ICON-2I · ItaliaMeteo-ARPAE (CC BY 4.0)'
BOX = (11.4, 20.5, 38.5, 45.5)          # lon0, lon1, lat0, lat1: the Adriatic, its Balkan coast and the Italian side down to the Ionian
HOURS = 72; MIN_HOURS = 24; RMAX = 150.0; DRY = 0.05
GATES = [('Bora di Senj', 14.7, 44.82), ('Velebit', 15.15, 44.2), ('Spalato', 16.2, 43.4), ('Narenta', 17.25, 42.95), ('Dubrovnik', 18.05, 42.5), ('Montenegro', 18.6, 41.95)]
CB_TEXT = 'score 0-1 = 0.5*[LPI>=1] + 0.3*[graupel>=0.2 mm/h] + 0.2*[ascent 700 or 500 hPa <= -3 Pa/s] + 0.15*[precipitation>=3] + 0.15*[precipitation>=6] + 0.1*[CAPE>=150] + 0.1*[low and middle cloud >= 90%]; core >= 0.5'
def log(*a): print('[ase_hd]', *a, flush=True)
def enc(v):
    v = np.nan_to_num(v, nan=0.0); b = np.round(1 + 253 * np.log1p(np.clip(v, 0, RMAX)) / np.log1p(RMAX)); return np.where(v < DRY, 0, np.clip(b, 1, 254)).astype(np.uint8)

# ---------------- geometry of the grid (lat and lon 1-D, ascending)
class Grid:
    def __init__(s, lat, lon):
        s.lat, s.lon = np.asarray(lat, float), np.asarray(lon, float); s.ny, s.nx = len(s.lat), len(s.lon)
        s.dy = 111.2 * abs(s.lat[1] - s.lat[0]); s.dx = 111.2 * np.cos(np.radians(s.lat.mean())) * abs(s.lon[1] - s.lon[0])     # km per cell
    def ij(s, lo, la): return (la - s.lat[0]) / (s.lat[1] - s.lat[0]), (lo - s.lon[0]) / (s.lon[1] - s.lon[0])                 # fractional row, column
    def ll(s, i, j): return s.lon[0] + j * (s.lon[1] - s.lon[0]), s.lat[0] + i * (s.lat[1] - s.lat[0])
    def at(s, A, i, j):
        """bilinear value of A at fractional (row, column); NaN outside"""
        sc = np.ndim(i) == 0; i, j = np.atleast_1d(np.asarray(i, float)), np.atleast_1d(np.asarray(j, float)); ok = (i >= 0) & (j >= 0) & (i <= s.ny - 1) & (j <= s.nx - 1)
        v = np.where(ok, ndimage.map_coordinates(A, [np.clip(i, 0, s.ny - 1), np.clip(j, 0, s.nx - 1)], order=1, mode='nearest'), np.nan); return float(v[0]) if sc else v

# ---------------- cumulonimbus
def cb_score(P, GR, LPI, W7, W5, CAPE, CL, CM):
    """score 0-1 of a model cumulonimbus in every cell (see the header). P, GR mm/h; W7, W5 = OMEGA in Pa/s; any input may be None"""
    z = np.zeros_like(P); f = lambda a: z if a is None else np.nan_to_num(a)
    asc = np.minimum(f(W7), f(W5)) <= -3.0
    s = 0.5 * (f(LPI) >= 1.0) + 0.3 * (f(GR) >= 0.2) + 0.2 * asc + 0.15 * (P >= 3) + 0.15 * (P >= 6) + 0.1 * (f(CAPE) >= 150) + 0.1 * ((f(CL) >= 90) & (f(CM) >= 90))
    s = np.where(np.nan_to_num(P) >= 0.3, s, np.minimum(s, 0.5 * (f(LPI) >= 1.0)))      # no precipitation: only lightning potential can make a core
    return ndimage.gaussian_filter(np.clip(s, 0, 1).astype(np.float32), 0.8)              # one cell of smoothing: a core is never a single pixel
def cb_cores(G, S, P, thr=0.5, most=40):
    """[lon, lat, strength 1-3] of every cumulonimbus core: the centre (weighted by the score) of each connected area with score >= thr"""
    L, n = ndimage.label(S >= thr, structure=np.ones((3, 3)))
    if not n: return []
    idx = np.arange(1, n + 1); cm = ndimage.center_of_mass(S, L, idx); area = ndimage.sum(np.ones_like(S), L, idx); mx = ndimage.maximum(S, L, idx); pm = ndimage.maximum(P, L, idx)
    out = [(float(area[k]), [round(G.ll(*cm[k])[0], 3), round(G.ll(*cm[k])[1], 3), 3 if mx[k] >= 0.85 or pm[k] >= 10 else 2 if mx[k] >= 0.65 or pm[k] >= 5 else 1]) for k in range(n) if area[k] >= 2]
    return [c for _, c in sorted(out, key=lambda q: -q[0])[:most]]

# ---------------- flow
def flow(G, U, V, sea):
    """smooth low-level wind (about 25 km) and whether it comes from the sea: mean over the Adriatic from between 330 and 120 degrees at 4 m/s or more"""
    k = 25 / G.dx; us, vs = ndimage.gaussian_filter(np.nan_to_num(U), k), ndimage.gaussian_filter(np.nan_to_num(V), k)
    adr = adriatic(G, sea)
    if adr.sum() < 50: return us, vs, False, 0.0, 0.0
    um, vm = float(us[adr].mean()), float(vs[adr].mean()); sp = float(np.hypot(um, vm)); d = (np.degrees(np.arctan2(-um, -vm)) + 360) % 360
    return us, vs, bool(sp >= 4 and (d >= 330 or d <= 120)), d, sp

def trace(G, us, vs, lo, la, sign, stop, step=4.0, far=420.0):
    """line that follows the wind (sign +1) or goes against it (-1) from a point, a point every `step` km, until stop(i, j, km) is true, the box ends or the wind dies"""
    pts = [(lo, la)]; km = 0.0
    while km < far:
        i, j = G.ij(lo, la); u, v = G.at(us, i, j), G.at(vs, i, j)
        if not np.isfinite(u) or np.hypot(u, v) < 1.5: break
        sp = np.hypot(u, v); lo += sign * u / sp * step / (111.2 * np.cos(np.radians(la))); la += sign * v / sp * step / 111.2; km += step
        i, j = G.ij(lo, la)
        if not (0 <= i <= G.ny - 1 and 0 <= j <= G.nx - 1): break
        pts.append((lo, la))
        if stop(i, j, km): break
    return pts

# ---------------- bands
def band_objects(G, P, CB, us, vs, WL, CL, sea, near_sea):
    """elongated objects of precipitation along the low-level wind. Returns [dict(mask-free: cells i, j, weights)] with axis in grid coordinates.
    The field is precipitation, bridged where low-level ascent under low cloud joins two pieces; thresholds from weak to strong, so that a wide
    rain area is split into the bands inside it."""
    Ps = ndimage.gaussian_filter(np.nan_to_num(P), 1.0); bridge = (np.nan_to_num(WL) <= -1.0) & (np.nan_to_num(CL) >= 70) if WL is not None and CL is not None else np.zeros(P.shape, bool)
    taken = np.zeros(P.shape, bool); out = []
    for thr in (0.3, 1.0, 2.5, 5.0):
        M = (Ps >= thr) | (bridge & (ndimage.maximum_filter(Ps, 5) >= thr)); L, n = ndimage.label(M, structure=np.ones((3, 3)))
        for k, sl in enumerate(ndimage.find_objects(L), 1):
            if sl is None: continue
            m = L[sl] == k
            if m.sum() < 25 or (taken[sl] & m).any(): continue
            ii, jj = np.nonzero(m); ii = ii + sl[0].start; jj = jj + sl[1].start
            if not near_sea[ii, jj].any(): continue
            w = Ps[ii, jj] + 4.0 * CB[ii, jj] + 0.05; x, y = jj * G.dx, ii * G.dy; xm, ym = np.average(x, weights=w), np.average(y, weights=w)
            C = np.cov(np.stack([x - xm, y - ym]), aweights=w); ev, evec = np.linalg.eigh(C); a = evec[:, 1]; Lk, Wk = 4 * np.sqrt(max(ev[1], 0)), 4 * np.sqrt(max(ev[0], 0))
            um, vm = float(us[ii, jj].mean()), float(vs[ii, jj].mean()); sp = np.hypot(um, vm)
            if sp < 3: continue
            wd = np.array([um, vm]) / sp
            if a @ wd < 0: a = -a
            ang = np.degrees(np.arccos(np.clip(a @ wd, -1, 1)))
            if Lk < 40 or Wk > 45 or Lk < 2.5 * Wk or ang > 35: continue
            taken[sl] |= m; out.append(dict(ii=ii, jj=jj, w=w, a=a, c=(xm, ym), L=Lk, W=Wk, thr=thr))
    return out
def median_axis(G, O, bin_km=5.0):
    """median line of an object: across-wind weighted median in bins along its long axis, then a light smoothing. Returns [(lon, lat)] from upstream to downstream"""
    a = O['a']; nrm = np.array([-a[1], a[0]]); x, y = O['jj'] * G.dx - O['c'][0], O['ii'] * G.dy - O['c'][1]; s, n = x * a[0] + y * a[1], x * nrm[0] + y * nrm[1]
    b = np.floor((s - s.min()) / bin_km).astype(int); S, N = [], []
    for k in range(b.max() + 1):
        q = b == k
        if q.sum() < 2: continue
        o = np.argsort(n[q]); cw = np.cumsum(O['w'][q][o]); N.append(n[q][o][np.searchsorted(cw, cw[-1] / 2)]); S.append(np.average(s[q], weights=O['w'][q]))
    S, N = np.array(S), np.array(N)
    if len(S) >= 5: N = np.convolve(np.pad(N, 2, mode='edge'), [0.1, 0.2, 0.4, 0.2, 0.1], mode='valid')      # 25 km of smoothing: a line, not a zigzag between cells
    X, Y = O['c'][0] + S * a[0] + N * nrm[0], O['c'][1] + S * a[1] + N * nrm[1]
    return [G.ll(yy / G.dy, xx / G.dx) for xx, yy in zip(X, Y)]

def ascent_field(G, H, us, vs, WL):
    """low-level ascent in m/s: orographic lift u . grad(h) on the terrain smoothed over about 6 km, plus half of the model's own upward motion at 925-850 hPa
    (OMEGA to w with rho*g of about 11 Pa per metre); the model term is instantaneous and noisy, the orographic one is what anchors the place"""
    hs = ndimage.gaussian_filter(np.nan_to_num(H), 6 / (2 * G.dx)); gy, gx = np.gradient(hs, G.dy * 1000, G.dx * 1000)
    oro = us * gx + vs * gy; mod = np.zeros_like(oro) if WL is None else np.clip(-ndimage.gaussian_filter(np.nan_to_num(WL), 2.0) / 11.0, 0, None)
    return ndimage.gaussian_filter(oro, 1.0) + 0.5 * mod, hs
def land_profile(G, pts, us, vs, ASC, hs, land_it, far=100.0):
    """the line continued inland along the wind, with what the air meets on the way. Returns None when it never reaches Italian land, otherwise a dict:
    pts (all points), n0 (points of the axis), d (km from the coast, negative over the sea), h (ground, m), a (ascent, m/s), first (index of the coast),
    end (last index of the search: 100 km from the coast, the sea again, or the main crest once the ground has dropped 150 m below it)"""
    path = list(pts); ext = trace(G, us, vs, path[-1][0], path[-1][1], +1, lambda i_, j_, km: False, step=2.5, far=far + 60)[1:]
    allp = path + ext; ii, jj = np.array([G.ij(lo, la) for lo, la in allp]).T
    on = np.nan_to_num(G.at(land_it.astype(np.float32), ii, jj)) >= 0.5
    if not on.any(): return None
    first = int(np.argmax(on)); seg = np.hypot(np.diff(jj) * G.dx, np.diff(ii) * G.dy); d = np.concatenate([[0], np.cumsum(seg)]); d = d - d[first]
    h = np.nan_to_num(G.at(hs, ii, jj)); a = np.nan_to_num(G.at(ASC, ii, jj)); end = len(allp) - 1; hm = -1e9
    for k in range(first, len(allp)):
        if d[k] > far or not on[k]: end = k - 1; break                 # back over the sea (the Ionian, the Tyrrhenian): the land part is over
        hm = max(hm, h[k])
        if hm >= 250 and h[k] < hm - 150: end = int(first + np.argmax(h[first:k + 1])); break      # the crest is behind: stop on it
    return None if end < first else dict(pts=allp, n0=len(path), d=d, h=h, a=a, first=first, end=end)
def landing(G, pts, us, vs, ASC, hs, land_it, far=100.0):
    """where the air pushed inland from the sea ends its rise. Two points on the way:
      the strongest ascent (steepest windward slope: 'w' m/s at 'wkm' km from the coast) and, beyond it, the TOP of that rise (the ground stops rising:
      the first crest, taken where the ground then drops by 30 m, or the end of the search). The band is marked at the top of the rise.
    Why not at the strongest ascent: on the first real run (ICON-2I 23 Dec 2026 12 UTC) the steepest slope of the Murge was at Corato-Ruvo (about 380 m,
    u.grad(h) 0.2-0.3 m/s) while the model's own rain along the same lines peaked 10-35 km further, on the Alta Murgia crest and just behind it (Poggiorsini,
    Gravina, Alberobello: 3-7 mm/h against 1-4 mm/h): the drops and flakes grown in the ascent need 15-30 minutes to fall, and the wind carries them on.
    Returns (points beyond the axis up to the mark, dict(lon, lat, h, km, w, wkm)), or ([], None) when the line never reaches Italian land or the air never rises on the way"""
    Q = land_profile(G, pts, us, vs, ASC, hs, land_it, far)
    if Q is None: return [], None
    first, end, a, h, d, allp = Q['first'], Q['end'], Q['a'], Q['h'], Q['d'], Q['pts']
    km = int(first + np.argmax(a[first:end + 1])); k = km; hm = h[km]
    if a[km] <= 0.02:      # the air does not rise anywhere on the way: flat land (the Salento), or a band that is already inland beyond the crest, going downhill. No mark
        if os.environ.get('ASE_PROF'): log('  profilo senza salita: nessun segno')
        return [], None
    for q in range(km, end + 1):
        if h[q] > hm: hm, k = h[q], q
        elif h[q] < hm - 30: break
    if os.environ.get('ASE_PROF'):      # the profile in the log, every 5 km: distance from the coast, ground, ascent; '*' strongest ascent, '<' the mark
        log('  profilo', ' '.join(f"{d[q]:.0f}km/{h[q]:.0f}m/{a[q]:+.2f}{'*' if q == km else ''}{'<' if q == k else ''}" for q in sorted(set(list(range(first, end + 1, 2)) + [k, km]))))
    return [p for p in allp[Q['n0']:k + 1]], dict(lon=round(allp[k][0], 3), lat=round(allp[k][1], 3), h=int(round(h[k])), km=int(round(max(d[k], 0))), w=round(float(a[km]), 2), wkm=int(round(max(d[km], 0))))

def resample(pts, n=28):
    P = np.array(pts, float); k = np.cos(np.radians(P[:, 1].mean())); d = np.concatenate([[0], np.cumsum(np.hypot(np.diff(P[:, 0]) * k, np.diff(P[:, 1])))])
    if d[-1] <= 0: return [[round(float(P[0, 0]), 3), round(float(P[0, 1]), 3)]] * n
    t = np.linspace(0, d[-1], n); return [[round(float(np.interp(x, d, P[:, 0])), 3), round(float(np.interp(x, d, P[:, 1])), 3)] for x in t]
_COM = None
def comune(lo, la):
    global _COM
    if _COM is None:
        try: C = json.load(open(os.path.join(HERE, '..', 'data', 'comuni.json'))); _COM = (np.array([[c[3], c[2]] for c in C], float), [c[0] for c in C])
        except Exception: _COM = (np.zeros((0, 2)), [])
    if not len(_COM[1]): return None
    d = np.hypot((_COM[0][:, 0] - lo) * np.cos(np.radians(la)), _COM[0][:, 1] - la); k = int(np.argmin(d)); return _COM[1][k] if d[k] * 111 < 15 else None
def gate_of(lo, la):
    d = [np.hypot((g[1] - lo) * np.cos(np.radians(la)), g[2] - la) * 111 for g in GATES]; k = int(np.argmin(d)); return GATES[k][0] if d[k] < 45 else None

def strength(p90):
    """class of a band from the precipitation along its axis (90th percentile, mm in the hour on the 2.2 km cells): 1 weak < 1, 2 moderate 1-4, 3 strong 4-10,
    4 very strong >= 10. The steps follow the usual intensity classes of hourly precipitation (rain: moderate from about 2, heavy from 6-10 mm/h, a downpour
    beyond 10; snow: 1 mm/h of water is about 1 cm/h, heavy from 2.5-4): "very strong" is kept for what would be a downpour, or 10 cm of snow in an hour"""
    return 4 if p90 >= 10 else 3 if p90 >= 4 else 2 if p90 >= 1 else 1
def hour_bands(G, F, ST):
    """bands and corridors of one hour. F = fields of the hour (P, CB, U, V, WL, CL), ST = static (H, sea, land_it, near_sea)"""
    us, vs, onshore, wdir, wsp = flow(G, F['U'], F['V'], ST['sea'])
    info = dict(dir=int(round(wdir)), sp=round(wsp, 1), sea=onshore)
    if not onshore: return [], info
    ASC, hs = ascent_field(G, ST['H'], us, vs, F.get('WL')); out = []
    balk = lambda i, j, km: (not ST['sea'][int(round(i)), int(round(j))]) and (not ST['land_it'][int(round(i)), int(round(j))])     # land that is not Italy: the Balkan coast
    for O in band_objects(G, F['P'], F['CB'], us, vs, F.get('WL'), F.get('CL'), ST['sea'], ST['near_sea']):
        ax = median_axis(G, O)
        if len(ax) < 4: continue
        up = trace(G, us, vs, ax[0][0], ax[0][1], -1, balk)[1:][::-1]
        ext, land = landing(G, ax, us, vs, ASC, hs, ST['land_it'])
        pv = np.nan_to_num(G.at(np.nan_to_num(F['P']), *np.array([G.ij(lo, la) for lo, la in ax]).T)); p90 = float(np.percentile(pv, 90))
        B = dict(k='band', up=resample(up, 12) if len(up) >= 2 else [], ax=resample(ax, 28), dn=resample([ax[-1]] + ext, 10) if ext else [], mm=round(float(pv.mean()), 1), mx=round(float(pv.max()), 1),
                 s=strength(p90), p90=round(p90, 1), len=int(round(O['L'])), wid=int(round(O['W'])), cb=bool((O['w'] - 0.05 - np.nan_to_num(F['P'])[O['ii'], O['jj']] >= 2.0).any()))
        if up: B['gate'] = gate_of(*up[0])
        if land: land['name'] = comune(land['lon'], land['lat']); B['land'] = land
        out.append(B)
    # no band of the model near a gap of the Dinaric coast: the corridor the wind would give it
    for nm, lo, la in GATES:
        i, j = G.ij(lo, la)
        if not (0 <= i <= G.ny - 1 and 0 <= j <= G.nx - 1): continue
        hit = lambda i_, j_, km: bool(ST['land_it'][int(round(i_)), int(round(j_))])
        c = trace(G, us, vs, lo, la, +1, hit)
        if len(c) < 6 or not ST['land_it'][tuple(int(round(v)) for v in G.ij(*c[-1]))]: continue
        if any(min(np.hypot((np.array(b['ax'])[:, 0] - q[0]) * 0.74, np.array(b['ax'])[:, 1] - q[1]).min() for q in c[::3]) * 111 < 30 for b in out if b['k'] == 'band'): continue
        ext, land = landing(G, c, us, vs, ASC, hs, ST['land_it'])
        B = dict(k='corr', up=[], ax=resample(c, 28), dn=resample([c[-1]] + ext, 10) if ext else [], gate=nm, s=0)
        if land: land['name'] = comune(land['lon'], land['lat']); B['land'] = land
        out.append(B)
    return out, info
def match(prev, cur, nid):
    """bands keep the identity of the nearest band of the hour before (mean distance of the axes under 35 km); returns the next free id"""
    used = set()
    for b in sorted(cur, key=lambda b: -b.get('mx', 0)):
        best, bd = None, 35.0; A = np.array(b['ax'])
        for p in prev:
            if p['id'] in used or p['k'] != b['k']: continue
            Q = np.array(p['ax']); d = float(np.mean([np.hypot((Q[:, 0] - a[0]) * 0.74, Q[:, 1] - a[1]).min() for a in A[::3]]) * 111)
            if d < bd: best, bd = p, d
        if best is not None: b['id'] = best['id']; used.add(best['id'])
        else: b['id'] = nid; nid += 1
    return nid

# two lines by latitude: one inland of the Italian Adriatic coast (the sea east of it is the Adriatic with the Otranto channel, not the
# Tyrrhenian nor the Gulf of Taranto), one down the middle of the Adriatic (the land west of it is Italy, east of it the Balkans)
INLAND = ([39.8, 40.2, 40.75, 41.0, 41.8, 43.0, 44.0, 45.8], [18.45, 18.2, 17.3, 16.0, 14.5, 13.0, 12.0, 12.0])
MIDSEA = ([38.5, 40.0, 41.0, 42.0, 43.0, 44.0, 45.0, 45.5], [19.2, 19.0, 18.6, 17.0, 15.3, 14.2, 13.3, 13.0])
def adriatic(G, sea):
    LO, LA = np.meshgrid(G.lon, G.lat); return sea & (LA >= 39.8) & (LO > np.interp(LA, *INLAND)) & (LO <= 19.8)
def static_masks(G, H, FR):
    """sea, Italian land (west of the middle of the Adriatic) and cells within 60 km of the Adriatic"""
    land = np.nan_to_num(FR) >= 0.5 if FR is not None else np.nan_to_num(H) > 1.0; sea = ~land
    LO, LA = np.meshgrid(G.lon, G.lat); it = land & (LO < np.interp(LA, *MIDSEA))
    near = ndimage.distance_transform_edt(~adriatic(G, sea), sampling=(G.dy, G.dx)) <= 60
    return dict(H=np.nan_to_num(H).astype(np.float32), sea=sea, land_it=it, near_sea=near)

# ---------------- fixed points with the three levels, and notable local drops of the snow level
# LEVELS at a point (metres above sea level, rounded to 50 m, median of the cells within 6 km so that one noisy cell does not decide):
#   zero   = HZEROCL, the model's height of the 0 degC isotherm;
#   snow   = SNOWLMT, the model's snowfall limit. In ICON it is the height at which the WET-BULB temperature is +1.3 degC (DWD, ICON database reference
#            manual, "SNOWLMT"): the model itself has already worked through its temperature and humidity profile, including the cooling by melting and
#            evaporation inside showers, so no profile is rebuilt here. (The +1.3 degC definition is from memory of the DWD documentation and not confirmed;
#            the first real run, 23 Dec 2026, has the limit 250-410 m below the freezing level where it precipitates, as a wet-bulb limit would be;
#            missing code 9999, valid over 87-98 % of the box.) Where the model gives no value (missing: the limit is below the ground or the
#            column is everywhere warmer) the point shows "-": nothing is guessed;
#   graupel ("nevischio") = snow limit - 450 m. Graupel is denser than snow and falls 3-5 m/s against about 1 m/s, so it crosses the melting layer in a
#            third of the time and reaches the ground with wet-bulb temperatures up to about +4/+4.5 degC (e.g. Rasmussen & Heymsfield 1987, J. Atmos.
#            Sci. 44, on the melting of graupel and hail; typical observed rain-graupel boundaries of sea-effect showers); with a wet-bulb lapse rate
#            of 6.5-7 K/km that is 400-500 m below the +1.3 degC height. This replaces the "freezing level - 700 m in showers" of the 3-hourly map.
#            'gr' = 1 only where the model really has graupel at the ground within 10 km in that hour (GRAU_GSP): otherwise the level is what it would be.
#   wet    = 1 when it precipitates (>= 0.1 mm/h within 6 km): without precipitation the levels are "if it precipitated" and the app greys them.
# NOTABLE POINTS: places where the model's own snow limit is at least 150 m lower than its surroundings (median within about 35 km: the same air mass),
# with precipitation and inside or next to a convective core: the showers of the sea effect pull the snow (and the graupel) down locally by cooling
# the air through melting and evaporation and by strong downdraughts. At most 6 per hour, the deepest first; matched with the hour before (25 km).
TOWNS = [('Ancona', 13.51, 43.6, 3), ('Pescara', 14.21, 42.46, 3), ("L'Aquila", 13.4, 42.35, 3), ('Campobasso', 14.66, 41.56, 3), ('Foggia', 15.54, 41.46, 3), ('Bari', 16.87, 41.12, 3), ('Potenza', 15.8, 40.64, 3),
         ('Matera', 16.6, 40.67, 3), ('Taranto', 17.24, 40.47, 3), ('Lecce', 18.17, 40.35, 3), ('Brindisi', 17.94, 40.63, 2), ('Altamura', 16.55, 40.83, 3), ('Santeramo in Colle', 16.76, 40.79, 2), ('Grottaglie', 17.43, 40.54, 2),
         ('Gravina in Puglia', 16.42, 40.82, 2), ('Martina Franca', 17.34, 40.7, 2), ('Andria', 16.3, 41.23, 2), ('San Severo', 15.38, 41.69, 2), ('Termoli', 14.99, 42.0, 2), ('Vasto', 14.71, 42.11, 2), ('Chieti', 14.17, 42.35, 2),
         ('Teramo', 13.7, 42.66, 2), ('Ascoli Piceno', 13.58, 42.85, 2), ('Macerata', 13.45, 43.3, 2), ('Urbino', 12.64, 43.73, 2), ('Pesaro', 12.91, 43.91, 2), ('Rimini', 12.57, 44.06, 2), ('Isernia', 14.23, 41.59, 2),
         ('Melfi', 15.65, 40.99, 2), ('Gioia del Colle', 16.92, 40.8, 2), ('Monte Sant\'Angelo', 15.96, 41.71, 2), ('Castel del Monte', 16.27, 41.08, 2), ('Perugia', 12.39, 43.11, 2), ('Benevento', 14.78, 41.13, 2),
         ('Cosenza', 16.25, 39.3, 2), ('Crotone', 17.12, 39.08, 2), ('Bologna', 11.34, 44.49, 2), ('Ravenna', 12.2, 44.42, 2)]
def fixed_points(G, ST):
    """the same points at every hour: the towns above, then a regular net over the Italian land of the box, 0.5 degrees apart on the Adriatic side from the
    Marche to Puglia and Basilicata, 1 degree elsewhere, at most 64 points, leaving out net points within 18 km of a town. [(name, lon, lat, ground m, rank, i, j)], rank 3 = shown first"""
    P = []; h = ST['H']
    def add(n, lo, la, r):
        i, j = G.ij(lo, la)
        if not (2 <= i <= G.ny - 3 and 2 <= j <= G.nx - 3) or not ST['land_it'][int(round(i)), int(round(j))]: return
        if any(np.hypot((lo - q[1]) * 0.74, la - q[2]) * 111 < (18 if n is None else 6) for q in P): return      # a net point never beside a town; towns may be close (Altamura, Gravina, Santeramo)
        ii, jj = int(round(i)), int(round(j)); P.append((n or comune(lo, la) or f'{la:.2f}N {lo:.2f}E', round(lo, 3), round(la, 3), int(round(float(np.median(h[ii - 1:ii + 2, jj - 1:jj + 2])))), r, ii, jj))
    for n, lo, la, r in TOWNS: add(n, lo, la, r)
    dense = lambda lo, la: 39.9 <= la <= 43.95 and lo >= np.interp(la, [39.9, 40.6, 41.3, 42.2, 43.1, 43.95], [15.9, 15.2, 14.3, 13.5, 12.9, 12.3])      # east of the Apennine crest
    for want in (True, False):      # the net of the Adriatic side first, then the wider one elsewhere, up to 64 points in all
        st = 0.5 if want else 1.0
        for la in np.arange(38.75, 45.31, st):
            for lo in np.arange(11.75, 20.3, st):
                if dense(lo, la) == want and len(P) < 64: add(None, float(lo), float(la), 1)
    return P
def disc(r):
    y, x = np.ogrid[-r:r + 1, -r:r + 1]; return (x * x + y * y) <= r * r
def clean_level(A):
    """a level field with the model's missing codes (negative, or absurdly high) turned into NaN"""
    if A is None: return None
    A = np.array(A, np.float32); A[~np.isfinite(A) | (A < -100) | (A > 9000)] = np.nan; return A
def point_levels(G, F, PTS):
    """[[snow, graupel, zero, wet, graupel seen], ...] for the fixed points; None where the model has no value"""
    SL, FL = clean_level(F.get('SL')), clean_level(F.get('FL')); P = np.nan_to_num(F['P']); GR = F.get('GR'); r6 = max(1, int(round(6 / G.dy))); r10 = max(1, int(round(10 / G.dy))); D6 = disc(r6); out = []
    q = lambda v: None if v is None or not np.isfinite(v) else int(round(float(v) / 50) * 50)
    for *_, i, j in PTS:
        sub = lambda A, r=r6: A[max(0, i - r):i + r + 1, max(0, j - r):j + r + 1]
        def med(A):
            if A is None: return None
            a = sub(A); m = D6[:a.shape[0], :a.shape[1]] if a.shape != D6.shape else D6; v = a[m & np.isfinite(a)]; return float(np.median(v)) if v.size >= max(3, m.sum() // 4) else None
        sl, fl = med(SL), med(FL); out.append([q(sl), q(None if sl is None else max(0.0, sl - 450)), q(fl), int(sub(P).max() >= 0.1), int(GR is not None and np.nan_to_num(sub(GR, r10)).max() >= 0.05)])
    return out
def notable(G, F, ST, most=6):
    """local drops of the model's snow limit in the showers: [dict(lon, lat, sl, gl, drop, name, core)]"""
    SL = clean_level(F.get('SL'))
    if SL is None or np.isfinite(SL).mean() < 0.2: return []
    P = np.nan_to_num(F['P']); k = 4; A = ndimage.median_filter(np.where(np.isfinite(SL), SL, np.nanmedian(SL)), 3); C = A[::k, ::k]; ok = np.isfinite(SL)[::k, ::k]
    r = max(2, int(round(35 / (G.dy * k)))); bg = ndimage.zoom(ndimage.median_filter(C, footprint=disc(r), mode='nearest'), k, order=1)[:A.shape[0], :A.shape[1]]
    if bg.shape != A.shape: bg = np.pad(bg, ((0, A.shape[0] - bg.shape[0]), (0, A.shape[1] - bg.shape[1])), mode='edge')
    drop = bg - A; near_cb = ndimage.maximum_filter(F['CB'], int(round(10 / G.dy)) * 2 + 1) >= 0.3
    M = (drop >= 150) & np.isfinite(SL) & (P >= 0.5) & near_cb & ST['land_it']; L, n = ndimage.label(M, structure=np.ones((3, 3))); out = []
    cores = cb_cores(G, F['CB'], P)
    for kk in range(1, n + 1):
        m = L == kk
        if m.sum() < 3: continue
        i, j = np.unravel_index(np.argmax(np.where(m, drop, -1)), m.shape); lo, la = G.ll(i, j); sl = float(A[i, j])
        c = min(cores, key=lambda c: np.hypot((c[0] - lo) * 0.74, c[1] - la)) if cores else None
        if c is not None and np.hypot((c[0] - lo) * 0.74, c[1] - la) * 111 > 30: c = None
        slr, bgr = int(round(sl / 50) * 50), int(round(float(bg[i, j]) / 50) * 50)      # the drop is the difference of the two rounded heights that are shown, so the numbers add up
        if bgr - slr < 150: continue
        out.append(dict(lon=round(lo, 3), lat=round(la, 3), sl=slr, gl=int(round(max(0, sl - 450) / 50) * 50), drop=bgr - slr, bg=bgr,
                        h=int(round(float(ST['H'][i, j]))), mm=round(float(P[i, j]), 1), name=comune(lo, la), core=[c[0], c[1]] if c is not None else None))
    return sorted(out, key=lambda q: -q['drop'])[:most]
def match_nt(prev, cur, nid):
    used = set()
    for q in cur:
        b = min((p for p in prev if p['id'] not in used), key=lambda p: np.hypot((p['lon'] - q['lon']) * 0.74, p['lat'] - q['lat']), default=None)
        if b is not None and np.hypot((b['lon'] - q['lon']) * 0.74, b['lat'] - q['lat']) * 111 <= 25: q['id'] = b['id']; used.add(b['id'])
        else: q['id'] = nid; nid += 1
    return nid
def level_diag(G, HR, ST):
    """what the level fields look like, for the log of a real run: missing values, how the snow limit sits under the freezing level, where it drops"""
    for h in sorted(HR)[::12]:
        F = HR[h]; raw = F.get('SL'); SL, FL = clean_level(raw), clean_level(F.get('FL'))
        if raw is None or FL is None: log(f'  livelli +{h}: SNOWLMT o HZEROCL assenti'); continue
        wet = np.nan_to_num(F['P']) >= 0.3; d = (FL - SL)[np.isfinite(SL) & np.isfinite(FL)]; dw = (FL - SL)[np.isfinite(SL) & np.isfinite(FL) & wet]; rr = np.array(raw, np.float32)
        log(f'  livelli +{h}: SNOWLMT valido {np.isfinite(SL).mean() * 100:.0f}% (grezzo min {np.nanmin(rr):.0f} max {np.nanmax(rr):.0f}, NaN {np.isnan(rr).mean() * 100:.0f}%) · zero - neve: mediana {np.median(d) if d.size else float("nan"):.0f} m'
            + (f', dove precipita {np.median(dw):.0f} m (10-90%: {np.percentile(dw, 10):.0f}-{np.percentile(dw, 90):.0f})' if dw.size > 20 else '') + f' · zero termico mediana {np.nanmedian(FL):.0f} m')

# ---------------- output
def write(run, G, HR, ST, towns, out_dir):
    """HR = {hour: dict(CLl, CLm, CLh, R, S, CB, P, U, V, WL)}; writes the pictures and the index into a new folder, swapped in only when good"""
    from PIL import Image
    new = out_dir.rstrip('/') + '.new'; shutil.rmtree(new, ignore_errors=True); os.makedirs(new); frames, prev, nid, size = [], [], 1, 0; PTS = fixed_points(G, ST); pnt, ntid = [], 1
    try: level_diag(G, HR, ST)
    except Exception as e: log('diagnostica dei livelli non fatta', repr(e)[:120])
    c8 = lambda a: np.clip(np.round(np.nan_to_num(a) * 2.5), 0, 250).astype(np.uint8)
    cs = max(1, int(round(0.5 / (G.lon[1] - G.lon[0])))); rs = max(1, int(round(0.4 / (G.lat[1] - G.lat[0]))))            # wind every 0.5 x 0.4 degrees
    for h in sorted(HR):
        F = HR[h]; valid = run + dt.timedelta(hours=h); name = valid.strftime('%Y%m%d%H')
        if any(F.get(k) is None for k in ('P', 'U', 'V')): continue
        c = np.stack([c8(F['CLl']), c8(F['CLm']), c8(F['CLh'])], -1) if F.get('CLl') is not None else None
        p = np.stack([enc(F['R']), enc(F['S']), np.clip(np.round(F['CB'] * 250), 0, 250).astype(np.uint8)], -1)
        if c is not None: Image.fromarray(c[::-1], 'RGB').save(os.path.join(new, f'c_{name}.png'), optimize=True); size += os.path.getsize(os.path.join(new, f'c_{name}.png'))
        Image.fromarray(p[::-1], 'RGB').save(os.path.join(new, f'p_{name}.png'), optimize=True); size += os.path.getsize(os.path.join(new, f'p_{name}.png'))
        try: bands, info = hour_bands(G, F, ST); nid = match(prev, bands, nid); prev = bands
        except Exception as e: log('bande non calcolate a', h, repr(e)[:160]); bands, info = [], {}
        us = ndimage.gaussian_filter(np.nan_to_num(F['U']), 6); vs = ndimage.gaussian_filter(np.nan_to_num(F['V']), 6)
        fr = dict(t=int(valid.replace(tzinfo=dt.timezone.utc).timestamp() * 1000), f=name, cl=c is not None, flow=info, bands=bands, cores=cb_cores(G, F['CB'], np.nan_to_num(F['P'])),
                  u=np.round(us[::rs, ::cs][::-1]).astype(int).ravel().tolist(), v=np.round(vs[::rs, ::cs][::-1]).astype(int).ravel().tolist(),
                  mxp=round(float(np.nanmax(F['P'])), 1))
        if towns: fr['tw'] = [[None if F.get(k) is None or not np.isfinite(F[k][ti, tj]) else int(round(float(F[k][ti, tj]) / 50) * 50) for k in ('SL', 'FL')] + [round(float(np.nan_to_num(F['P'][ti, tj])), 1), round(float(np.nan_to_num(F['S'][ti, tj])), 1)] for _, _, _, ti, tj in towns]
        try:
            fr['lv'] = point_levels(G, F, PTS); nt = notable(G, F, ST); ntid = match_nt(pnt, nt, ntid); pnt = nt; fr['nt'] = nt
            if nt: log(f'  +{h} cali locali della quota neve:', ' · '.join(f"{q['name']} {q['sl']} m (-{q['drop']} m rispetto a {q['bg']} m, {q['mm']} mm/h, suolo {q['h']} m{'' if q['core'] else ', senza nucleo vicino'})" for q in nt))
        except Exception as e: log('livelli dei punti non calcolati a', h, repr(e)[:160])
        frames.append(fr)
    if len(frames) < MIN_HOURS: log(f'solo {len(frames)} ore leggibili: lascio i dati di prima'); shutil.rmtree(new, ignore_errors=True); return False
    I = {'v': 1, 'model': 'ICON-2I', 'res': '2,2 km', 'run': run.strftime('%Y-%m-%dT%HZ'), 'credit': CREDIT,
         'box': [round(float(G.lon[0]), 5), round(float(G.lat[-1]), 5), round(float(G.lon[-1]), 5), round(float(G.lat[0]), 5)],       # centres of the corner cells: west, north, east, south
         'step': [round(float(G.lon[1] - G.lon[0]), 6), round(float(G.lat[1] - G.lat[0]), 6)], 'size': [G.nx, G.ny], 'rmax': RMAX, 'dry': DRY,
         'enc': 'c_: R, G, B = low, middle, high cloud, 0-250 = 0-100 %. p_: R rain, G snow and graupel (mm/h; 0 dry, 1..254 = round(1 + 253*log1p(v)/log1p(rmax))), B cumulonimbus score 0-250 (core >= 125). North at the top; file = UTC hour at which the hour ends',
         'cb': CB_TEXT, 'levels': 'band strength from the 90th percentile of the hourly precipitation along the axis: 1 < 1 mm/h, 2 1-4, 3 4-10, 4 >= 10', 'land': 'top of the rise inland (h m, km from the coast); w = strongest ascent on the way (m/s) at wkm km', 'wind': {'nx': len(G.lon[::cs]), 'ny': len(G.lat[::rs]), 'x0': round(float(G.lon[0]), 4), 'y1': round(float(G.lat[::rs][-1]), 4), 'dx': round(float(cs * (G.lon[1] - G.lon[0])), 4), 'dy': round(float(rs * (G.lat[1] - G.lat[0])), 4), 'what': 'mean 925-850 hPa wind, m/s, rows from the north'},
         'pts': [[n, lo, la, hh, r] for n, lo, la, hh, r, _, _ in PTS], 'lv': 'per hour and fixed point: snow limit m (model SNOWLMT, wet-bulb +1.3 degC), graupel level m (snow limit - 450 m), freezing level m (HZEROCL), precipitation within 6 km (1/0), graupel at the ground within 10 km (1/0); null = the model gives no value', 'nt': 'per hour: local drops of the snow limit in the showers (sl, gl, drop against the surroundings bg, nearest comune, core = nearest cumulonimbus core)',
         'towns': [[n, lo, la] for n, lo, la, _, _ in towns], 'tw': 'per hour and town: snow level m, freezing level m, precipitation mm/h, snow mm/h', 'gates': GATES, 'hours': frames, 'bytes': size}
    json.dump(I, open(os.path.join(new, 'index.json'), 'w'), separators=(',', ':'), ensure_ascii=False)
    shutil.rmtree(out_dir, ignore_errors=True); os.replace(new, out_dir)
    nb = [sum(1 for b in f['bands'] if b['k'] == 'band') for f in frames]
    log(f'corsa {run:%Y-%m-%d %H}Z: {len(frames)} ore, griglia {G.nx}x{G.ny}, immagini {size / 1e6:.1f} MB, indice {os.path.getsize(os.path.join(out_dir, "index.json")) / 1e3:.0f} kB, ore con bande {sum(1 for x in nb if x)}, massimo {max(nb)} bande'); return True
def town_list(G):
    """the towns of the present ASE map (data/premium.json), with their cell"""
    try: T = json.load(open(os.path.join(HERE, '..', 'data', 'premium.json')))['maps']['ase']['towns']
    except Exception: return []
    out = []
    for t in T:
        i, j = G.ij(t[1], t[2])
        if 0 <= i <= G.ny - 1 and 0 <= j <= G.nx - 1: out.append((t[0], t[1], t[2], int(round(i)), int(round(j))))
    return out
def assemble(G, D, run):
    """D = {name: {hour: field}} on the grid -> the fields of every hour. Precipitation: hourly differences of the totals; rain = total - snow - graupel"""
    sys.path.insert(0, HERE); from rain_grid import hourly
    tot = hourly(D['TOT_PREC']); sn = hourly({h: np.nan_to_num(D['SNOW_GSP'].get(h, 0)) + np.nan_to_num(D.get('SNOW_CON', {}).get(h, 0)) for h in D['SNOW_GSP']}) if D.get('SNOW_GSP') else {}
    gr = hourly(D['GRAU_GSP']) if D.get('GRAU_GSP') else {}; HR = {}
    g = lambda n, h: D[n].get(h) if D.get(n) else None
    for h in sorted(tot):
        P = np.nan_to_num(tot[h]); S = np.minimum(np.nan_to_num(sn.get(h, 0)) + np.nan_to_num(gr.get(h, 0)), P) if (h in sn or h in gr) else np.zeros_like(P); GR = np.nan_to_num(gr[h]) if h in gr else None
        u = [g(n, h) for n in ('U925', 'U850')]; v = [g(n, h) for n in ('V925', 'V850')]; U = np.nanmean([x for x in u if x is not None], 0) if any(x is not None for x in u) else None; V = np.nanmean([x for x in v if x is not None], 0) if any(x is not None for x in v) else None
        wl = [x for x in (g('W925', h), g('W850', h)) if x is not None]; WL = np.minimum.reduce(wl) if wl else None
        CB = cb_score(P, GR, g('LPI', h), g('W700', h), g('W500', h), g('CAPE_ML', h), g('CLCL', h), g('CLCM', h))
        HR[h] = dict(P=P, R=P - S, S=S, GR=GR, CB=CB, U=U, V=V, WL=WL, CL=g('CLCL', h), CLl=g('CLCL', h), CLm=g('CLCM', h), CLh=g('CLCH', h), SL=g('SNOWLMT', h), FL=g('HZEROCL', h))
    return HR

# ---------------- MeteoHub
def meteohub(out_dir):
    sys.argv = [sys.argv[0], '/tmp/asehd_unused']; sys.path.insert(0, HERE)
    import mvdeep as MVD, eccodes
    I2 = MVD.I2; NWP = MVD.NWP
    def files(run, var): return re.findall(r'href="([^"]+\.grib2?)"', I2.get(f'{NWP}{DS}/{run}/{var}/').decode('utf8', 'replace'))
    def level_of(p):
        with open(p, 'rb') as fh:
            g = eccodes.codes_grib_new_from_file(fh)
            try: return int(eccodes.codes_get(g, 'level'))
            finally: eccodes.codes_release(g)
    grid = {}
    def crop(lat, lon, F):
        """onto the ASE box: index crop of a regular grid (north-south put in ascending order), nearest cell for a rotated one"""
        if lat.ndim == 2:
            from rain_grid import regular
            la, lo, o = regular(lat, lon, {'x': F}, BOX, 0.02); return la, lo, o['x']
        if lat[0] > lat[-1]: lat = lat[::-1]; F = {h: a[::-1] for h, a in F.items()}
        i0, i1 = np.searchsorted(lat, BOX[2]), np.searchsorted(lat, BOX[3], side='right'); j0, j1 = np.searchsorted(lon, BOX[0]), np.searchsorted(lon, BOX[1], side='right')
        return lat[i0:i1], lon[j0:j1], {h: np.where(a[i0:i1, j0:j1] > 9000, np.nan, a[i0:i1, j0:j1]).astype(np.float32) if acc_ else a[i0:i1, j0:j1].astype(np.float32) for h, a in F.items()}
    def one(run, var, acc=False, levels=None):
        """{level or None: {hour: field on the box}}: the files of a variable one at a time, deleted after decoding"""
        nonlocal acc_; acc_ = acc; out = {}
        fl = files(run, var)
        if levels:      # one file per level: the level is in the name when it is, otherwise in the first message
            tagged = {L: [f for f in fl if re.search(rf'(?<!\d)0*{L}(?!\d)', f.replace(run, ''))] for L in levels}
            fl = sorted({f for L in levels for f in tagged[L]}) if all(len(tagged[L]) == 1 for L in levels) else fl
        for f in fl:
            p = f'/tmp/asehd_{var}.grib'; open(p, 'wb').write(I2.get(f'{NWP}{DS}/{run}/{var}/{f}'))
            try:
                lev = level_of(p) if levels else None
                if levels and lev not in levels: continue
                lat, lon, F = MVD.read_acc(p) if acc else MVD.read_inst(p, set(range(0, HOURS + 1)))
                la, lo, F = crop(lat, lon, F)
                if 'lat' not in grid: grid['lat'], grid['lon'] = la, lo; log('griglia sul riquadro', len(lo), 'x', len(la))
                if F and next(iter(F.values())).shape == (len(grid['lat']), len(grid['lon'])): out[lev] = F
                else: log(var, 'su una griglia diversa: non usato')
            finally: os.remove(p)
        return out
    acc_ = False
    old = None
    try: old = json.load(open(os.path.join(out_dir, 'index.json'))).get('run')
    except Exception: pass
    for r in reversed(MVD.runs_of(DS)[-3:]):
        run = dt.datetime.strptime(r, '%Y%m%d%H')
        if old == run.strftime('%Y-%m-%dT%HZ') and not os.environ.get('FORCE'): log('già aggiornata alla corsa', r); return
        try:
            D = {}; D['TOT_PREC'] = one(r, 'TOT_PREC', acc=True)[None]
            if max(D['TOT_PREC']) < HOURS: log('corsa', r, 'non ancora completa (ultimo passo', max(D['TOT_PREC']), ')'); continue
            def opt(name, var, **k):
                try:
                    o = one(r, var, **k)
                    if k.get('levels'):
                        for L, F in o.items(): D[f'{name}{L}'] = F
                    elif None in o: D[name] = o[None]
                    log('  letto', var, sorted(o) if k.get('levels') else len(o.get(None, {})))
                except Exception as e: log('  ', var, 'non letto:', repr(e)[:120])
            for v in ('SNOW_GSP', 'SNOW_CON', 'GRAU_GSP'): opt(v, v, acc=True)
            for v in ('CLCL', 'CLCM', 'CLCH', 'LPI', 'CAPE_ML', 'SNOWLMT', 'HZEROCL', 'HSURF', 'FR_LAND'): opt(v, v)
            opt('U', 'U', levels=(925, 850)); opt('V', 'V', levels=(925, 850)); opt('W', 'OMEGA', levels=(925, 850, 700, 500))
            if 'U925' not in D and 'U850' not in D: log('corsa', r, 'senza vento a 925-850 hPa: niente bande, lascio i dati di prima'); continue
            G = Grid(grid['lat'], grid['lon']); first = lambda n: next(iter(D[n].values())) if D.get(n) else None
            if first('HSURF') is None: log('corsa', r, 'senza rilievo del modello (HSURF)'); continue
            ST = static_masks(G, first('HSURF'), first('FR_LAND'))
            if write(run, G, assemble(G, D, run), ST, town_list(G), out_dir): return
        except SystemExit as e: log(str(e)); return
        except Exception as e: log('corsa', r, 'non leggibile:', repr(e)[:200])
    log('nessuna corsa nuova: restano i dati di prima')

# ---------------- synthetic test: bands with known axes, a known ridge, a cumulonimbus inside a band
def synthetic(out_dir, check=True):
    lat = np.arange(BOX[2], BOX[3] + 1e-9, 0.02); lon = np.arange(BOX[0], BOX[1] + 1e-9, 0.025); G = Grid(lat, lon); LO, LA = np.meshgrid(lon, lat)
    land_it = LA < 55.5 - 0.83 * LO - 0.25 * np.sin((LO - 12) * 2.2); balk = LA > 58.6 - 0.83 * LO; FR = (land_it | balk).astype(np.float32)     # two straight coasts about 250 km apart
    # a ridge parallel to the coast, 45 km inland (the "Murge"), 500 m high, and a higher crest 110 km inland
    dcoast = ((55.5 - 0.83 * LO) - LA) * 111 * np.cos(np.radians(39.7)); H = np.where(land_it, 40 + 460 * np.exp(-((dcoast - 45) / 12) ** 2) + 900 * np.exp(-((dcoast - 110) / 15) ** 2), np.where(balk, 600, 0)).astype(np.float32)
    ST = static_masks(G, H, FR); run = dt.datetime.now(dt.timezone.utc).replace(minute=0, second=0, microsecond=0) - dt.timedelta(hours=3); run = run.replace(tzinfo=None)
    wd = np.radians(20.0); u0, v0 = -12 * np.sin(wd), -12 * np.cos(wd)        # wind from 20 degrees (NNE), 12 m/s
    def band(lo0, la0, t, wid=7.0, amp=4.0, start=40, stop=330):
        """a band that starts at (lo0, la0) and runs down the wind, drifting 1.2 km east every hour; returns the field and the true axis function"""
        x = (LO - lo0) * 111.2 * np.cos(np.radians(la0)) - 1.2 * t; y = (LA - la0) * 111.2; s = (x * u0 + y * v0) / 12; n = (-x * v0 + y * u0) / 12
        return amp * np.exp(-(n / wid) ** 2) * ((s > start) & (s < stop)) * (0.6 + 0.4 * np.sin(s / 9) ** 2), (s, n)
    HR, truth = {}, {}
    for h in range(1, 31):
        b1, (s1, n1) = band(16.3, 43.35, h); b2, (s2, n2) = band(17.35, 42.9, h, wid=5.0, amp=2.0, stop=260); P = (b1 + b2).astype(np.float32)
        core = 9 * np.exp(-((s1 - 170) ** 2 + (n1 - 3.0) ** 2) / 5.0 ** 2); P = P + core.astype(np.float32)          # a cumulonimbus 3 km off the centre line of band 1
        on = h <= 24                                                                                                   # the last hours: the same flow but no band (corridors), then offshore wind
        if not on: P = np.zeros_like(P)
        U = np.full(P.shape, u0 if h <= 27 else 8.0, np.float32); V = np.full(P.shape, v0 if h <= 27 else 3.0, np.float32)
        GR = (core > 3) * 0.6 * on; LPI = (core > 5) * 2.0 * on; W7 = (core > 3) * -5.0 * on; cold = LA > 41.2
        CB = cb_score(P, GR, LPI, W7, W7, None, None, None)
        # levels: freezing level 1500 m falling to the north, snow limit 320 m under it; undefined (-999) north of 44.3 N; inside the cumulonimbus the snow limit drops by up to 400 m.
        # The band is moved over land for this (the core of the test band is over the sea): a second core is put on the Italian land, over Grottaglie (17.43 E, 40.54 N), from hour 13
        FLv = 1500 - 120 * (LA - 40); SLv = FLv - 320; c2 = np.exp(-(((LO - 17.43) * 84) ** 2 + ((LA - 40.54) * 111) ** 2) / 7.0 ** 2) * (h >= 13) * on
        P = P + (6 * c2).astype(np.float32); CB = np.maximum(CB, cb_score(P, (c2 > 0.4) * 0.6, (c2 > 0.6) * 2.0, (c2 > 0.4) * -5.0, (c2 > 0.4) * -5.0, None, None, None)); GR = GR + (c2 > 0.4) * 0.6
        SLv = SLv - 400 * c2 - 300 * np.clip(core / 9, 0, 1); SLv = np.where(LA > 44.3, -999.0, SLv)
        HR[h] = dict(P=P, R=np.where(cold, 0, P), S=np.where(cold, P, 0), GR=GR, CB=CB, U=U, V=V, WL=(P > 1) * -1.5, CL=np.clip(P * 60, 0, 100), CLl=np.clip(P * 60, 0, 100), CLm=np.clip(P * 30, 0, 100), CLh=np.clip(20 + 0 * P, 0, 100), SL=SLv.astype(np.float32), FL=FLv.astype(np.float32))
        truth[h] = (n1, s1, n2, s2)
    ok = write(run, G, HR, ST, town_list(G), out_dir)
    if not check: return ok
    I = json.load(open(os.path.join(out_dir, 'index.json'))); res = []
    T = lambda c, t: (res.append(bool(c)), print(('OK   ' if c else 'FAIL ') + t))
    T(ok and len(I['hours']) == 30, f'30 ore scritte, indice {os.path.getsize(os.path.join(out_dir, "index.json")) / 1e3:.0f} kB, immagini {I["bytes"] / 1e6:.2f} MB')
    errs, ends, ids = [], [], []
    for k, fr in enumerate(I['hours'][:24]):
        h = k + 1; B = [b for b in fr['bands'] if b['k'] == 'band']; n1, s1, n2, s2 = truth[h]
        if len(B) != 2: errs.append(99); continue
        B.sort(key=lambda b: b['ax'][0][0]); ids.append((B[0]['id'], B[1]['id']))
        for b, nn in ((B[0], n1), (B[1], n2)):
            ii, jj = np.array([G.ij(lo, la) for lo, la in b['ax']]).T; d = np.abs(G.at(nn, ii, jj)); errs.append(float(np.nanmax(d[2:-2])))
            if b.get('land'): i, j = G.ij(b['land']['lon'], b['land']['lat']); ends.append((float(G.at(dcoast, i, j)), b['land']['h'], b['land']['w']))
    T(max(errs) <= 4.5, f'asse delle bande entro {max(errs):.1f} km dal vero (1-2 celle da 2,2 km) in tutte le 24 ore con bande')
    T(len(set(ids)) == 1, f'le due bande tengono lo stesso numero in tutte le ore: {sorted(set(ids))}')
    # the cumulonimbus: the axis of band 1 bends towards it (3 km off centre) and a core is listed there
    fr = I['hours'][11]; b = sorted([b for b in fr['bands'] if b['k'] == 'band'], key=lambda b: b['ax'][0][0])[0]; n1, s1, _, _ = truth[12]
    ii, jj = np.array([G.ij(lo, la) for lo, la in b['ax']]).T; sv, nv = G.at(s1, ii, jj), G.at(n1, ii, jj); k = int(np.argmin(np.abs(sv - 170)))
    T(nv[k] > 1.0 and b['cb'], f'la linea entra nel cumulonembo: a 170 km lungo la banda passa a {nv[k]:+.1f} km dal centro della banda, verso il nucleo (che è a +3,0 km)')
    cc = [(c, float(G.at(s1, *G.ij(c[0], c[1]))), float(G.at(n1, *G.ij(c[0], c[1])))) for c in fr['cores']]
    T(len(cc) == 1 and abs(cc[0][1] - 170) < 4 and abs(cc[0][2] - 3) < 3, f'un solo nucleo di cumulonembo, a {cc[0][1]:.0f} km lungo la banda e {cc[0][2]:+.1f} km di lato (vero: 170 e +3)' if cc else 'nessun nucleo')
    T(ends and all(abs(d - 45) <= 5 for d, _, _ in ends) and min(h for _, h, _ in ends) >= 440, f'il segno è in cima alla salita del primo rilievo: a {min(d for d, _, _ in ends):.0f}-{max(d for d, _, _ in ends):.0f} km dalla costa (cresta vera a 45 km, 500 m), quota {min(h for _, h, _ in ends)}-{max(h for _, h, _ in ends)} m; ascesa più forte sul versante {min(w for _, _, w in ends):.2f}-{max(w for _, _, w in ends):.2f} m/s; mai sulla cresta più alta a 110 km')
    co = [b for b in I['hours'][25]['bands']]
    T(co and all(b['k'] == 'corr' for b in co) and all(b.get('land') for b in co), f'vento giusto ma nessuna banda: {len(co)} corridoi possibili ({", ".join(b["gate"] for b in co)}), nessuna banda')
    T(not I['hours'][29]['bands'] and I['hours'][29]['flow']['sea'] is False, f'vento da terra (da {I["hours"][29]["flow"]["dir"]}°): niente bande e niente corridoi')
    # fixed points and levels
    PT = I['pts']; lv = I['hours'][14]['lv']; ix = {p[0]: k for k, p in enumerate(PT)}
    T(40 <= len(PT) <= 64 and all(len(f['lv']) == len(PT) for f in I['hours']) and all(n in ix for n in ('Bari', 'Altamura', 'Santeramo in Colle', 'Grottaglie', 'Potenza', 'Foggia')), f'{len(PT)} punti fissi, gli stessi a ogni ora, con Bari, Altamura, Santeramo, Grottaglie, Potenza, Foggia')
    dmin = min(np.hypot((a[1] - b[1]) * 0.74, a[2] - b[2]) * 111 for k, a in enumerate(PT) for b in PT[k + 1:]); T(dmin >= 6, f'punti distanti almeno {dmin:.0f} km tra loro (le città vicine restano tutte)')
    b_ = lv[ix['Crotone']]; la_b = PT[ix['Crotone']][2]; fl_t = 1500 - 120 * (la_b - 40); T(abs(b_[2] - fl_t) <= 30 and abs(b_[0] - (fl_t - 320)) <= 30 and abs(b_[1] - (fl_t - 770)) <= 30 and b_[3] == 0, f'Crotone: neve {b_[0]}, neve tonda {b_[1]}, zero {b_[2]} m (veri {fl_t - 320:.0f}, {fl_t - 770:.0f}, {fl_t:.0f}); senza precipitazione: segnato come "se precipitasse"')
    nn = [k for k, p in enumerate(PT) if p[2] > 44.38]; T(nn and all(lv[k][0] is None and lv[k][1] is None and lv[k][2] is not None for k in nn), f'dove il modello non dà la quota neve (codice -999): {len(nn)} punti con "–" per neve e neve tonda e lo zero termico presente')
    a_ = lv[ix['Grottaglie']]; fa = 1500 - 120 * (PT[ix['Grottaglie']][2] - 40); T(a_[3] == 1 and a_[4] == 1 and a_[0] < fa - 320 - 100 and a_[1] == a_[0] - 450, f'Grottaglie, sotto il cumulonembo: precipita, neve tonda vista dal modello, quota neve {a_[0]} m e neve tonda {a_[1]} m (dintorni {fa - 320:.0f} m)')
    near = lambda f: [q for q in f['nt'] if abs(q['lon'] - 17.43) < 0.08 and abs(q['lat'] - 40.54) < 0.06]; nt = near(I['hours'][14]); T(len(nt) == 1 and len(I['hours'][14]['nt']) <= 6 and abs(nt[0]['lon'] - 17.43) < 0.06 and abs(nt[0]['lat'] - 40.54) < 0.05 and 330 <= nt[0]['drop'] <= 420 and nt[0]['core'] is not None, f"punto notevole: {nt[0]['name']} · neve fino a {nt[0]['sl']} m, −{nt[0]['drop']} m rispetto a {nt[0]['bg']} m, legato al nucleo (vero: calo di 400 m sopra Grottaglie)" if nt else 'nessun punto notevole')
    ids = {near(f)[0]['id'] for f in I['hours'][12:24] if near(f)}; T(len(ids) == 1 and all(near(f) for f in I['hours'][12:24]) and not near(I['hours'][5]) and not I['hours'][25]['nt'], f'stesso numero in tutte le ore in cui c\'è ({sorted(ids)}); nessun punto notevole prima del nucleo né senza precipitazione')
    print('TUTTO BENE' if all(res) else 'QUALCOSA NON VA'); return all(res)

if __name__ == '__main__':
    if TEST: sys.exit(0 if synthetic(OUT) else 1)
    meteohub(OUT)

"""Rain of the 2 km models for the next two hours, for the maps on a radar base (tools/radar.py, radar_dach.py, radar_hd.py, adx.py), and the way it is joined to the radar carried forward.
  ICON-D2 (Deutscher Wetterdienst, CC BY 4.0): every 15 minutes, new run every 3 hours, 43.2-58 N        ICON-2I-RUC, else ICON-2I (ItaliaMeteo-ARPAE, CC BY 4.0): every hour, 33.7-48.9 N
Until 31 December 2026 a coarse rain (3-hour consensus, smoothed) was mixed point by point with the radar: pale wide patches beside the fine cells of the radar, two textures in one picture. Now the radar carried
forward stays the base; the model says where it grows or dies and, as the minutes go by, moves it a little towards its own cells (2 km), where the two agree on what is there now; the strengths stay those of the radar (see join).
Tried on 31 Dec 2026 on OPERA, 6 starts in 24 hours, 43.5-53 N 4-21 E, skill (FSS, 5 km, 0.2 mm/h) after 30, 60, 90, 120 minutes: radar alone .838 .738 .671 .617, the way before .824 .715 .677 .635, this .839 .748 .697 .656.
  python tools/nowfine.py make FILE.npz      writes the fields around now (kept until a newer run is out)"""
import os, sys, re, json, time, datetime as dt, urllib.request
import numpy as np
from scipy import ndimage
UTC = dt.timezone.utc; ST = .02; BOX = (-3.9, 21.98, 33.72, 57.8); LON = np.arange(BOX[0], BOX[1], ST); LAT = np.arange(BOX[2], BOX[3], ST)      # south first
log = lambda *a: print('[pioggia 2 km]', *a, flush=True)
def get(u, t=90, tries=2):
    for k in range(tries):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Foreclime/1.0 (github.com/massimilianovitulli/stagionale)'}), timeout=t).read()
        except urllib.error.HTTPError as e:
            if e.code in (403, 404): return None
        except Exception: pass
        time.sleep(2)
    return None
def step(ec, g):
    try: return ec.codes_get(g, 'endStep', ktype=int)
    except Exception: return -1      # quarters of an hour have no whole step: the name of the file says the time
def place(ec, g):
    try: return ec.codes_get_array(g, 'latitudes'), ec.codes_get_array(g, 'longitudes')
    except Exception: return None      # ICON-D2 gives the places in two files apart
def msgs(raw):
    import eccodes
    p = f'/tmp/nf_{os.getpid()}.grb'; open(p, 'wb').write(raw); o = []
    with open(p, 'rb') as fh:
        while True:
            g = eccodes.codes_grib_new_from_file(fh)
            if g is None: break
            eccodes.codes_set(g, 'missingValue', 1e20); v = eccodes.codes_get_values(g).astype(np.float32); v[v > 1e19] = np.nan
            o.append((step(eccodes, g), v, place(eccodes, g) if not o else None)); eccodes.codes_release(g)
    os.remove(p); return o
_IX = {}
def on(k, la, lo, v, lim=.0006):
    """values of the triangles of a model on our grid"""
    if k not in _IX:
        from scipy.spatial import cKDTree
        xyz = lambda a, o: np.c_[np.cos(np.radians(a)) * np.cos(np.radians(o)), np.cos(np.radians(a)) * np.sin(np.radians(o)), np.sin(np.radians(a))]; lo = np.where(lo > 180, lo - 360, lo); GO, GA = np.meshgrid(LON, LAT); d, ix = cKDTree(xyz(la.ravel(), lo.ravel())).query(xyz(GA.ravel(), GO.ravel()), workers=-1); _IX[k] = ix, d < lim
    ix, ok = _IX[k]; o = v.ravel()[ix]; o[~ok] = np.nan; return o.reshape(LAT.size, LON.size)
D2 = 'https://opendata.dwd.de/weather/nwp/v1/m/icon-d2/p/'; NWP = 'https://meteohub.agenziaitaliameteo.it/nwp/'
def dach(now, h0, h1):
    """[(end of the quarter, mm/h)] from the newest run of ICON-D2 that reaches h1"""
    U = lambda k, r, m: f'{D2}{k}/r/{r:%Y-%m-%dT%H}%3A00/s/PT{m // 60:03d}H{m % 60:02d}M.grib2'; r = now.replace(hour=now.hour // 3 * 3, minute=0, second=0, microsecond=0)
    for _ in range(4):
        m0, m1 = (max(0, int((t - r).total_seconds() // 900) * 15) for t in (h0, h1))
        if now - r > dt.timedelta(minutes=50) and get(U('TOT_PREC', r, m1), 60, 1): break
        r -= dt.timedelta(hours=3)
    else: return None
    if 'd2' not in _IX: la, lo = (msgs(get(U(k, r, 0)))[-1][1] for k in ('CLAT', 'CLON'))
    else: la = lo = None
    out, p = [], None
    from concurrent.futures import ThreadPoolExecutor
    M = list(range(m0, m1 + 1, 15))
    with ThreadPoolExecutor(6) as ex: R = list(ex.map(lambda m: get(U('TOT_PREC', r, m)), M))
    for m, raw in zip(M, R):
        if not raw: p = None; continue
        # some files hold the 15 minutes before too: the last message is the time of the name
        v = on('d2', la, lo, msgs(raw)[-1][1])
        if p is not None: out.append((r + dt.timedelta(minutes=m), np.clip(v - p, 0, None) * 4))
        p = v
    log('ICON-D2', r, len(out), 'quarti d\'ora'); return out
def italy(now, h0, h1):
    """[(end of the hour, mm/h)] from the newest run of the RUC, or of ICON-2I"""
    for ds, ln in (('ICON_2I_RUC', 24), ('ICON-2I_SURFACE_PRESSURE_LEVELS', 72)):
        for r in sorted(re.findall(r'href="(\d{10})/"', (get(NWP + ds + '/') or b'').decode('utf8', 'replace')), reverse=True)[:4]:
            R = dt.datetime.strptime(r, '%Y%m%d%H').replace(tzinfo=UTC)
            if R > now or h1 - R > dt.timedelta(hours=ln): continue
            u = f'{NWP}{ds}/{r}/TOT_PREC/'; f = re.findall(r'href="([^"]+\.grib2?)"', (get(u) or b'').decode('utf8', 'replace')); raw = get(u + f[0], 400) if f else None
            if not raw: continue
            G = msgs(raw); la, lo = G[0][2]; H = {h: v for h, v, _ in G}; out = []
            for h in sorted(H):
                e = R + dt.timedelta(hours=h)
                if h and h - 1 in H and h0 < e <= h1 + dt.timedelta(hours=1): out.append((e, on('2i', la, lo, np.clip(H[h] - H[h - 1], 0, None))))
            if out: log(ds, r, len(out), 'ore'); return out
    return None
def make(p, now=None, back=1, ahead=4):
    """writes p: t = middle of every quarter of an hour (s), r = mm/h x 20 (uint16; 65535 = no model there)"""
    now = now or dt.datetime.now(UTC); q0 = now.replace(minute=0, second=0, microsecond=0) - dt.timedelta(hours=back); q1 = q0 + dt.timedelta(hours=back + ahead); A = I = None
    try: A = dach(now, q0, q1)
    except Exception as e: log('ICON-D2 non letto', repr(e)[:120])
    try: I = italy(now, q0, q1)
    except Exception as e: log('RUC non letto', repr(e)[:120])
    if not A and not I: return False
    A = {t: v for t, v in A or []}; I = I or []; w = np.clip((LAT - 43.7) / .8, 0, 1)[:, None].astype(np.float32); T, R = [], []; t = q0 + dt.timedelta(minutes=15)
    while t <= q1:
        a = A.get(t); m = t - dt.timedelta(minutes=7.5); i = None
        if I:      # the hours are means: between the middle of one and of the next, the one nearer counts more, without mixing two shapes (the nearer hour)
            e, i = min(I, key=lambda x: abs((x[0] - dt.timedelta(minutes=30) - m).total_seconds())); i = i if abs((e - dt.timedelta(minutes=30) - m).total_seconds()) < 3700 else None
        if a is None and i is None: t += dt.timedelta(minutes=15); continue
        if a is None: v = i
        elif i is None: v = a
        else: v = np.where(np.isfinite(a) & np.isfinite(i), w * np.nan_to_num(a) + (1 - w) * np.nan_to_num(i), np.where(np.isfinite(a), a, i))
        T.append(m.timestamp()); R.append(np.where(np.isfinite(v), np.minimum(np.round(np.nan_to_num(v) * 20), 60000), 65535).astype(np.uint16)); t += dt.timedelta(minutes=15)
    np.savez_compressed(p + '.tmp.npz', t=np.array(T), r=np.stack(R), made=time.time()); os.replace(p + '.tmp.npz', p); log('scritti', len(T), 'istanti', round(os.path.getsize(p) / 1e6, 1), 'MB'); return True
class Fine:
    """the fields on the grid of a map (lon, lat of columns and rows)"""
    def __init__(s, p, lon, lat, old=3 * 3600):
        z = np.load(p); s.t = z['t']; s.r = z['r']; s.C = {}; assert time.time() - float(z['made']) < old, 'campi vecchi'; j, i = (np.asarray(lon) - BOX[0]) / ST, (np.asarray(lat) - BOX[2]) / ST; s.ix = np.meshgrid(i, j, indexing='ij', copy=False)
        s.any = bool(((np.asarray(lon) > BOX[0]) & (np.asarray(lon) < BOX[1])).any() and ((np.asarray(lat) > BOX[2]) & (np.asarray(lat) < BOX[3])).any())
    def at(s, sec):
        """(mm/h, where the model is) at a time; None out of the hours"""
        k = int(np.abs(s.t - sec).argmin())
        if not s.any or abs(s.t[k] - sec) > 1000: return None
        if k not in s.C:
            if len(s.C) > 3: s.C.pop(next(iter(s.C)))
            q = s.r[k]; ok = (q != 65535).astype(np.float32); v = ndimage.map_coordinates(np.where(ok, q / 20, 0).astype(np.float32), s.ix, order=1, mode='constant', cval=0); m = ndimage.map_coordinates(ok, s.ix, order=1, mode='constant', cval=0); s.C[k] = np.where(m > .5, v / np.maximum(m, .5), 0).astype(np.float32), (m > .98)
        return s.C[k]
def box(x, n): return ndimage.uniform_filter(x.astype(np.float32), n)
def agree(O, M, px):
    """0-1: how much radar and model say the same now, in the 50 km around (share of the area with rain)"""
    n = max(3, int(50 / px)); a, b = box(O > .15, n), box(M > .15, n); return 1 - np.abs(a - b) / (a + b + .03)
def _soft(x, s):
    """a wide blur, on a grid four times coarser"""
    import cv2
    k = 4 if s >= 6 else 1; h, w = x.shape; y = cv2.resize(x, (w // k, h // k), interpolation=cv2.INTER_AREA) if k > 1 else x; y = cv2.GaussianBlur(y, (0, 0), s / k); return cv2.resize(y, (w, h), interpolation=cv2.INTER_LINEAR) if k > 1 else y
def join(F, M, Mc, A, lead, px):
    """F radar carried forward, M model at that time, Mc model of now carried along the same paths, A agreement carried too (0 where there is no model), lead in minutes, px km of a square.
    1. growth and decay on 25 km, as the model sees them   2. a mean of the two, up to half and half after 2 hours where they agree   3. the strengths of the radar given back in the order of that mean: a mean alone
    makes wide pale patches, so the picture would change its grain with the minutes"""
    s = 12 / px; A = np.clip(A, 0, 1).astype(np.float32); F = F * np.clip((_soft(M, s) + .25) / (_soft(Mc, s) + .25), .3, 2.2) ** (.7 * min(1, lead / 45) * A); w = min(1, lead / 120) * .5 * np.clip(A * 1.4, 0, 1)
    B = (1 - w) * F + w * M; k = max(1, F.shape[1] // 700); f, b = np.sort(F[::k, ::k].ravel())[::20], np.sort(B[::k, ::k].ravel())[::20]; return np.where(w > 0, np.interp(B, b, f), F).astype(np.float32)
class Now:
    """what a map needs to go on: R rain now (mm/h), see where the radars see, U V motion (squares a minute, east and south), sec time of R. at(F, y, lead): F carried along the paths y, joined to the model"""
    def __init__(s, p, lon, lat, R, see, U, V, sec, px):
        s.F = None; s.sec, s.px, s.U, s.V = sec, px, U.astype(np.float32), V.astype(np.float32)
        try:
            f = Fine(p, lon, lat); q = f.at(sec)
            if q is None: return
            s.M0, ok = s.near(f, sec); s.A = np.where(ok, agree(np.where(see & ok, R, 0), np.where(see & ok, s.M0, 0), px), 0).astype(np.float32); s.F = f
        except Exception as e: log('non usata:', repr(e)[:100])
    def near(s, f, sec):
        """the model at a time between two quarters of an hour: the nearest picture moved along the motion"""
        import flow
        q = f.at(sec)
        if q is None: return None
        k = int(np.abs(f.t - sec).argmin()); return flow.carry(q[0], s.U, s.V, (sec - f.t[k]) / 60), q[1]
    def at(s, F, y, lead):
        import cv2
        if s.F is None: return F
        q = s.near(s.F, s.sec + lead * 60)
        if q is None: return F
        c = lambda x: cv2.remap(x, y[1].astype(np.float32), y[0].astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0); return join(F, q[0], c(s.M0), c(s.A) * q[1], lead, s.px)
if __name__ == '__main__':
    if sys.argv[1] == 'make': sys.exit(0 if make(sys.argv[2], back=int(sys.argv[3]) if len(sys.argv) > 3 else 1) else 1)

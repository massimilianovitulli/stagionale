"""MV synoptic chart: consensus of the NOAA GEFS (31 members, 0.5°; precipitation 0.25°) and ECMWF ENS (51 members, open data) ensembles, every 6 hours up to 10 days.
For each valid time and area (Europe, North America):
  1. members whose pressure map is far from the rest of the ensemble are dropped (the "spaghetti that go their own way");
  2. if after +96 h the remaining members split into two well separated families, each family is drawn on its own with its weight;
  3. pressure and 850 hPa temperature = weighted mean of the members kept (each ensemble system weighs half);
  4. precipitation = probability-matched mean: placed where the mean puts it, with the intensities of the single members;
     its type (rain, snow, mixed, freezing rain) is the one most members give at that point;
  5. agreement = pressure spread among the members kept, turned into a 0-100 score.
Writes OUT/{eu,it,na}_FFF.png (+ ..._FFFb.png for the second family) and OUT/index.json; published on the branch 'synopmv'.
The official MV member (the physical member closest to the red line of the spaghetti) is also drawn to the end of its own run, up to 16 days,
every 3 hours to +144 h where the system has those steps: OUT/off_{eu,it,med}_FFF{,_zt,_t}.png and the key "off" of index.json (see official_long).
Usage: python tools/synop_mv.py OUTDIR [--test]"""
import os, sys, json, time, datetime as dt, urllib.request, concurrent.futures as cf
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from synop import draw as _draw, draw_polar as _draw_polar, head, AREAS, log as _log
import collections, random
T = collections.defaultdict(float)        # seconds spent in each phase of the run (download, consensus, drawing, ...), logged at the end
NET = collections.Counter()               # requests, retries, HTTP 503/429 and bytes of the downloads
class Gone(Exception): pass               # the file is not there (404...): no point in asking again

# ---------------- drawing in parallel
# The maps of a step do not depend on each other: draw() and draw_polar() here only queue the map for a small pool of forked processes, and jobs_wait() at the
# end of the step waits for them. Everything that depends on the order (the families and their names, the frames, the index) stays in this process.
# MV_DRAW_WORKERS: number of processes (default: the cores of the machine, at most 4); 1 = draw at once in this process, as before.
JOBS = dict(pool=None, pend=[], n=None, used=False)
MAP_MAX = float(os.environ.get('MV_MAP_SEC', 240))      # seconds allowed for one map: past this the drawing process is taken for stuck
def _job(kind, a, k):
    (_draw if kind == 'd' else _draw_polar)(*a, **k)
def _fname(a): return next((x for x in a if isinstance(x, str) and x.endswith('.png')), '?')     # draw() and draw_polar() have the file name in different positions
def _jobs_pool():
    if JOBS['n'] is None:
        JOBS['n'] = max(1, int(os.environ.get('MV_DRAW_WORKERS') or min(4, os.cpu_count() or 1)))
        if JOBS['n'] > 1:
            try:
                import multiprocessing as mp, synop
                synop.dem_eu(); synop.dem_world()        # the relief is read once here, before the fork: the processes share it instead of loading a copy each
                JOBS['pool'] = cf.ProcessPoolExecutor(JOBS['n'], mp_context=mp.get_context('fork')); JOBS['used'] = True; log('disegno in parallelo:', JOBS['n'], 'processi')
            except Exception as e: log('disegno in parallelo non disponibile', repr(e)[:120]); JOBS['n'] = 1
    return JOBS['pool']
def _jobs_kill():
    """stop the drawing processes at once (one of them is stuck, or the run is over): from here on the maps are drawn in this process"""
    pool, JOBS['pool'] = JOBS['pool'], None; JOBS['n'] = 1
    if pool is None: return
    _pool_end(pool, kill=True)
def _pool_end(pool, kill=False):
    """end the processes of a pool and wait for them to be gone (2 s, then killed): a worker left alive keeps the output of the run open, and whoever reads it (a pipe, the log step) never sees the end"""
    P = list((getattr(pool, '_processes', None) or {}).values())
    try: pool.shutdown(wait=False, cancel_futures=True)
    except Exception: pass
    for pr in P:
        try: pr.kill() if kill else pr.terminate()
        except Exception: pass
    for pr in P:
        try:
            pr.join(2)
            if pr.is_alive(): pr.kill(); pr.join(1)
        except Exception: pass
def _children_end():
    """before leaving: no child process of any pool stays behind"""
    try:
        import multiprocessing as mp
        C = mp.active_children()
        for pr in C: pr.terminate()
        for pr in C:
            pr.join(2)
            if pr.is_alive(): pr.kill(); pr.join(1)
    except Exception: pass
def _serial(kind, a, k):
    """one map in this process, with an alarm: a map that cannot be drawn in MAP_MAX seconds is given up, the run goes on"""
    import signal, threading
    guard = threading.current_thread() is threading.main_thread() and hasattr(signal, 'SIGALRM')
    def late(*_): raise TimeoutError(f'oltre {MAP_MAX:.0f} s')
    if guard: old = signal.signal(signal.SIGALRM, late); signal.alarm(int(max(1, MAP_MAX)))
    try: _job(kind, a, k)
    finally:
        if guard: signal.alarm(0); signal.signal(signal.SIGALRM, old)
def _submit(kind, a, k):
    a = (dict(a[0]),) + tuple(a[1:])               # the fields as they are now: the caller may add a field to the same dict for the next map
    pool = _jobs_pool()
    if pool is not None:
        try: JOBS['pend'].append((_fname(a), pool.submit(_job, kind, a, k), kind, a, k)); return
        except Exception as e: log('disegno in parallelo interrotto', repr(e)[:120]); _jobs_kill()
    try: _serial(kind, a, k)
    except Exception as e: log('mappa non disegnata', os.path.basename(_fname(a)), repr(e)[:150])
def draw(*a, **k): _submit('d', a, k)
def draw_polar(*a, **k): _submit('p', a, k)
def jobs_wait():
    """wait for the maps queued so far. One that fails is logged with its file name and does not stop the others. If a process does not answer within
    MAP_MAX seconds per map, or the pool breaks, the processes are killed and the maps still missing are drawn here, one by one (each with its own alarm)"""
    pend, JOBS['pend'] = JOBS['pend'], []; redo = []; broken = False; t_end = time.time() + MAP_MAX
    for fn, fu, kind, a, k in pend:
        if broken: redo.append((fn, kind, a, k)) if not (fu.done() and not fu.cancelled() and fu.exception() is None) else None; continue
        try: fu.result(timeout=max(1.0, t_end - time.time())); t_end = time.time() + MAP_MAX      # the clock restarts at every map that comes back
        except (cf.TimeoutError, cf.process.BrokenProcessPool, cf.CancelledError) as e:
            log('disegno in parallelo fermo o interrotto:', type(e).__name__, '· mappe ridisegnate una alla volta'); broken = True; redo.append((fn, kind, a, k)); _jobs_kill()
        except Exception as e: log('mappa non disegnata', os.path.basename(str(fn)), repr(e)[:150])
    for fn, kind, a, k in redo:
        try: _serial(kind, a, k)
        except Exception as e: log('mappa non disegnata', os.path.basename(str(fn)), repr(e)[:150])
def log(*a): print('[mv]', *a, flush=True)
OUT = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('--') else '/tmp/synopmv'; TEST = '--test' in sys.argv
LAT = np.arange(18, 72.001, 0.25); LON = np.arange(-135, 45.001, 0.25)    # common grid at the ECMWF resolution (Italy is cut from Europe); GEFS 0.5° is interpolated onto it
DOM = {'eu': (-35, 45, 25, 72), 'na': (-135, -50, 18, 65)}
WORLD = os.environ.get('MV_WORLD') == '1'     # the world areas (Africa, Middle East, Asia...): own run, 0.5° grid, own branch
WAREAS = ['afr', 'mad', 'mo', 'ind', 'eas', 'sea', 'cas', 'sam', 'cam', 'aus', 'pacn', 'pacs', 'atl', 'ioc', 'ant']
if WORLD:
    LAT = np.arange(-90, 80.001, 0.5); LON = np.arange(-180, 179.501, 0.5)
    DOM = {a: AREAS[a]['b'] for a in WAREAS}
STEPS = [int(x) for x in os.environ['MV_STEPS'].split(',')] if os.environ.get('MV_STEPS') else list(range(6, 241, 6))
UA = {'User-Agent': 'Foreclime/1.0 (github.com/massimilianovitulli/stagionale)'}

LATP = np.arange(30, 90.001, 1.0); LONP = np.arange(-180, 180, 1.0)   # North Pole chart: 1° from 30°N to the pole, all longitudes
LATG = np.arange(-88, 88.001, 2.0); LONG = np.arange(-180, 180, 2.0)   # whole globe at 2°: the hemispheric indices that choose the scenarios
def crop(vals, la0, lo0, dla, dlo, ni, nj, LAT=LAT, LON=LON):
    """bilinear interpolation of a regular global lat/lon field (any scanning, 0..360 or -180..180 origin) onto the common grid"""
    A = vals.reshape(nj, ni)
    fi = (LAT - la0) / dla; fj = ((LON - lo0) % 360) / dlo
    i0 = np.floor(fi).astype(int); j0 = np.floor(fj).astype(int); wi = (fi - i0)[:, None]; wj = (fj - j0)[None, :]
    ok = (i0 >= 0) & (i0 + 1 < nj); i0c = np.clip(i0, 0, nj - 2); j1 = (j0 + 1) % ni; j0 = j0 % ni
    out = (A[i0c][:, j0] * (1 - wi) * (1 - wj) + A[i0c + 1][:, j0] * wi * (1 - wj) + A[i0c][:, j1] * (1 - wi) * wj + A[i0c + 1][:, j1] * wi * wj)
    out[~ok] = np.nan
    return out.astype(np.float32)
def grib_fields(path):
    import eccodes
    with open(path, 'rb') as fh:
        while True:
            g = eccodes.codes_grib_new_from_file(fh)
            if g is None: break
            try:
                k = lambda n: eccodes.codes_get(g, n)
                ni, nj = k('Ni'), k('Nj'); la0, lo0 = k('latitudeOfFirstGridPointInDegrees'), k('longitudeOfFirstGridPointInDegrees')
                dla = k('jDirectionIncrementInDegrees') * (1 if k('jScansPositively') else -1); dlo = k('iDirectionIncrementInDegrees')
                meta = {'short': k('shortName'), 'num': k('perturbationNumber') if eccodes.codes_is_defined(g, 'perturbationNumber') else 0,
                        'step': k('endStep'), 'lev': k('level'), 'tol': k('typeOfLevel')}
                v = eccodes.codes_get_values(g); v = np.where(v == k('missingValue'), np.nan, v) if eccodes.codes_is_defined(g, 'missingValue') else v
                yield meta, (crop(v, la0, lo0, dla, dlo, ni, nj), crop(v, la0, lo0, dla, dlo, ni, nj, LATP, LONP), crop(v, la0, lo0, dla, dlo, ni, nj, LATG, LONG))   # (main grid, polar grid, globe)
            finally: eccodes.codes_release(g)

# ---------------- NOAA GEFS from AWS (byte ranges of the needed fields only)
GEFS_URL = 'https://noaa-gefs-pds.s3.amazonaws.com/gefs.{d}/{h}/atmos/pgrb2ap5/{m}.t{h}z.pgrb2a.0p50.f{f:03d}'
# pressure and 850 hPa temperature from the 0.5° files; precipitation and its type from the 0.25° files (pgrb2sp25, up to 240 h): twice the detail
GEFS_URL_HI = 'https://noaa-gefs-pds.s3.amazonaws.com/gefs.{d}/{h}/atmos/pgrb2sp25/{m}.t{h}z.pgrb2s.0p25.f{f:03d}'
GV = [('msl', ('PRMSL:mean sea level', 'MSLET:mean sea level')), ('t850', ('TMP:850 mb',)), ('z500', ('HGT:500 mb',)), ('t2m', ('TMP:2 m above ground',))]
GV_HI = [('apcp', ('APCP:surface',)), ('crain', ('CRAIN:surface',)), ('csnow', ('CSNOW:surface',)), ('cfrzr', ('CFRZR:surface',)), ('cicep', ('CICEP:surface',))]
GV_LO = GV + GV_HI
class Limiter:
    """How many requests may run at the same time towards one server, for all the threads together. It starts gentle and adapts:
    at every 503/429 the number is halved and everybody waits for what the server asks (Retry-After, at most 30 s) or 1-2.5 s;
    after a few answers in a row without trouble it grows by one, up to `top`."""
    def __init__(self, start=2, top=6):
        import threading
        self.cur = float(start); self.top = top; self.active = 0; self.pause = 0.0; self.streak = 0; self.cv = threading.Condition(); self.busy = 0; self.ok = 0; self.low = start
    def enter(self):
        with self.cv:
            while True:
                now = time.time()
                if now < self.pause: self.cv.wait(min(1.0, self.pause - now)); continue
                if self.active < max(1, int(self.cur)): self.active += 1; return
                self.cv.wait(0.5)
    def leave(self, how, retry_after=None):
        with self.cv:
            self.active -= 1
            if how == 'busy':
                self.busy += 1; self.streak = 0; self.cur = max(1.0, self.cur / 2); self.low = min(self.low, self.cur)
                self.pause = max(self.pause, time.time() + (min(30.0, retry_after) if retry_after else random.uniform(1.0, 2.5)))
            elif how == 'ok':
                self.ok += 1; self.streak += 1
                if self.streak >= max(3, int(self.cur) * 2) and self.cur < self.top: self.cur += 1; self.streak = 0
            self.cv.notify_all()
LIMS = {}
LIM_TOP = {'noaa-gefs-pds.s3.amazonaws.com': (12, 31), 'ecmwf-forecasts.s3.eu-central-1.amazonaws.com': (2, 6), 'data.ecmwf.int': (2, 4), 'storage.googleapis.com': (2, 6)}   # (requests at once at the start, at most)
def limiter(url):
    import urllib.parse
    h = urllib.parse.urlsplit(url).netloc
    if h not in LIMS: a, b = LIM_TOP.get(h, (2, 6)); LIMS.setdefault(h, Limiter(int(os.environ.get('MV_CONC_START', a)), int(os.environ.get('MV_CONC_TOP', b))))
    return LIMS[h]
def get(url, rng=None, tries=5, timeout=None):
    """download (a byte range of) a file. Missing or forbidden (400, 401, 403, 404, 409, 410, 416): Gone at once, another try would give the same.
    Busy server (429, 503): the limiter of that server slows everybody down and pauses; then again, up to `tries` times. Other errors and time-outs:
    1.5, 3, 6, 12 s plus a random bit, then again"""
    import urllib.error
    lim = limiter(url)
    for k in range(tries):
        wait = min(30.0, 1.5 * 2 ** k) + random.uniform(0, 0.8); NET['richieste'] += 1; how = 'err'; ra = None; lim.enter()
        try:
            h = dict(UA); h.update({'Range': f'bytes={rng[0]}-{rng[1]}'} if rng else {})
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout or (30 if rng and rng[1] != '' and rng[1] - rng[0] > 4e6 else 20)) as r: d = r.read(); NET['byte'] += len(d); how = 'ok'; return d
        except urllib.error.HTTPError as e:
            if e.code in (400, 401, 403, 404, 409, 410, 416): NET['assenti'] += 1; how = 'gone'; raise Gone(f'HTTP {e.code}')
            err = e; NET[f'HTTP {e.code}'] += 1
            if e.code in (429, 503):
                how = 'busy'; wait = 0.0
                try: ra = float(e.headers.get('Retry-After'))
                except Exception: ra = None
        except ValueError: how = 'gone'; raise           # not a usable address: asking again cannot help
        except Exception as e: err = e; NET['errori di rete'] += 1
        finally: lim.leave(how, ra)
        if k == tries - 1: raise err
        NET['riprovi'] += 1; time.sleep(wait)             # after a 503 the pause is the limiter's, for everybody: no private sleep on top
def rain6(prev, key, tot, f):
    """mm/h over the last 6 hours from a total since the start of the run. prev[key] = (total, step) of the last step seen for that member.
    The value exists only if the total of the step just before (f - 6) is there, or at the very first step (+6 h, total from zero).
    A member that lost a step has NO rain value here (None): never zero, and never 12 or 18 hours of rain passed off as 6."""
    last = prev.get(key); prev[key] = (tot, f)
    if f == 6: return np.maximum(tot, 0) / 6
    if last is not None and last[1] == f - 6: return np.maximum(tot - last[0], 0) / 6
    return None
def no_rain(like): return np.full(like.shape, np.nan, np.float32)
def has_rain(m): return not m.get('nr')
STEP = collections.Counter()              # what happened in the step being downloaded: members complete and partial, fields recovered, lost (one log line per step)
def gefs_member(cyc, m, f):
    o = {}
    try: gefs_fields(GEFS_URL_HI.format(d=cyc.strftime('%Y%m%d'), h=cyc.strftime('%H'), m=m, f=f), GV_HI, m, o)
    except Exception as e: STEP['GEFS 0,25° mancante'] += 1
    gefs_fields(GEFS_URL.format(d=cyc.strftime('%Y%m%d'), h=cyc.strftime('%H'), m=m, f=f), GV if 'apcp' in o else GV_LO, m, o)
    return o
def gefs_fields(url, fields, m, o, get=get):
    L = get(url + '.idx').decode().strip().split('\n'); off = [int(l.split(':')[1]) for l in L]
    for key, pats in fields:
        for i, l in enumerate(L):
            p = l.split(':'); tag = p[3] + ':' + p[4]
            if tag in pats and (key != 'apcp' or 'acc' in l):
                end = off[i + 1] - 1 if i + 1 < len(L) else ''
                g = get(url, (off[i], end)) if end != '' else get(url, (off[i], off[i] + 5_000_000))
                tmp = f'/tmp/mv_{m}_{key}.grb'; open(tmp, 'wb').write(g)
                o[key] = next(grib_fields(tmp))[1]; o[key + '_desc'] = p[5]; os.remove(tmp); break
def gefs_step(cyc, f, prev):
    """31 members: msl hPa, t850 °C, precipitation mm/h over the last 6 h, precipitation-type flags"""
    names = ['gec00'] + [f'gep{i:02d}' for i in range(1, 31)]; R = {}
    with cf.ThreadPoolExecutor(31) as ex:
        fut = {ex.submit(gefs_member, cyc, m, f): m for m in names}
        for fu in cf.as_completed(fut):
            try: R[fut[fu]] = fu.result()
            except Exception as e: STEP['GEFS membri non scaricati'] += 1
    out = []
    for m in names:
        oo = R.get(m)
        if not oo or 'msl' not in oo or 't850' not in oo: continue
        both = []
        for g in (0, 1, 2):
            o = {k: (v[g] if isinstance(v, tuple) else v) for k, v in oo.items()}; pk = m if g == 0 else m + ('_p' if g == 1 else '_g')
            both.append(gefs_one(o, pk, f, prev))
        both[0]['P'] = both[1]; both[0]['G'] = both[2]; out.append(both[0])
    return out
def gefs_one(o, m, f, prev):
    if True:
        ap = o.get('apcp'); d = o.get('apcp_desc', ''); pr = None
        try: a_, b_ = (int(x) for x in d.split(' ')[0].split('-'))          # '6-12 hour acc fcst' or '0-12 hour acc fcst'
        except Exception: a_ = b_ = None
        if ap is not None and b_ == f:
            if b_ - a_ == 6:
                pr = np.nan_to_num(ap) / 6                                     # the file's own 6-hour bucket
                if a_ == 0: prev[m] = (np.nan_to_num(ap), f)                   # it is also the total since the start, should the next file give a total
            elif a_ == 0: pr = rain6(prev, m, np.nan_to_num(o['apcp']), f)   # total from the start: needs the step just before
        nr = pr is None                                                      # no 6-hour amount for this member at this step: no rain value (not zero)
        if nr: pr = no_rain(o['msl'])
        fl = lambda k: np.nan_to_num(o[k]) if o.get(k) is not None else np.zeros(o['msl'].shape, np.float32)
        rain, snow, fz, ip = fl('crain'), fl('csnow'), fl('cfrzr'), fl('cicep')
        pt = np.select([fz > 0.5, (ip > 0.5) | ((rain > 0.5) & (snow > 0.5)), snow > 0.5, rain > 0.5], [4, 3, 2, 1], 1 if True else 0).astype(np.int8)
        pt = np.where((pt == 1) & (rain < 0.5) & (o['t850'] - 273.15 < -2), 2, pt)          # no flag at all: decide from 850 hPa
        z5 = o['z500'] / 10 if o.get('z500') is not None else np.full_like(o['msl'], np.nan)      # dam
        t2 = o['t2m'] - 273.15 if o.get('t2m') is not None else np.full_like(o['msl'], np.nan)
        return dict(sys='gefs', id='GEFS ' + m.replace('_p', '').replace('_g', ''), msl=o['msl'] / 100, t850=o['t850'] - 273.15, pr=pr, pt=pt, sn=snow_pct(pt, t2), z500=z5, t2=t2, nr=nr)

# ---------------- ECMWF ENS open data
SN_MIX, SN_ALL = 0.13, 0.71      # share of snow in the water that falls: under the first it is rain (wet flakes among the drops already count as mixed), over the second snow, in between rain and snow mixed. The same limits as the colours of the 15-Day map (fc3.js)
def ens_ptype(t8, t2, share=None):
    """type of the precipitation of an ECMWF member: 1 rain, 2 snow, 3 mixed, 4 freezing rain. The share of snow is the one the model itself computes (sf / tp over the same hours): its physics already
    melts the flakes with the air temperature AND the dew point, so nothing is added here, or the moisture would count twice.
    Without the share (a message lost, or no precipitation) the temperatures decide. Their limits come from one million wet points of the ECMWF run of 30 Dec 2026 over Europe: half rain at +0.25 °C, mixed no more than 5% above +1.75 °C;
    the limits used before (+2.5 and +3 °C) turned much rain into snow."""
    snow = (t8 <= -1) & (t2 <= 0.25)
    fzr = (t8 > 1) & (t2 < -0.5)
    rain = (t2 >= 1.75) | (t8 >= 1.5)
    q = np.select([fzr, snow, rain], [4, 2, 1], 3)
    if share is not None: q = np.where(np.isfinite(share), np.select([share >= SN_ALL, fzr, share <= SN_MIX], [2, 4, 1], 3), q)
    return q.astype(np.int8)
def snow_share(ds, dp):
    """share of snow of an interval: ds snow (water), dp all the precipitation, both mm/h; unknown (nan) where almost nothing falls or one of the two is missing"""
    if ds is None or dp is None: return None
    return np.where(np.nan_to_num(dp) >= 0.01, np.clip(np.nan_to_num(ds) / np.maximum(np.nan_to_num(dp), 1e-6), 0, 1), np.nan).astype(np.float32)
def snow_pct(pt, t2, sh=None):
    """the snow in what falls, in % of the water, everywhere (0-100): the share computed by the model (sh); else its type (GEFS: rain, snow, mixed); where nothing falls what the 2 m temperature says, only to have no holes"""
    t = 100 / (1 + np.exp(np.clip((np.where(np.isfinite(t2), t2, 5.) - 1.1) / .55, -30, 30)))
    if sh is not None: return np.where(np.isfinite(sh), sh * 100, t).astype(np.float32)
    return np.select([pt == 1, pt == 2, pt == 3, pt == 4], [0., 100., 50., 0.], t).astype(np.float32)
ENS_BASES = ['https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com', 'https://data.ecmwf.int/forecasts', 'https://storage.googleapis.com/ecmwf-open-data', 'https://ai4edataeuwest.blob.core.windows.net/ecmwf']
ENS_BASE = [None]
def ens_url(base, cyc, f, ext, kind='ifs'):
    d = cyc.strftime('%Y%m%d'); h = cyc.strftime('%H')
    return f'{base}/{d}/{h}z/ifs/0p25/enfo/{d}{h}0000-{f}h-enfo-ef.{ext}' if kind == 'ifs' else f'{base}/{d}/{h}z/aifs-ens/0p25/enfo/{d}{h}0000-{f}h-enfo-pf.{ext}'
MIRRORS = {}       # kind -> the servers that carry this run (checked with the index file of one step: the same bytes on all of them)
def mirrors(kind, cyc, f):
    """the servers that have the files of this run, checked once: each must answer with the index of the step, and with the same index as the first one that answered"""
    if kind not in MIRRORS:
        ok = []; ref = None
        for b in ENS_BASES:
            for again in (0, 1):      # a server that is only busy at this moment (503) is asked once more after a pause, before it is left out for the whole run; one that does not have the file is not
                try:
                    t = time.time(); x = get(ens_url(b, cyc, f, 'index', kind), tries=2)
                    if ref is None: ref = x
                    if x != ref: log('mirror ECMWF', kind, b, 'ha un indice diverso: non lo uso'); break
                    ok.append(b); log('ECMWF' if kind == 'ifs' else 'AIFS', 'da', b, f'{time.time() - t:.1f} s'); break
                except Gone as e: log('mirror', 'ECMWF' if kind == 'ifs' else 'AIFS', b, 'non disponibile:', str(e)[:60]); break
                except Exception as e:
                    if again: log('mirror', 'ECMWF' if kind == 'ifs' else 'AIFS', b, 'non disponibile:', str(e)[:60])
                    else: time.sleep(float(os.environ.get('MV_MIRROR_WAIT', '4')))
        MIRRORS[kind] = ok
    return MIRRORS[kind]
def ens_pick(cyc):
    MIRRORS.pop('ifs', None); B = mirrors('ifs', cyc, 240)
    if B: ENS_BASE[0] = B[0]
    else: MIRRORS.pop('ifs', None)
    return bool(B)
WANT = {('sfc', 'msl', ''), ('sfc', '2t', ''), ('sfc', 'tp', ''), ('sfc', 'sf', ''), ('pl', 't', '850'), ('pl', 'gh', '500'), ('pl', 'z', '500')}
AIFS_BASE = []; ECMWF_OWN = 'https://data.ecmwf.int/forecasts'
def ens_bases(kind, cyc, f):
    """where to ask for a step: the servers that carry the run, the least busy first (free room in its limiter, not paused)"""
    B = mirrors(kind, cyc, f) or [ECMWF_OWN]
    def load(b): l = limiter(b + '/'); return (time.time() < l.pause, l.active / max(1, int(l.cur)), random.random())
    return sorted(B, key=load)
def ens_get(cyc, f, kind, ext, rng=None, rounds=2, until=None):
    """one file or byte range of a step from any of the servers: a server that is busy or fails passes the request to the next one at once (one try each),
    then a second round. A server that does not have the file is skipped."""
    err = Gone('nessun server ECMWF'); want = rng[1] - rng[0] + 1 if rng else None
    for r in range(rounds):
        for b in ens_bases(kind, cyc, f):
            if until and time.time() > until: raise TimeoutError('tempo del passo finito')
            try:
                d = get(ens_url(b, cyc, f, ext, kind), rng, tries=1)
                if want is not None and len(d) != want: raise ValueError(f'{len(d)} byte invece di {want}')
                return d
            except Exception as e: err = e
    raise err
def ens_groups(L, gap=int(os.environ.get('MV_GAP', 262144)), cap=24 << 20):
    """messages that follow each other in the file (holes up to 256 kB) joined into one request, at most 24 MB each: tens of requests instead of hundreds"""
    G = []
    for x in sorted(L, key=lambda x: x['_offset']):
        if G and x['_offset'] - (G[-1][-1]['_offset'] + G[-1][-1]['_length']) <= gap and x['_offset'] + x['_length'] - G[-1][0]['_offset'] <= cap: G[-1].append(x)
        else: G.append([x])
    return G
STEP_MAX = float(os.environ.get('MV_STEP_SEC', 300))      # seconds allowed for the downloads of one system at one step: what is missing then stays missing
def ens_step(cyc, f, prev, kind='ifs'):
    """50 perturbed members of ECMWF ENS (kind 'ifs', physics) or of the ECMWF AI ensemble AIFS ENS (kind 'aifs'):
    only the needed messages, by byte ranges from the index, neighbouring messages in one request. Every request can go to any of the servers;
    at the end the messages still missing are asked again one by one. A member is kept when it has pressure and 850 hPa temperature: without
    the 2 m temperature it has no t2 and its precipitation type comes from 850 hPa only; without the total precipitation (now or at the step before) it has no rain value."""
    until = time.time() + STEP_MAX; tag = 'ENS' if kind == 'ifs' else 'AIFS'
    L = [json.loads(l) for l in ens_get(cyc, f, kind, 'index', rounds=3).decode().strip().split('\n')]
    L = [x for x in L if x.get('type') == 'pf' and (x.get('levtype'), x.get('param'), x.get('levelist', '')) in WANT]
    R = {}
    def dec(x, g):
        tmp = f"/tmp/ens_{kind}_{f}_{x['number']}_{x['param']}.grb"; open(tmp, 'wb').write(g)
        try: return int(x['number']), x['param'], next(grib_fields(tmp))[1]
        finally: os.remove(tmp)
    def group(G):
        try:
            a = G[0]['_offset']; b = G[-1]['_offset'] + G[-1]['_length'] - 1; blob = ens_get(cyc, f, kind, 'grib2', (a, b), until=until)
            return [dec(x, blob[x['_offset'] - a: x['_offset'] - a + x['_length']]) for x in G], []
        except Exception as e: return [], G
    def one(x):
        try: return [dec(x, ens_get(cyc, f, kind, 'grib2', (x['_offset'], x['_offset'] + x['_length'] - 1), rounds=3, until=until))], []
        except Exception as e: return [], [x]
    GR = ens_groups(L); NET['messaggi ECMWF'] += len(L); NET['richieste unite ECMWF'] += len(GR); miss = []
    with cf.ThreadPoolExecutor(12) as ex:                     # the threads only wait: how many requests really run at once is decided by the limiter of each server
        for res, bad in ex.map(group, GR):
            miss += bad
            for n, p_, a in res: R.setdefault(n, {})[p_] = a
        lost = 0
        if miss:                                              # second pass: only the messages still missing, one by one
            for res, bad in ex.map(one, miss):
                lost += len(bad)
                for n, p_, a in res: R.setdefault(n, {})[p_] = a
    STEP[tag + ' campi recuperati'] += len(miss) - lost; STEP[tag + ' campi persi'] += lost
    out = []
    for n, oo in sorted(R.items()):
        if not all(k in oo for k in ('msl', 't')): STEP[tag + ' membri senza pressione o T850'] += 1; continue
        full = all(k in oo for k in ('2t', 'tp')) and ('gh' in oo or 'z' in oo); STEP[tag + (' completi' if full else ' parziali')] += 1
        both = []
        for g in (0, 1, 2):
            o = {k: v[g] for k, v in oo.items()}; pk = (kind, n, g)
            pr = rain6(prev, pk, o['tp'] * (1000 if kind == 'ifs' else 1), f) if 'tp' in o else None      # ENS: metres; AIFS: already mm (kg m-2), both from the start of the run
            sh = snow_share(rain6(prev, pk + ('sf',), o['sf'] * (1000 if kind == 'ifs' else 1), f), pr) if 'sf' in o else None
            nr = pr is None; pr = no_rain(o['msl']) if nr else pr
            t8 = o['t'] - 273.15; t2 = o['2t'] - 273.15 if '2t' in o else np.full_like(o['msl'], np.nan)
            pt = ens_ptype(t8, t2 if '2t' in o else t8 + 7, sh)
            z5 = o['gh'] / 10 if o.get('gh') is not None else o['z'] / 98.0665 if o.get('z') is not None else np.full_like(o['msl'], np.nan)   # geopotential height in dam (AIFS gives geopotential)
            both.append(dict(sys='ens' if kind == 'ifs' else 'aifs', id=('ENS ' if kind == 'ifs' else 'AIFS ') + str(n), msl=o['msl'] / 100, t850=t8, pr=pr, pt=pt, sn=snow_pct(pt, t2, sh), z500=z5, t2=t2, nr=nr))
        if 'sf' in oo: STEP[tag + ' con la neve del modello'] += 1
        both[0]['P'] = both[1]; both[0]['G'] = both[2]; out.append(both[0])
    if out:      # one line of check: what falls, over the wet points of all the members
        w = np.concatenate([m['pt'][np.nan_to_num(m['pr']) > 0.05] for m in out if has_rain(m)] or [np.zeros(1, np.int8)]); log(' ', tag, '+%d h: pioggia, neve, mista, gelicidio %%' % f, [round(100 * float((w == k).mean()), 1) for k in (1, 2, 3, 4)])
    return out

# ---------------- consensus
SYSW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'sysw.json')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
def consensus(M, sl, f, LAT=LAT):
    """M = members, sl = slice of the common grid for one area. Returns one or two families (dicts of fields + weight) and the stats."""
    n = len(M); sysn = {s: sum(m['sys'] == s for m in M) for s in ('gefs', 'ens', 'aifs')}; ns = sum(1 for v in sysn.values() if v)
    import sysw; sw = sysw.weights(SYSW, f); tot = sum(sw[s_] for s_ in sysn if sysn[s_]) or 1
    W = np.array([sw[m['sys']] / (tot * sysn[m['sys']]) for m in M])         # each system (GEFS, ENS, AIFS) weighs the same until its own errors, archived every day, say otherwise (tools/sysw.py, data/sysw.json)
    X = np.stack([m['msl'][sl] for m in M]); cw = np.cos(np.radians(LAT[sl[0]]))[:, None] * np.ones(X.shape[2])
    ok = np.isfinite(X).all(0); cw = np.where(ok, cw, 0); cw /= cw.sum()
    Xf = np.nan_to_num(X)
    med = np.median(Xf, 0); dist = np.sqrt(((Xf - med) ** 2 * cw).sum((1, 2)))
    q1, q3 = np.percentile(dist, [25, 75]); keep = dist <= q3 + 1.0 * (q3 - q1)
    if keep.mean() < 0.6: keep = dist <= np.percentile(dist, 60)
    idx = np.where(keep)[0]
    fams = [idx]
    if f >= 96 and len(idx) >= 12:                            # two families? k-means (k=2) on the first two principal components
        A = (Xf[idx] - np.average(Xf[idx], 0, W[idx])) * np.sqrt(cw); A = A.reshape(len(idx), -1)
        U, S_, _ = np.linalg.svd(A, full_matrices=False); Z = U[:, :2] * S_[:2]
        lab = (Z[:, 0] > 0).astype(int)
        for _ in range(20):
            C = [Z[lab == j].mean(0) if (lab == j).any() else Z.mean(0) for j in (0, 1)]
            lab = np.array([np.argmin([np.sum((z - c) ** 2) for c in C]) for z in Z])
        g = [idx[lab == j] for j in (0, 1)]; wf = [W[x].sum() / W[idx].sum() for x in g]
        if min(wf) >= 0.25:
            mean_of = lambda x: np.average(Xf[x], 0, W[x])
            sep = np.sqrt((((mean_of(g[0]) - mean_of(g[1])) ** 2) * cw).sum())
            within = np.mean([np.sqrt((((Xf[x] - mean_of(x)) ** 2) * cw).sum((1, 2))).mean() for x in g])
            if sep > 1.3 * within: fams = sorted(g, key=lambda x: -W[x].sum())
    out = []
    for x in fams:
        w = W[x] / W[x].sum(); F = lambda k: np.tensordot(w, np.stack([M[i][k][sl] for i in x]), 1)
        xr = [i for i in x if has_rain(M[i])]; wr = w if len(xr) == len(x) else np.array([w[j] for j, i in enumerate(x) if has_rain(M[i])]); wr = wr if len(xr) == len(x) or not len(xr) else wr / wr.sum()   # rain: only the members that have a value, and the weights are shared among them
        msl, t8 = F('msl'), F('t850'); pm = np.tensordot(wr, np.stack([M[i]['pr'][sl] for i in xr]), 1) if xr else np.full(msl.shape, np.nan, np.float32)
        Zs = np.stack([M[i].get('z500', np.full_like(M[i]['msl'], np.nan))[sl] for i in x]); okz = np.isfinite(Zs); wz = (w[:, None, None] * okz).sum(0)
        z5 = np.where(wz > 0.5, (np.nan_to_num(Zs) * w[:, None, None]).sum(0) / np.maximum(wz, 1e-6), np.nan)
        T2s = np.stack([M[i].get('t2', np.full_like(M[i]['msl'], np.nan))[sl] for i in x]); ok2 = np.isfinite(T2s); w2 = (w[:, None, None] * ok2).sum(0)
        t2 = np.where(w2 > 0.3, (np.nan_to_num(T2s) * w[:, None, None]).sum(0) / np.maximum(w2, 1e-6), np.nan)
        pool = np.sort(np.concatenate([np.nan_to_num(M[i]['pr'][sl]).ravel() for i in xr]))[::-1] if xr else np.zeros(1, np.float32)
        G = pm.size; pick = pool[(np.arange(G) * max(1, len(xr)) + len(xr) // 2).clip(0, pool.size - 1)]
        pmm = np.empty(G, np.float32); pmm[np.argsort(-np.nan_to_num(pm).ravel(), kind='stable')] = pick; pmm = pmm.reshape(pm.shape)
        votes = np.zeros((5,) + pm.shape, np.float32)
        for i, wi in zip(xr, wr):
            wet = np.nan_to_num(M[i]['pr'][sl]) >= 0.1; t = M[i]['pt'][sl]
            for c in (1, 2, 3, 4): votes[c] += wi * (wet & (t == c))
        typ = votes[1:].argmax(0) + 1; typ = np.where(votes[1:].sum(0) > 0, typ, np.where(t8 > 0, 1, 2))
        spread = float(np.sqrt((np.average((np.stack([np.nan_to_num(M[i]['msl'][sl]) for i in x]) - np.nan_to_num(msl)) ** 2, 0, w) * cw).sum()))
        out.append(dict(msl=msl, t850=t8, z500=z5, t2=t2, prate=pmm, crain=(typ == 1) * 1.0, csnow=(typ == 2) * 1.0, cicep=(typ == 3) * 1.0, cfrzr=(typ == 4) * 1.0,
                        w=float(W[x].sum() / W[idx].sum()), n=len(x), nrain=len(xr), spread=spread))
        if not xr: out[-1]['prate'] = np.full(pm.shape, np.nan, np.float32)      # nobody in the family has a rain value: the map has no precipitation, and says so
    allspread = float(np.sqrt((np.average((Xf[idx] - np.average(Xf[idx], 0, W[idx])) ** 2, 0, W[idx]) * cw).sum()))
    return out, dict(n=n, ex=int(n - len(idx)), spread=round(allspread, 1), agr=int(round(100 * np.exp(-allspread / 5))), sys=sysn)

CREDIT = 'dati aperti NOAA GEFS, ECMWF ENS, ECMWF AIFS'
SYSNAME = {'GEFS': 'NOAA GEFS', 'ENS': 'ECMWF ENS', 'AIFS': 'ECMWF AIFS ENS'}
def member_credit(mid): return f'membro {mid} · {SYSNAME.get(mid.split()[0], mid.split()[0])} (dati aperti)'
def rain_note(D): return '' if np.isfinite(D['prate']).any() else ' · precipitazione non disponibile a questo passo'     # a single member that has no rain value here: the map shows none, and says why
def sl_of(b):
    lo0, lo1, la0, la1 = b; rows = slice(np.searchsorted(LAT, la0), np.searchsorted(LAT, la1, 'right'))
    if lo1 > 180:   # across the date line: the eastern columns, then the western ones (drawn as lon + 360)
        return (rows, np.r_[np.where(LON >= lo0)[0], np.where(LON <= lo1 - 360)[0]])
    return (rows, slice(np.searchsorted(LON, lo0), np.searchsorted(LON, lo1, 'right')))
def lon_of(sl):
    lo = LON[sl[1]]
    return np.where(np.r_[False, np.diff(lo) < 0].cumsum() > 0, lo + 360, lo) if not isinstance(sl[1], slice) else lo
# ---- families keep their identity from one step to the next and get a name from what makes them different
PLACES = {'eu': [('sulla Spagna', -4, 40), ('sul Portogallo', -8.5, 39.5), ('sulla Francia', 2.5, 46.5), ('sulle Isole Britanniche', -3, 54), ('sul Mare del Nord', 3, 56),
                 ('sulla Scandinavia', 15, 63), ('sulla Germania', 10, 51), ('sulla Polonia', 19, 52), ('sulla Russia', 38, 56), ('sui Balcani', 20, 43.5), ('sulla Grecia', 22, 39),
                 ('sulla Turchia', 33, 39), ('sul Nord Italia', 10, 45.3), ('sul Tirreno', 11.5, 40), ('sull\'Adriatico', 15, 43), ('sul Sud Italia', 15.5, 39.5), ('sul Mar Ionio', 18.5, 37.5),
                 ('sul Nord Africa', 5, 33), ('sulle Baleari', 3, 39.5), ('sul Golfo di Biscaglia', -5, 45.5), ('sull\'Atlantico', -22, 47), ('sull\'Islanda', -19, 65), ('sul Mar Nero', 34, 43.5),
                 ('sull\'Europa centrale', 14, 48.5), ('sul Mediterraneo orientale', 28, 34.5), ('sul Baltico', 20, 57.5), ('sulle Azzorre', -28, 38.5), ('sulla Groenlandia', -35, 68)],
          'na': [('sull\'Alaska', -133, 60), ('sul Canada occidentale', -115, 55), ('sul Canada centrale', -97, 55), ('sul Québec', -72, 50), ('sul Labrador', -60, 54), ('sui Grandi Laghi', -84, 45),
                 ('sul Nord-est degli USA', -74, 41.5), ('sul Sud-est degli USA', -83, 32), ('sulle Pianure centrali', -98, 39), ('sulle Montagne Rocciose', -108, 41), ('sul Nord-ovest degli USA', -120, 45.5),
                 ('sulla California', -119.5, 36.5), ('sul Texas', -99, 31), ('sul Golfo del Messico', -90, 25.5), ('sul Messico', -102, 23), ('sul Pacifico', -130, 40), ('sull\'Atlantico occidentale', -62, 38),
                 ('sulla Baia di Hudson', -85, 59)]}
def fam_name(F, other, sl, dom):
    """name of a family from the point where its pressure differs most from the other family's"""
    la, lo = LAT[sl[0]], LON[sl[1]]; d = np.nan_to_num(F['msl'] - other['msl'])
    from scipy import ndimage; d = ndimage.gaussian_filter(d, 3)
    i, j = np.unravel_index(np.abs(d).argmax(), d.shape); y, x = la[i], lo[j]; v = float(np.nan_to_num(F['msl'])[i, j])
    pl = min(PLACES[dom], key=lambda q: (q[1] - x) ** 2 * np.cos(np.radians(y)) ** 2 + (q[2] - y) ** 2)[0] if dom in PLACES else where_world(x, y)
    what = ('Anticiclone' if v >= 1020 else 'Pressione più alta') if d[i, j] > 0 else ('Depressione' if v <= 1008 else 'Pressione più bassa')
    return f'{what} {pl}'
def where_world(x, y):
    """a rough place name for the world areas"""
    P = [('sul Sahel', 5, 14), ('sul Golfo di Guinea', 2, 3), ('sul Congo', 22, -2), ('sull\'Africa orientale', 37, 2), ('sull\'Africa australe', 25, -27), ('sull\'Angola', 17, -12),
         ('sul Madagascar', 47, -19), ('sull\'Oceano Indiano', 70, -20), ('sulla Penisola arabica', 46, 23), ('sull\'Iran', 54, 32), ('sulla Turchia', 33, 39), ('sul Mar Caspio', 51, 41),
         ('sull\'India', 78, 21), ('sul Pakistan', 69, 30), ('sul Golfo del Bengala', 89, 15), ('sul Mar Arabico', 64, 15), ('sul Tibet', 88, 32), ('sulla Cina', 110, 32),
         ('sulla Mongolia', 104, 46), ('sul Giappone', 138, 37), ('sulle Coree', 127, 37), ('sul Mar Cinese meridionale', 114, 14), ('sull\'Indocina', 104, 15), ('sull\'Indonesia', 115, -2),
         ('sulle Filippine', 123, 12), ('sul Pacifico occidentale', 145, 20)]
    return min(P, key=lambda q: (q[1] - x) ** 2 * np.cos(np.radians(y)) ** 2 + (q[2] - y) ** 2)[0]
TRACK = {}
def track(dom, fams, sl):
    """order the two families as 'a', 'b' so that each one follows the solution it was on at the previous step"""
    T = TRACK.setdefault(dom, {'a': None, 'b': None, 'gap': 0})
    if len(fams) < 2:
        T['gap'] += 1
        if T['gap'] > 4: T['a'] = T['b'] = None          # a day without a split: the next split starts afresh
        return fams
    T['gap'] = 0
    if T['a'] is not None and T['b'] is not None:
        r = lambda u, v: float(np.sqrt(np.nanmean((u - v) ** 2)))
        keep = r(fams[0]['msl'][...], T['a']) + r(fams[1]['msl'], T['b']); swap = r(fams[1]['msl'], T['a']) + r(fams[0]['msl'], T['b'])
        if swap < keep: fams = [fams[1], fams[0]]
    T['a'], T['b'] = fams[0]['msl'], fams[1]['msl']
    for k, F in enumerate(fams): F['name'] = fam_name(F, fams[1 - k], sl, dom)
    return fams
# ---------------- ERA5 1991-2020 climatology of the 500 hPa height (monthly, 1°), for the anomaly maps and the weather regimes
_ZC = {}
def zclim(valid, la, lo):
    """climatological 500 hPa height (dam) for the valid date on the grid la x lo, between the two nearest monthly means"""
    key = (valid.strftime('%m%d'), len(la), len(lo), float(la[0]), float(lo[0]))
    if key in _ZC: return _ZC[key]
    st = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'pipeline', 'static')
    if 'M' not in _ZC:
        try:
            z = np.load(os.path.join(st, 'hind_clim.npz')); V = list(z['vars']); _ZC['M'] = (z['c'][V.index('z500')], z['lat'], z['lon'])
        except Exception:
            P = [np.load(os.path.join(st, 'clim_parts', f'hind_pl_{y}.npz')) for y in (1991, 2001, 2011) if os.path.exists(os.path.join(st, 'clim_parts', f'hind_pl_{y}.npz'))]
            if not P: _ZC['M'] = None
            else: _ZC['M'] = (np.stack([np.mean([p[f'z500_{m}'] for p in P], 0) for m in range(1, 13)]), np.arange(25, 72.001, 1.0), np.arange(-40, 45.001, 1.0))
    if _ZC['M'] is None: return None
    C, cla, clo = _ZC['M']
    d = valid.day; m0 = valid.month - 1; m1 = (m0 + (1 if d >= 15 else -1)) % 12; wgt = abs(d - 15) / 30.0
    Cm = (1 - wgt) * C[m0] + wgt * C[m1]
    from scipy.interpolate import RegularGridInterpolator
    f = RegularGridInterpolator((cla, clo), Cm / 10, bounds_error=False, fill_value=None)
    LA, LO = np.meshgrid(la, lo, indexing='ij'); out = f(np.stack([LA.clip(cla[0], cla[-1]), LO.clip(clo[0], clo[-1])], -1)).astype(np.float32)
    _ZC[key] = out; return out
def render(M, f, cyc, frames):
    valid = cyc + dt.timedelta(hours=f); info = {}
    for dom, b in DOM.items():
        t_ = time.time(); sl = sl_of(b); fams, st = consensus(M, sl, f); fams = track(dom, fams, sl); T['consenso'] += time.time() - t_
        st['fam'] = [[round(x['w'] * 100), x['name']] for x in fams] if len(fams) > 1 else None; info[dom] = st
        for j, F in enumerate(fams):
            D = dict(lat=LAT[sl[0]], lon=lon_of(sl), **{k: v for k, v in F.items() if isinstance(v, np.ndarray)})
            sfx = '' if j == 0 else 'b'
            fam = f' · {F["name"]} ({round(F["w"] * 100)}%)' if len(fams) > 1 else ''
            title = head(valid, cyc, f, f'MVFS Standard · consenso di {F["n"]} membri{fam}', acc=6)   # precipitation: mean intensity over the 6 hours before the valid time
            if WORLD and AREAS[dom].get('polar'):   # South Pole: polar chart, pressure + precipitation and 850 hPa temperature
                draw_polar(D, dict(title, place='Polo Sud'), os.path.join(OUT, f'{dom}_{f:03d}{sfx}.png'), credit=CREDIT, south=True)
                draw_polar(D, dict(title, place='Polo Sud'), os.path.join(OUT, f'{dom}_{f:03d}{sfx}_t.png'), credit=CREDIT, mode='t850', south=True); continue
            for a in ([dom] if WORLD else ['eu', 'it', 'med', 'naf'] if dom == 'eu' else ['na']):
                kw = dict(smooth=1.2 if a == 'it' else 1.0 if WORLD else 1.6, credit=CREDIT)
                draw(D, a, title, os.path.join(OUT, f'{a}_{f:03d}{sfx}.png'), **kw)
                draw(D, a, title, os.path.join(OUT, f'{a}_{f:03d}{sfx}_t.png'), mode='t850', **kw)
                if np.isfinite(D.get('z500', np.array([np.nan]))).mean() > 0.8: draw(D, a, title, os.path.join(OUT, f'{a}_{f:03d}{sfx}_zt.png'), mode='zt', **kw)
                draw(D, a, '', os.path.join(OUT, f'{a}_{f:03d}{sfx}_fr.png'), mode='fronts', **kw)
                if np.isfinite(D.get('t2', np.array([np.nan]))).mean() > 0.8 and (not WORLD or b[1] <= 180): draw(D, a, title, os.path.join(OUT, f'{a}_{f:03d}{sfx}_2.png'), mode='t2m', **kw)   # world: relief ETOPO 2022 (not across the date line)
                if dom == 'eu' and np.isfinite(D.get('z500', np.array([np.nan]))).mean() > 0.9:
                    zc = zclim(valid, D['lat'], D['lon'])
                    if zc is not None: D['z5a'] = D['z500'] - zc
                    draw(D, a, title, os.path.join(OUT, f'{a}_{f:03d}{sfx}_z.png'), mode='z500', **kw)
    # North Pole: consensus on the 1° polar grid, the main family only
    if WORLD: jobs_wait(); frames.append([f, valid.strftime('%Y-%m-%dT%H:00Z'), info]); log(f'+{f}', {k: (v['agr'], v['ex'], v['fam']) for k, v in info.items()}); return
    try:
        MP = [m['P'] for m in M if 'P' in m]
        if len(MP) >= 20:
            fams, st = consensus(MP, (slice(None), slice(None)), f, LATP); F = fams[0]; st['fam'] = None; info['np'] = st
            D = dict(lat=LATP, lon=LONP, **{k: v for k, v in F.items() if isinstance(v, np.ndarray)})
            title = head(valid, cyc, f, f'MVFS Standard · consenso di {F["n"]} membri', acc=6, place='Polo Nord')
            draw_polar(D, title, os.path.join(OUT, f'np_{f:03d}.png'), credit=CREDIT); draw_polar(D, title, os.path.join(OUT, f'np_{f:03d}_t.png'), credit=CREDIT, mode='t850')
    except Exception as e: log('carta polare non fatta', f, repr(e)[:150])
    jobs_wait()
    info['it'] = info['med'] = info['naf'] = info['eu']; frames.append([f, valid.strftime('%Y-%m-%dT%H:00Z'), info]); log(f'+{f}', {k: (v['agr'], v['ex'], v['fam']) for k, v in info.items() if k != 'it'})

# ---------------- MV scenarios: real members chosen among all of them, instead of the (smooth) mean
# Every step saves the Europe fields of all members to disk; at the end each member gets a distance from every other one over the whole run
# (pressure and 850 hPa temperature, each step scaled by its own spread so that the first days count as much as the last ones),
# the members are grouped (k-medoids) and the central member of each group becomes a scenario: the largest group is the MV scenario,
# the others its alternatives. A member is a real forecast, so fronts and rain bands keep their sharp 0.25° shape.
SCEN = os.path.join('/tmp', 'mv_scen'); SC_SUB = 4; SC_MIN = 10
ARCH = os.environ.get('MV_ARCH', '/tmp/mvarch'); CYC = [None]
def archive_step(M, f):
    """daily archive for the error study: every member of GEFS, ENS and AIFS at 2° (Z500, T850, MSLP) plus the mean and spread of
    each system at 1°, over the Euro-Atlantic (80°W-45°E, 20-72°N); only the 00 UTC run, at +6 h (close to the analysis) and every 24 h"""
    if WORLD or CYC[0] is None or CYC[0].hour != 0 or not (f == 6 or f % 24 == 0): return
    la1 = np.where((LAT >= 20) & (LAT <= 72) & (np.round(LAT * 4) % 4 == 0))[0]; lo1 = np.where((LON >= -80) & (LON <= 45) & (np.round(LON * 4) % 4 == 0))[0]
    la2, lo2 = la1[::2], lo1[::2]; out = {'ids': np.array([m.get('id', '?') for m in M]), 'sys': np.array([m['sys'] for m in M]),
        'lat1': LAT[la1], 'lon1': LON[lo1], 'lat2': LAT[la2], 'lon2': LON[lo2], 'run': CYC[0].strftime('%Y-%m-%dT%HZ'), 'f': f}
    for k, sc in (('z500', 10), ('t850', 10), ('msl', 10)):   # tenths of dam, K and hPa, as int16
        A = np.stack([m.get(k, np.full_like(m['msl'], np.nan)) for m in M]).astype(np.float32)
        q = lambda X: np.where(np.isfinite(X), np.round(X * sc), -32768).astype(np.int16)
        out[k + '_m2'] = q(A[:, la2][:, :, lo2])
        for sy in ('gefs', 'ens', 'aifs'):
            sel = np.array([m['sys'] == sy for m in M])
            if sel.sum() >= 5:
                B = A[sel][:, la1][:, :, lo1]; out[f'{k}_{sy}_mean'] = q(np.nanmean(B, 0)); out[f'{k}_{sy}_sd'] = q(np.nanstd(B, 0))
    d = os.path.join(ARCH, CYC[0].strftime('%Y%m%d%H')); os.makedirs(d, exist_ok=True); np.savez_compressed(os.path.join(d, f'f{f:03d}.npz'), **out)
def save_members(M, f):
    try: archive_step(M, f)
    except Exception as e: log('archivio non salvato', f, str(e)[:120])
    os.makedirs(SCEN, exist_ok=True); ids = [m.get('id', '?') for m in M]
    if WORLD:
        D_ = {'ids': np.array(ids)}   # the whole world for every member would fill the disk: only the globe at 2°, the chosen members are fetched again
        for k, k2 in (('gmsl', 'msl'), ('gz5', 'z500'), ('gpr', 'pr')):
            D_[k] = np.stack([m['G'][k2] if 'G' in m else np.full((len(LATG), len(LONG)), np.nan, np.float32) for m in M]).astype(np.float16)
        np.savez(os.path.join(SCEN, f'f{f:03d}.npz'), **D_); return
    sl = sl_of(DOM['eu'])
    st = lambda k, dt_: np.stack([m[k][sl] if k == 'pr' else np.nan_to_num(m[k][sl]) for m in M]).astype(dt_)      # the rain of a member that has none stays NaN (not zero)
    z5 = np.stack([m.get('z500', np.full_like(m['msl'], np.nan))[sl] for m in M]).astype(np.float16)
    t2 = np.stack([m.get('t2', np.full_like(m['msl'], np.nan))[sl] for m in M]).astype(np.float16)
    G = lambda k: np.stack([m['G'][k] if 'G' in m else np.full((len(LATG), len(LONG)), np.nan, np.float32) for m in M]).astype(np.float16)   # globe at 2°, for the indices
    np.savez(os.path.join(SCEN, f'f{f:03d}.npz'), ids=np.array(ids), msl=st('msl', np.float16), t850=st('t850', np.float16), pr=st('pr', np.float16), pt=st('pt', np.int8), z500=z5, t2=t2, sn=np.stack([m.get('sn', snow_pct(m['pt'], m.get('t2', np.full_like(m['msl'], np.nan))))[sl] for m in M]).round().astype(np.uint8),
             gmsl=G('msl'), gz5=G('z500'), gpr=G('pr'))
def kmedoids(D, k, w, it=50, init=None):
    n = len(D); med = [int(x) for x in init] if init is not None else [int(np.argmin((D * w).sum(1)))]
    while len(med) < k: med.append(int(np.argmax(np.min(D[:, med], 1) * w)))      # farthest-first start
    for _ in range(it):
        lab = np.argmin(D[:, med], 1); new = []
        for j in range(k):
            x = np.where(lab == j)[0]
            new.append(int(x[np.argmin((D[np.ix_(x, x)] * w[x]).sum(1))]) if len(x) else med[j])
        if new == med: break
        med = new
    return med, np.argmin(D[:, med], 1)
HEMI = os.environ.get('MV_HEMI', 'nh')    # which hemisphere's indices choose the scenarios: nh, sh or all (tropics included)
HNAME = {'NAO': ('NAO positiva (correnti atlantiche forti)', 'NAO negativa (blocco sull\'Atlantico)', 'hPa'),
         'AO': ('AO positiva (vortice polare compatto)', 'AO negativa (aria polare verso le medie latitudini)', 'hPa'),
         'PNA': ('PNA positiva (dorsale sul Nord America occidentale)', 'PNA negativa (saccatura sul Nord America occidentale)', 'dam'),
         'ALEU': ('depressione delle Aleutine debole', 'depressione delle Aleutine profonda', 'hPa'),
         'SIB': ('anticiclone siberiano forte', 'anticiclone siberiano debole', 'hPa'),
         'SAM': ('SAM positiva (venti occidentali australi forti)', 'SAM negativa (venti occidentali australi deboli)', 'hPa'),
         'ITCZ': ('ITCZ più a nord', 'ITCZ più a sud', '°'),
         'MJOc': ('MJO con piogge sull\'Oceano Indiano e sull\'Africa', 'MJO con piogge sul Pacifico', ''), 'MJOs': ('MJO con piogge sul Continente marittimo', 'MJO con piogge sulle Americhe', '')}
def hemi_indices(files, ids, cyc, nh=True, sh=False, trop=None):
    """indices per member, mean over the run (steps >= 72 h weigh twice): returns (names, matrix members x indices) or None"""
    LA, LO = np.meshgrid(LATG, LONG, indexing='ij'); cw = np.cos(np.radians(LA))
    box = lambda A, a0, a1, o0, o1: np.nanmean(np.where((LA >= a0) & (LA <= a1) & (((LO - o0) % 360) <= ((o1 - o0) % 360)), A, np.nan).reshape(A.shape[0], -1), 1)
    zm = lambda A, a0, a1: np.nansum((A * cw * ((LA >= a0) & (LA <= a1))).reshape(A.shape[0], -1), 1) / np.sum(cw * ((LA >= a0) & (LA <= a1)))
    pt = lambda A, la, lo: A[:, int(np.argmin(np.abs(LATG - la))), int(np.argmin(np.abs(LONG - lo)))]
    acc, wsum = None, 0.0
    for fn in files:
        z = np.load(fn)
        if 'gmsl' not in z.files: return None
        pos = {v: i for i, v in enumerate(z['ids'].tolist())}; ix = [pos[v] for v in ids]
        P, Z, R_ = (z[k][ix].astype(np.float32) for k in ('gmsl', 'gz5', 'gpr'))
        if np.isnan(R_).any() and np.isfinite(R_).any(): R_ = np.where(np.isfinite(R_), R_, np.nanmean(R_, 0))     # a member without a rain value takes the mean of the others (neutral for the indices), not zero
        if np.isnan(P).mean() > 0.2: return None
        I = {}
        if nh:
            I['NAO'] = box(P, 36, 40, -28, -20) - box(P, 62, 66, -24, -16)
            I['AO'] = zm(P, 35, 45) - zm(P, 60, 76)
            I['PNA'] = 0.25 * (pt(Z, 20, -160) - pt(Z, 44, -166) + pt(Z, 54, -116) - pt(Z, 30, -84))
            I['ALEU'] = box(P, 45, 60, 170, -150); I['SIB'] = box(P, 40, 64, 80, 120)
        if sh: I['SAM'] = zm(P, -44, -36) - zm(P, -68, -60)
        if (HEMI == 'all') if trop is None else trop:
            tr = (LA >= -20) & (LA <= 20); w_ = np.where(tr, np.nan_to_num(R_), 0) * cw; I['ITCZ'] = (w_ * LA).reshape(len(ix), -1).sum(1) / np.maximum(w_.reshape(len(ix), -1).sum(1), 1e-6)
            band = np.nanmean(np.where((LA >= -15) & (LA <= 15), np.nan_to_num(R_), np.nan), 1); ang = np.radians(LONG)
            I['MJOc'] = (band * np.cos(ang - np.radians(70))).mean(1); I['MJOs'] = (band * np.sin(ang - np.radians(70))).mean(1)
        f = int(os.path.basename(fn)[1:4]); w = 2.0 if f >= 72 else 1.0
        V = np.stack([I[k] for k in I], 1); acc = V * w if acc is None else acc + V * w; wsum += w
    if acc is None: return None
    V = acc / wsum; names = list(I)
    good = np.isfinite(V).all(0)
    return [n for n, g in zip(names, good) if g], np.nan_to_num(V[:, good])
def scenarios(cyc, steps):
    files = [os.path.join(SCEN, f'f{f:03d}.npz') for f in steps if os.path.exists(os.path.join(SCEN, f'f{f:03d}.npz'))]
    if len(files) < SC_MIN: log('scenari: troppi pochi passi'); return []
    common = None
    for fn in files:
        ids = set(np.load(fn)['ids'].tolist()); common = ids if common is None else common & ids
    ids = sorted(common); n = len(ids); log('scenari: membri presenti in tutti i passi', n)
    if n < 20: return []
    sl = sl_of(DOM['eu']); cw = np.cos(np.radians(LAT[sl[0]][::SC_SUB]))[:, None]; cw = cw / cw.mean()
    Dt = np.zeros((n, n)); MM = None; nea = 0
    for fn in files:
        z = np.load(fn); pos = {v: i for i, v in enumerate(z['ids'].tolist())}; ix = [pos[v] for v in ids]
        if int(os.path.basename(fn)[1:4]) >= 96:                       # mean pressure of each member over days 4-10 (where the scenarios part ways)
            P_ = z['msl'][ix].astype(np.float32); MM = P_ if MM is None else MM + P_; nea += 1
        for k, wk in (('msl', 1.0), ('t850', 0.6)):
            X = (z[k][ix][:, ::SC_SUB, ::SC_SUB].astype(np.float32) * np.sqrt(cw)[None]).reshape(n, -1)
            G = X @ X.T; q = np.diag(G); d = np.sqrt(np.maximum(q[:, None] + q[None, :] - 2 * G, 0) / X.shape[1])
            Dt += wk * d / max(np.median(d[np.triu_indices(n, 1)]), 1e-6)
    sysw = {s: sum(1 for v in ids if v.startswith(s)) for s in ('GEFS', 'ENS', 'AIFS')}; ns = sum(1 for v in sysw.values() if v)
    w = np.array([1 / (ns * sysw[v.split()[0]]) for v in ids])
    # members that go their own way are left out (like in the consensus), then 1, 2 or 3 groups: one more group only if it explains the spread much better
    m0 = int(np.argmin((Dt * w).sum(1))); d0 = Dt[:, m0]; q1, q3 = np.percentile(d0, [25, 75]); ok = np.where(d0 <= q3 + 1.5 * (q3 - q1))[0]
    Dk, wk = Dt[np.ix_(ok, ok)], w[ok] / w[ok].sum(); rng = np.random.default_rng(0)
    def best(k):
        if k == 1: m = int(np.argmin((Dk * wk).sum(1))); return [m], np.zeros(len(ok), int), float((Dk[:, m] * wk).sum())
        res = []
        for t in range(25):
            med, lab = kmedoids(Dk, k, wk, init=list(rng.choice(len(ok), k, replace=False)) if t else None); res.append((float((Dk[np.arange(len(ok)), np.array(med)[lab]] * wk).sum()), med, lab))
        c, med, lab = min(res, key=lambda r: r[0]); return med, lab, c
    # Which large-scale pattern do the members disagree on? Not a local quantity (the pressure over Italy) but hemispheric "strategic" indices,
    # the same for every area of the hemisphere, from the whole globe at 2° over days 1-10 (days 4-10 count twice, where the members part ways):
    #   NAO (Azores minus Iceland), AO (pressure 35-45°N minus 60-75°N: strong or weak polar vortex), PNA (four 500 hPa centres), depth of the
    #   Aleutian low, strength of the Siberian high, SAM (40°S minus 65°S), latitude of the ITCZ (rain centroid 20°S-20°N), MJO (where the
    #   tropical rain is gathered: wave-1 of the 15°S-15°N rain, two components).
    # The members (outliers left out) are scored on the leading pattern of these standardized indices; split in thirds along it, the MV scenario is
    # the most representative member of the middle third, the alternatives those of the upper and lower thirds.
    if len(ok) < 12:
        m1 = ok[best(1)[0][0]]; log('scenari: solo lo scenario principale'); return [dict(id=ids[m1])]
    H = hemi_indices(files, ids, cyc, nh=HEMI != 'sh', sh=HEMI != 'nh')
    if H is None:
        m1 = ok[best(1)[0][0]]; log('scenari: indici emisferici non disponibili'); return [dict(id=ids[m1])]
    names, V = H; Vk = V[ok]; mu = np.average(Vk, 0, wk); sd = np.sqrt(np.average((Vk - mu) ** 2, 0, wk)); Zs = (Vk - mu) / np.where(sd > 1e-9, sd, 1)
    U_, S_, Vt = np.linalg.svd(Zs * np.sqrt(wk)[:, None], full_matrices=False); load = Vt[0]; pc = Zs @ load
    j = int(np.argmax(np.abs(load))); key = names[j]
    if load[j] < 0: pc, load = -pc, -load        # the dominant index grows with the score
    order = np.argsort(pc); thirds = [order[:len(ok) // 3], order[len(ok) // 3: 2 * len(ok) // 3], order[2 * len(ok) // 3:]]
    def medoid(sub): sub = np.array(sub); return int(ok[sub[np.argmin((Dk[np.ix_(sub, sub)] * wk[sub]).sum(1))]])
    lo_m, mid_m, hi_m = medoid(thirds[0]), medoid(thirds[1]), medoid(thirds[2]); pn, nn, unit = HNAME[key]
    vj = lambda m_: float(V[m_, j]); sg = lambda d: (f'{d:+.0f}' if abs(d) >= 1 else f'{d:+.1f}').replace('-', '−').replace('.', ',')
    out = [dict(id=ids[mid_m], idx=key), dict(id=ids[hi_m], name=f'Alternativa {pn}' + (f' · {sg(vj(hi_m) - vj(mid_m))} {unit}' if unit else '')),
           dict(id=ids[lo_m], name=f'Alternativa {nn}' + (f' · {sg(vj(lo_m) - vj(mid_m))} {unit}' if unit else ''))]
    log('scenari: pesi del primo modo sugli indici', {n_: round(float(l_), 2) for n_, l_ in zip(names, load)}, '→', key, '· varianza', round(float(S_[0] ** 2 / (S_ ** 2).sum()), 2))
    b = mv_official(cyc, files, ids)
    if b is not None:
        out = [dict(id=ids[b], idx=key, name='Membro ufficiale MVFS')] + [o for o in out[1:] if o['id'] != ids[b]]
    log('scenari:', [o['id'] for o in out]); return out
def pressure_gap(cyc, files, ids, days=(72, 96, 120, 144, 168)):
    """How far each member is, in sea level pressure at days 3-7, from the mean of all (each system weighs the same), over Europe and over the Mediterranean.
    Proof (31 December 2026, one member kept for the whole run, 72 runs for each winter): with this beside the 850 hPa temperature the pressure error at days 3-7 falls
    by 6-10% in winter 2025-26 and by 7-9% in winter 2024-25, with the temperature error unchanged (3, 5, 7 days: 1.28 1.94 2.85 -> 1.29 1.92 2.92 °C)."""
    sl = sl_of(DOM['eu']); Y, X = np.meshgrid(LAT[sl[0]], LON[sl[1]], indexing='ij'); cw = np.cos(np.radians(Y)); R = [cw * ((Y >= a) & (Y <= b) & (X >= c) & (X <= d)) for a, b, c, d in ((35, 70, -12, 36), (34, 46, -4, 28))]
    sy = np.array([v.split()[0] for v in ids]); w = np.array([1 / (sy == v).sum() for v in sy]); w /= w.sum(); acc, n = np.zeros(len(ids)), 0
    for fn in files:
        f = int(os.path.basename(fn)[1:4])
        if f not in days: continue
        z = np.load(fn); pos = {v: i for i, v in enumerate(z['ids'].tolist())}; P = z['msl'][[pos[v] for v in ids]].astype(np.float32)
        if not np.isfinite(P).all(): continue
        d = (P - np.tensordot(w, P, 1)) ** 2; n += 1
        for r in R: e = (d * r).sum((1, 2)) / r.sum(); acc += e / max(float(np.median(e)), 1e-9) * np.exp(-(f / 24 - 1) / 5)
    return acc if n >= 3 else None
def pick_score(t, p):
    """temperature (distance from the red line) and pressure (distance from the mean of the members), the same weight; without the pressure the temperature alone, as before"""
    t = t / max(float(np.median(t)), 1e-9); return t if p is None else t + p / max(float(np.median(p)), 1e-9)
def mv_official(cyc, files, ids):
    """The physical member (GEFS, ECMWF ENS or AIFS) closest to the official MV member: its daily 850 hPa temperature at the MV reference
    points, days 1-10 (the first days weigh most). Its maps are the map of the official MV member, so line and map tell the same story."""
    try:
        from PIL import Image
        root = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); S = json.load(open(os.path.join(root, 'data', 'mv.json')))['spag']
        if not isinstance(S.get('main'), int) or not S.get('mainA'): return None
        T = np.array(Image.open(os.path.join(root, S['t8']['file']))).astype(np.float32) * S['t8']['scale'] + S['t8']['off']
        n, k = S['n'], S['main']; d0 = dt.date.fromisoformat(S['mainA']['d0']); pts = S['pts']
        sl = sl_of(DOM['eu']); la, lo = LAT[sl[0]], LON[sl[1]]
        P = [(j, int(np.argmin(np.abs(la - p[1]))), int(np.argmin(np.abs(lo - p[0])))) for j, p in enumerate(pts) if la.min() <= p[1] <= la.max() and lo.min() <= p[0] <= lo.max()]
        if len(P) < 6: return None
        acc, wsum = np.zeros(len(ids)), 0.0; byday = {}
        for fn in files:
            f = int(os.path.basename(fn)[1:4]); day = (cyc + dt.timedelta(hours=f - 3)).date(); byday.setdefault(day, []).append(fn)
        for day, fl in sorted(byday.items()):
            di = (day - d0).days; lead = (day - cyc.date()).days
            if di < 0 or di >= T.shape[1] or lead < 1 or lead > 10 or len(fl) < 3: continue
            M = None
            for fn in fl:
                z = np.load(fn); pos = {v: i for i, v in enumerate(z['ids'].tolist())}; ix = [pos[v] for v in ids]
                X = np.stack([z['t850'][ix][:, a_, b_].astype(np.float32) for _, a_, b_ in P], 1); M = X if M is None else M + X
            M /= len(fl); ref = np.array([T[j * n + k, di] for j, _, _ in P]); w = np.exp(-(lead - 1) / 5)
            acc += w * np.nanmean((M - ref[None, :]) ** 2, 1); wsum += w
        if not wsum: return None
        old = int(np.argmin(acc)); score = pick_score(acc, pressure_gap(cyc, files, ids)); b = int(np.argmin(score)); log('membro ufficiale: con la sola temperatura', ids[old], '· con la pressione', ids[b])
        gap = round(float(np.sqrt(acc[b] / wsum)), 2); OFF.update(id=ids[b], gap=gap)
        log('membro ufficiale MV: il membro fisico più vicino è', ids[b], '· scarto medio', gap, '°C'); return b
    except Exception as e: log('membro ufficiale MV non abbinato', repr(e)[:120]); return None
def draw_scenarios(cyc, steps, SC):
    if not SC: return []
    sl = sl_of(DOM['eu']); la, lo = LAT[sl[0]], LON[sl[1]]
    def fields(fn, mid):
        z = np.load(fn); i = z['ids'].tolist().index(mid); pt = z['pt'][i]
        return dict(lat=la, lon=lo, msl=z['msl'][i].astype(np.float32), t850=z['t850'][i].astype(np.float32), prate=z['pr'][i].astype(np.float32), z500=z['z500'][i].astype(np.float32) if 'z500' in z.files else np.full(z['msl'][i].shape, np.nan, np.float32), t2=z['t2'][i].astype(np.float32) if 't2' in z.files else np.full(z['msl'][i].shape, np.nan, np.float32),
                    crain=(pt == 1) * 1.0, csnow=(pt == 2) * 1.0, cicep=(pt == 3) * 1.0, cfrzr=(pt == 4) * 1.0)
    # names: the alternatives by where their pressure (mean of the last 6 days) differs most from the MV scenario
    late = [f for f in steps if f >= 96 and os.path.exists(os.path.join(SCEN, f'f{f:03d}.npz'))]
    mean_msl = lambda mid: np.mean([fields(os.path.join(SCEN, f'f{f:03d}.npz'), mid)['msl'] for f in late], 0)
    M0 = mean_msl(SC[0]['id']) if late else None
    used = set()
    for j, S in enumerate(SC):
        if S.get('name'): continue
        if j == 0 or not late: S['name'] = 'Membro ufficiale MVFS' if j == 0 else f'Alternativa {j}'; continue
        Mj = mean_msl(S['id']); nm = fam_name({'msl': Mj}, {'msl': M0}, sl, 'eu')
        if nm in used and j >= 2: nm = fam_name({'msl': Mj}, {'msl': mean_msl(SC[1]['id'])}, sl, 'eu')     # two alternatives that differ from the MV scenario in the same place: name it by what sets it apart from the first one
        used.add(nm); S['name'] = f'Alternativa {j} · {nm}'
    # day by day over Italy, for the plain-words summary in the app: rain per area, pressure, cold air at 850 hPa
    ZB = {'al Nord': (44, 47, 6.6, 14), 'al Centro': (41.6, 44, 10, 14.5), 'al Sud': (37.9, 41.6, 14, 18.6), 'in Sicilia': (36.6, 38.3, 12.4, 15.7), 'in Sardegna': (38.8, 41.3, 8.1, 9.9)}
    bxs = {z: (slice(np.searchsorted(la, a0), np.searchsorted(la, a1, 'right')), slice(np.searchsorted(lo, o0), np.searchsorted(lo, o1, 'right'))) if la[0] < la[-1] else
              (slice(np.searchsorted(-la, -a1), np.searchsorted(-la, -a0, 'right')), slice(np.searchsorted(lo, o0), np.searchsorted(lo, o1, 'right'))) for z, (a0, a1, o0, o1) in ZB.items()}
    for j, S in enumerate(SC):
        days = {}
        for f in steps:
            fn = os.path.join(SCEN, f'f{f:03d}.npz')
            if not os.path.exists(fn): continue
            day = (cyc + dt.timedelta(hours=f - 3 + 1)).strftime('%Y-%m-%d'); D = fields(fn, S['id']); a = days.setdefault(day, {'r': {z: 0.0 for z in ZB}, 'p': [], 't': [], 'nr': 0})
            if np.isfinite(D['prate']).any():
                for z, b in bxs.items(): a['r'][z] += float(np.nanmean(D['prate'][b])) * 6
            else: a['nr'] += 1                                   # this member has no rain value for these 6 hours: the day's total is of the other steps only, and the count goes with it
            a['p'].append(float(np.nanmean(np.concatenate([D['msl'][b].ravel() for b in bxs.values()])))); a['t'].append(float(np.nanmean(np.concatenate([D['t850'][b].ravel() for b in bxs.values()]))))
        S['days'] = [[d, {z: round(v, 1) for z, v in a['r'].items()}, round(float(np.mean(a['p'])), 1), round(float(np.mean(a['t'])), 1)] + ([a['nr']] if a['nr'] else []) for d, a in sorted(days.items()) if len(a['p']) >= 3]   # a fifth value, when present: the 6-hour steps of that day without a rain value
    for f in steps:
        fn = os.path.join(SCEN, f'f{f:03d}.npz')
        if not os.path.exists(fn): continue
        valid = cyc + dt.timedelta(hours=f)
        for j, S in enumerate(SC):
            D = fields(fn, S['id']); title = head(valid, cyc, f, f'MVFS Standard · {S["name"]}', acc=6)
            cr = member_credit(S['id']) + rain_note(D)
            for a in ('eu', 'it', 'med', 'naf'):
                draw(D, a, title, os.path.join(OUT, f'sc{j}_{a}_{f:03d}.png'), smooth=1.0 if a == 'it' else 1.4, credit=cr)
                draw(D, a, title, os.path.join(OUT, f'sc{j}_{a}_{f:03d}_t.png'), mode='t850', smooth=1.0 if a == 'it' else 1.4, credit=cr)
                if np.isfinite(D['z500']).mean() > 0.8: draw(D, a, title, os.path.join(OUT, f'sc{j}_{a}_{f:03d}_zt.png'), mode='zt', smooth=1.0 if a == 'it' else 1.4, credit=cr)
                draw(D, a, '', os.path.join(OUT, f'sc{j}_{a}_{f:03d}_fr.png'), mode='fronts', smooth=1.0 if a == 'it' else 1.4)
                if np.isfinite(D['t2']).mean() > 0.8: draw(D, a, title, os.path.join(OUT, f'sc{j}_{a}_{f:03d}_2.png'), mode='t2m', smooth=1.0 if a == 'it' else 1.4, credit=cr)
                if np.isfinite(D['z500']).mean() > 0.9:
                    zc = zclim(valid, la, lo)
                    if zc is not None: D['z5a'] = D['z500'] - zc
                    draw(D, a, title, os.path.join(OUT, f'sc{j}_{a}_{f:03d}_z.png'), mode='z500', smooth=1.0 if a == 'it' else 1.4, credit=cr)
        jobs_wait(); log('scenari disegnati', f)
    return [dict(k=f'sc{j}', name=S['name'], days=S.get('days', [])) for j, S in enumerate(SC)]
# ---------------- European weather regimes, day by day: share of the members (each system weighing the same) whose 500 hPa anomaly
# looks most like one of the four classic Euro-Atlantic patterns (correlation >= 0.35), otherwise "no clear regime"
REGS = {'nao+': [(-15, 42, 18, 8, 1), (-25, 65, 18, 7, -1)], 'nao-': [(-15, 42, 18, 8, -1), (-25, 65, 18, 7, 1)],
        'bl': [(15, 62, 15, 7, 1), (-25, 42, 15, 8, -0.6)], 'ar': [(-25, 55, 12, 8, 1), (25, 55, 12, 8, -0.8)]}
def regimes(cyc, steps):
    files = [(f, os.path.join(SCEN, f'f{f:03d}.npz')) for f in steps if os.path.exists(os.path.join(SCEN, f'f{f:03d}.npz'))]
    if not files: return None
    sl = sl_of(DOM['eu']); la, lo = LAT[sl[0]][::4], LON[sl[1]][::4]; LA, LO = np.meshgrid(la, lo, indexing='ij'); dom = (LA >= 30)
    cw = np.where(dom, np.cos(np.radians(LA)), 0); cw = cw / cw.sum()
    P = {k: sum(a * np.exp(-((LO - x) / sx) ** 2 - ((LA - y) / sy) ** 2) for x, y, sx, sy, a in v) for k, v in REGS.items()}
    P = {k: (v - (v * cw).sum()) / np.sqrt((((v - (v * cw).sum()) ** 2) * cw).sum()) for k, v in P.items()}
    days = {}
    for f, fn in files:
        z = np.load(fn)
        if 'z500' not in z.files: continue
        valid = cyc + dt.timedelta(hours=f); zc = zclim(valid, la, lo)
        if zc is None: return None
        ids = z['ids'].tolist(); sysn = {s_: sum(1 for v in ids if v.startswith(s_)) for s_ in ('GEFS', 'ENS', 'AIFS')}; ns = sum(1 for v in sysn.values() if v)
        acc = {k: 0.0 for k in list(REGS) + ['no']}; tw = 0.0
        for i, mid in enumerate(ids):
            Z = z['z500'][i][::4, ::4].astype(np.float32)
            if not np.isfinite(Z).all(): continue
            A = Z - zc; A = A - (A * cw).sum(); sd = np.sqrt(((A ** 2) * cw).sum())
            w = 1 / (ns * sysn[mid.split()[0]]); tw += w
            if sd < 3: acc['no'] += w; continue                       # anomalies too weak for any regime
            c = {k: float((A * v * cw).sum() / sd) for k, v in P.items()}; k = max(c, key=c.get)
            acc[k if c[k] >= 0.35 else 'no'] += w
        if tw == 0: continue
        d = (valid + dt.timedelta(hours=1)).strftime('%Y-%m-%d'); D = days.setdefault(d, {k: [] for k in acc})
        for k in acc: D[k].append(acc[k] / tw)
    ks = sorted(days)
    out = {'days': ks, 'p': {k: [round(float(np.mean(days[d][k])) * 100) for d in ks] for k in list(REGS) + ['no']}}
    log('regimi', {d: max(out['p'], key=lambda k: out['p'][k][i]) for i, d in enumerate(ks)}); return out
def scenarios_world(cyc, steps):
    """world areas: one set of scenarios per group of areas (northern extratropics, southern extratropics, tropics), chosen with that group's indices;
    the same members are used for every area of the group"""
    files = [os.path.join(SCEN, f'f{f:03d}.npz') for f in steps if os.path.exists(os.path.join(SCEN, f'f{f:03d}.npz'))]
    if len(files) < SC_MIN: return {}
    common = None
    for fn in files:
        x = set(np.load(fn)['ids'].tolist()); common = x if common is None else common & x
    ids = sorted(common); n = len(ids)
    if n < 20: return {}
    sysw = {s_: sum(1 for v in ids if v.startswith(s_)) for s_ in ('GEFS', 'ENS', 'AIFS')}; ns = sum(1 for v in sysw.values() if v)
    w = np.array([1 / (ns * sysw[v.split()[0]]) for v in ids]); LA = LATG[:, None] * np.ones(len(LONG)); out = {}
    for g, band, keys in (('nh', (20, 80), ('gmsl', 'gz5')), ('sh', (-80, -20), ('gmsl', 'gz5')), ('trop', (-25, 25), ('gmsl', 'gpr'))):
        if not any(AREAS[a].get('g') == g for a in WAREAS): continue
        msk = (LA >= band[0]) & (LA <= band[1]); cw = np.where(msk, np.cos(np.radians(LA)), 0); cw = cw / cw.sum(); Dt = np.zeros((n, n))
        for fn in files:
            z = np.load(fn); pos = {v: i for i, v in enumerate(z['ids'].tolist())}; ix = [pos[v] for v in ids]
            for k in keys:
                A_ = z[k][ix].astype(np.float32)
                if k == 'gpr' and np.isnan(A_).any() and np.isfinite(A_).any(): A_ = np.where(np.isfinite(A_), A_, np.nanmean(A_, 0))   # no rain value: the mean of the others, so that it does not count as a dry member
                X = (np.nan_to_num(A_) * np.sqrt(cw)[None]).reshape(n, -1)
                Gm = X @ X.T; q = np.diag(Gm); d = np.sqrt(np.maximum(q[:, None] + q[None, :] - 2 * Gm, 0))
                Dt += d / max(np.median(d[np.triu_indices(n, 1)]), 1e-6)
        m0 = int(np.argmin((Dt * w).sum(1))); d0 = Dt[:, m0]; q1, q3 = np.percentile(d0, [25, 75]); ok = np.where(d0 <= q3 + 1.5 * (q3 - q1))[0]
        Dk, wk = Dt[np.ix_(ok, ok)], w[ok] / w[ok].sum()
        def medoid(sub): sub = np.array(sub); return int(ok[sub[np.argmin((Dk[np.ix_(sub, sub)] * wk[sub]).sum(1))]])
        H = hemi_indices(files, ids, cyc, nh=g == 'nh', sh=g == 'sh', trop=g == 'trop')
        if H is None or len(ok) < 12: out[g] = [dict(id=ids[medoid(range(len(ok)))], name='Scenario MVFS')]; continue
        names, V = H; Vk = V[ok]; mu = np.average(Vk, 0, wk); sd = np.sqrt(np.average((Vk - mu) ** 2, 0, wk)); Zs = (Vk - mu) / np.where(sd > 1e-9, sd, 1)
        U_, S_, Vt = np.linalg.svd(Zs * np.sqrt(wk)[:, None], full_matrices=False); load = Vt[0]; pc = Zs @ load; j = int(np.argmax(np.abs(load))); key = names[j]
        if load[j] < 0: pc = -pc
        order = np.argsort(pc); th = [order[:len(ok) // 3], order[len(ok) // 3: 2 * len(ok) // 3], order[2 * len(ok) // 3:]]
        lo_m, mid_m, hi_m = medoid(th[0]), medoid(th[1]), medoid(th[2]); pn, nn, _ = HNAME[key]
        out[g] = [dict(id=ids[mid_m], name='Scenario MVFS', idx=key), dict(id=ids[hi_m], name=f'Alternativa {pn}'), dict(id=ids[lo_m], name=f'Alternativa {nn}')]
        log('scenari', g, '→', key, {n_: round(float(l_), 2) for n_, l_ in zip(names, load)}, [o['id'] for o in out[g]])
    return out
def member_fields(cyc, f, mid, prev):
    """one member at one step, fetched again (main grid only): GEFS gecNN/gepNN, ECMWF ENS n, AIFS n"""
    sys_, num = mid.split()
    if sys_ == 'GEFS':
        o = gefs_member(cyc, num, f); oo = {k: (v[0] if isinstance(v, tuple) else v) for k, v in o.items()}
        return gefs_one(oo, num, f, prev) if 'msl' in oo and 't850' in oo else None
    kind = 'ifs' if sys_ == 'ENS' else 'aifs'
    L = [json.loads(l) for l in ens_get(cyc, f, kind, 'index', rounds=3).decode().strip().split('\n')]
    L = [x for x in L if x.get('type') == 'pf' and str(x.get('number')) == num and (x.get('levtype'), x.get('param'), x.get('levelist', '')) in WANT]
    o = {}
    for x in L:
        try: g = ens_get(cyc, f, kind, 'grib2', (x['_offset'], x['_offset'] + x['_length'] - 1), rounds=3)
        except Exception: continue
        tmp = f"/tmp/ensm_{f}_{num}_{x['param']}.grb"; open(tmp, 'wb').write(g)
        o[x['param']] = next(grib_fields(tmp))[1][0]; os.remove(tmp)
    if not all(k in o for k in ('msl', '2t', 't')): return None
    pr = rain6(prev, 'tp', o['tp'] * (1000 if kind == 'ifs' else 1), f) if 'tp' in o else None; sh = snow_share(rain6(prev, 'sf', o['sf'] * (1000 if kind == 'ifs' else 1), f), pr) if 'sf' in o else None; nr = pr is None; pr = no_rain(o['msl']) if nr else pr
    t8 = o['t'] - 273.15; t2 = o['2t'] - 273.15
    z5 = o['gh'] / 10 if o.get('gh') is not None else o['z'] / 98.0665 if o.get('z') is not None else np.full_like(o['msl'], np.nan)
    return dict(msl=o['msl'] / 100, t850=t8, pr=pr, pt=ens_ptype(t8, t2, sh), z500=z5, nr=nr)
def draw_scenarios_world(cyc, steps, SCW):
    """second pass: the chosen members are downloaded again step by step and drawn for every area of their group"""
    want = sorted({S['id'] for SC in SCW.values() for S in SC}); prev = {m: {} for m in want}
    if not want: return {}
    log('scenari: seconda passata per', want)
    for f in steps:
        valid = cyc + dt.timedelta(hours=f); got = {}
        with cf.ThreadPoolExecutor(min(9, len(want))) as ex:
            fut = {ex.submit(member_fields, cyc, f, m, prev[m]): m for m in want}
            for fu in cf.as_completed(fut):
                try: got[fut[fu]] = fu.result()
                except Exception as e: log('scenario: membro non scaricato', fut[fu], f, str(e)[:80])
        for g, SC in SCW.items():
            for j, S in enumerate(SC):
                Mf = got.get(S['id'])
                if Mf is None: continue
                for a in [a for a in WAREAS if AREAS[a].get('g') == g]:
                    sl = sl_of(DOM[a]); pt = Mf['pt'][sl]
                    D = dict(lat=LAT[sl[0]], lon=lon_of(sl), msl=Mf['msl'][sl], t850=Mf['t850'][sl], prate=Mf['pr'][sl], z500=Mf['z500'][sl],
                             crain=(pt == 1) * 1.0, csnow=(pt == 2) * 1.0, cicep=(pt == 3) * 1.0, cfrzr=(pt == 4) * 1.0)
                    title = head(valid, cyc, f, f'MVFS Standard · {S["name"]}', acc=6); cr = member_credit(S['id']) + rain_note(D)
                    if AREAS[a].get('polar'):
                        draw_polar(D, dict(title, place='Polo Sud'), os.path.join(OUT, f'sc{j}_{a}_{f:03d}.png'), credit=cr, south=True)
                        draw_polar(D, dict(title, place='Polo Sud'), os.path.join(OUT, f'sc{j}_{a}_{f:03d}_t.png'), credit=cr, mode='t850', south=True); continue
                    draw(D, a, title, os.path.join(OUT, f'sc{j}_{a}_{f:03d}.png'), smooth=1.0, credit=cr)
                    draw(D, a, title, os.path.join(OUT, f'sc{j}_{a}_{f:03d}_t.png'), mode='t850', smooth=1.0, credit=cr)
                    if np.isfinite(D['z500']).mean() > 0.8: draw(D, a, title, os.path.join(OUT, f'sc{j}_{a}_{f:03d}_zt.png'), mode='zt', smooth=1.0, credit=cr)
                    draw(D, a, '', os.path.join(OUT, f'sc{j}_{a}_{f:03d}_fr.png'), mode='fronts', smooth=1.0)
        jobs_wait(); log('scenari disegnati', f)
    return {g: [dict(k=f'sc{j}', name=S['name']) for j, S in enumerate(SC)] for g, SC in SCW.items()}
# ---------------- the official MV member to the end of its run (16 days for GEFS, 15 for ECMWF ENS and AIFS)
# Only this one member is downloaded again, by byte ranges, on the steps the consensus does not have: every 6 h from +246 h to the end of
# the run, and the in-between 3-hourly steps up to +144 h where the system gives them (GEFS and ECMWF ENS; AIFS has 6-hourly output only:
# nothing is interpolated). Maps for Europe, Italy and the Mediterranean only (T850 + 500 hPa, pressure and precipitation, T850).
# It runs after the main index is written, inside a time limit, and whatever goes wrong here leaves the main run as it is.
OFF = {}                                                    # id and mean gap (°C) of the member, set by mv_official()
OFF_MAX = float(os.environ.get('MV_OFF_MIN', '15')) * 60    # seconds allowed for this extra part: what is ready by then is published
OFF_END = {'GEFS': 384, 'ENS': 360, 'AIFS': 360}; OFF_3H = {'GEFS': 144, 'ENS': 144, 'AIFS': 0}
def off_steps(sys_):
    """the steps one member really has in the open data: 3-hourly to +144 h (not AIFS), then 6-hourly to the end of the run"""
    if os.environ.get('MV_OFF_STEPS'): return [int(x) for x in os.environ['MV_OFF_STEPS'].split(',')]      # a trial with a few steps
    h3 = OFF_3H.get(sys_, 0); return list(range(3, h3 + 1, 3)) + list(range(h3 + 6, OFF_END.get(sys_, 240) + 1, 6))
def get_soft(url, rng=None, until=None, tries=3):
    """a patient download for the extra part: on 503/429/time-outs it waits 5, then 15 s (or what the server asks, up to 60 s), then tries the next mirror, and never past the time limit"""
    import urllib.error, random
    for k in range(tries):
        wait = 5 * 3 ** k + random.uniform(0, 2)
        try:
            h = dict(UA); h.update({'Range': f'bytes={rng[0]}-{rng[1]}'} if rng else {})
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=30) as r: return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (400, 401, 403, 404, 410, 416): raise Gone(f'HTTP {e.code}')
            err = e
            try: wait = max(wait, min(60.0, float(e.headers.get('Retry-After'))))
            except Exception: pass
        except Exception as e: err = e
        if k == tries - 1 or (until and time.time() + wait > until): raise err
        log('  riprovo tra', round(wait), 's:', str(err)[:60]); time.sleep(wait)
def off_bases(kind):
    """ECMWF mirrors to try, the one that worked last first (AIFS ENS: ECMWF's own server first, as in the main run)"""
    B = list(MIRRORS.get(kind) or ENS_BASES)        # the servers found to carry this run, when the main part has checked them
    k = OFF.get('base_' + kind); return ([k] if k else []) + [b for b in B if b != k]
def off_ens(cyc, kind, num, f, want, get):
    """the fields `want` of one ECMWF member at one step: {param: field on the main grid}"""
    last = None
    for base in off_bases(kind):
        try:
            L = [json.loads(l) for l in get(ens_url(base, cyc, f, 'index', kind)).decode().strip().split('\n')]
            L = [x for x in L if x.get('type') == 'pf' and str(x.get('number')) == num and (x.get('levtype'), x.get('param'), x.get('levelist', '')) in want]
            url = ens_url(base, cyc, f, 'grib2', kind)
            def one(x):
                g = get(url, (x['_offset'], x['_offset'] + x['_length'] - 1)); nm = 't500' if (x['param'], x.get('levelist')) == ('t', '500') else x['param']; tmp = f"/tmp/off_{f}_{nm}.grb"; open(tmp, 'wb').write(g)
                a = next(grib_fields(tmp))[1][0]; os.remove(tmp); return nm, a
            with cf.ThreadPoolExecutor(3) as ex: o = dict(ex.map(one, L))      # three connections at a time: gentle on the server (the main run uses 32)
            OFF['base_' + kind] = base; return o
        except Exception as e: last = e
    raise last or Gone('nessun server ECMWF')
def off_fetch(cyc, mid, f, tpc, get):
    """the official member at one step, as draw() wants it (Europe), plus 'acc' = hours of the precipitation interval.
    GEFS: the accumulation of the file itself (3 h on the in-between steps, 6 h otherwise). ECMWF: total precipitation since the start of the
    run minus the one of the step before (3 or 6 h earlier), both real model output. No precipitation interval -> None (frame skipped)."""
    sys_, num = mid.split(); sl = sl_of(DOM['eu'])
    if sys_ == 'GEFS':
        o = {}; d, hh = cyc.strftime('%Y%m%d'), cyc.strftime('%H')
        if f <= 240:   # precipitation at 0.25° exists up to +240 h only
            try: gefs_fields(GEFS_URL_HI.format(d=d, h=hh, m=num, f=f), GV_HI, 'off', o, get)
            except Exception as e: log('  GEFS 0,25° manca a', f, str(e)[:60])
        gefs_fields(GEFS_URL.format(d=d, h=hh, m=num, f=f), (GV if 'apcp' in o else GV_LO) + WIND_G + [T5_G], 'off', o, get)
        o = {k: (v[0] if isinstance(v, tuple) else v) for k, v in o.items()}
        if 'msl' not in o or 't850' not in o or o.get('apcp') is None: return None
        try: a, b = (int(x) for x in o.get('apcp_desc', '').split(' ')[0].split('-'))      # '240-246 hour acc fcst'
        except Exception: return None
        if b != f or b - a not in (3, 6): return None
        M = gefs_one(dict(o, apcp=None), 'off', f, {}); pr = np.nan_to_num(o['apcp']) / (b - a); acc = b - a
        X = {'t2': M.get('t2'), **{k: o[k] for k in ('u10', 'v10', 'gust') if k in o}, **({'t500': o['t500'] - 273.15} if 't500' in o else {})}
    else:
        kind = 'ifs' if sys_ == 'ENS' else 'aifs'; o = off_ens(cyc, kind, num, f, WANT | WIND_E | {('pl', 't', '500')}, get)
        if not all(k in o for k in ('msl', '2t', 'tp', 't')): return None
        h = 3 if f <= OFF_3H[sys_] else 6; sc = 1000 if kind == 'ifs' else 1; tpc[f] = o['tp'] * sc          # ENS: metres; AIFS: mm
        if 'sf' in o: tpc['sf', f] = o['sf'] * sc
        if f - h not in tpc and f - h > 0:
            p = off_ens(cyc, kind, num, f - h, {('sfc', 'tp', ''), ('sfc', 'sf', '')}, get)
            if 'tp' not in p: return None
            tpc[f - h] = p['tp'] * sc
            if 'sf' in p: tpc['sf', f - h] = p['sf'] * sc
        pr = np.maximum(tpc[f] - tpc.get(f - h, 0), 0) / h; acc = h; s0 = tpc.get(('sf', f - h)) if f > h else 0
        sh = snow_share(np.maximum(tpc['sf', f] - s0, 0) / h, pr) if 'sf' in o and s0 is not None else None
        t8 = o['t'] - 273.15; t2 = o['2t'] - 273.15
        z5 = o['gh'] / 10 if o.get('gh') is not None else o['z'] / 98.0665 if o.get('z') is not None else np.full_like(o['msl'], np.nan)
        M = dict(msl=o['msl'] / 100, t850=t8, pt=ens_ptype(t8, t2, sh), z500=z5); gu = next((o[k] for k in ('10fg', '10fg3', '10fg6') if k in o), None)
        X = dict({'t2': t2}, **({'u10': o['10u'], 'v10': o['10v']} if '10u' in o and '10v' in o else {}), **({'gust': gu} if gu is not None else {}), **({'t500': o['t500'] - 273.15} if 't500' in o else {}))
    pt = M['pt'][sl]; X['sn'] = snow_pct(M['pt'], X['t2'] if X.get('t2') is not None else np.full_like(M['msl'], np.nan), None if sys_ == 'GEFS' else sh)
    return dict(lat=LAT[sl[0]], lon=LON[sl[1]], msl=M['msl'][sl].astype(np.float32), t850=M['t850'][sl].astype(np.float32), z500=M['z500'][sl].astype(np.float32), prate=pr[sl].astype(np.float32),
                crain=(pt == 1) * 1.0, csnow=(pt == 2) * 1.0, cicep=(pt == 3) * 1.0, cfrzr=(pt == 4) * 1.0, acc=acc, **{k: np.asarray(v)[sl].astype(np.float32) for k, v in X.items() if v is not None})
# ---------------- the VALUES of the official member, for the map drawn by the phone (OUT/offv/FFF_<field>.png and "val" in the key "off" of index.json)
# One small 8-bit greyscale PNG per field and step, so that the phone downloads only what the chosen layer needs (the wind layer: wind and pressure).
# Every field is on the 0.25° grid of this script (about 25 km) over its Europe box (25-72°N, 35°W-45°E: Europe, the Mediterranean and the northern edge
# of Africa), north at the top, west on the left. A file holds one or two "planes" of numbers, one under the other:
#   msl   pressure at sea level, hPa, steps of 0.1          2 bytes     z500  500 hPa height, dam, steps of 0.1      2 bytes
#   t850  850 hPa temperature, °C, steps of 0.1             2 bytes     t2    2 m temperature, °C, steps of 0.5      1 byte
#   sn    share of snow in it as the model computes it, %   1 byte (the dew point is already in it: the app only moves it with the true height)
#   pr    precipitation of the interval, mm                 1 byte      w     10 m wind: u then v, m/s, steps of 0.5 1 byte each
#   g     gust, m/s, steps of 0.5 (only if the member's model publishes it)       t5    500 hPa temperature, °C, steps of 0.5   1 byte
# value = off + step * n ('lin'); precipitation: value = (n / step) ** 2 ('sqrt': fine steps where it rains little). "No value": n = 0 for the 2-byte
# fields, 255 for the 1-byte ones. A 2-byte field is stored as the difference from what the three neighbours already written predict
# (left + above - above left), which turns a smooth field into small numbers: n' = zigzag(n - prediction), the plane of the low bytes, then the plane of
# the high bytes. val_unpack() is the way back, as the app does it.
VAL_FILES = {'msl': [('msl', 'hPa', 2, 0.1, 850.0, 'lin')], 'z500': [('z500', 'dam', 2, 0.1, 400.0, 'lin')], 't850': [('t850', '°C', 2, 0.1, -80.0, 'lin')], 't2': [('t2', '°C', 1, 0.5, -70.0, 'lin')], 'sn': [('sn', '%', 1, 1.0, 0.0, 'lin')],
             'pr': [('pr', 'mm', 1, 16.0, 0.0, 'sqrt')], 'w': [('u10', 'm/s', 1, 0.5, -63.5, 'lin'), ('v10', 'm/s', 1, 0.5, -63.5, 'lin')], 'g': [('gust', 'm/s', 1, 0.5, 0.0, 'lin')], 't5': [('t500', '°C', 2, 0.1, -80.0, 'lin')],
             'pp': [(f'pp{i}', '%', 1, 0.5, 0.0, 'lin') for i in range(5)]}
# pp: how many members out of 100 have at least PP_THR mm in the 6 hours that end at the step (each system weighs the same): one plane per threshold, so that the app can move the threshold with the relief
PP_THR = [0.3, 1.0, 2.0, 5.0, 10.0]
def prob_planes(z):
    a = z['pr'].astype(np.float32) * 6; S = np.array([str(i).split()[0] for i in z['ids'].tolist()]); out = {}; good = np.isfinite(a).reshape(len(a), -1).mean(1) > .9
    for i, thr in enumerate(PP_THR):
        P = [np.nanmean(np.where(np.isfinite(a[(S == s) & good]), a[(S == s) & good] >= thr, np.nan), 0) for s in sorted(set(S)) if ((S == s) & good).sum() >= 10]
        if not P: return {}
        out[f'pp{i}'] = (np.nanmean(P, 0) * 100).astype(np.float32)
    return out
def val_pack(group, F):
    """one file: the fields of `group` from F ({key: field on the Europe grid, SOUTH in the first row as everywhere in this script, NaN where unknown}), or None when one is missing"""
    P = []
    for k, unit, nb, step, off, code in VAL_FILES[group]:
        a = F.get(k)
        if a is None or not np.isfinite(a).any(): return None
        a = np.asarray(a, np.float64)[::-1]; ok = np.isfinite(a)
        n = np.round(np.sqrt(np.clip(np.where(ok, a, 0), 0, None)) * step) if code == 'sqrt' else np.round((np.where(ok, a, off) - off) / step)
        if nb == 1: P.append(np.where(ok, np.clip(n, 0, 254), 255).astype(np.uint8)); continue
        n = np.where(ok, np.clip(n, 1, 32767), 0).astype(np.int32); pr = np.zeros_like(n); pr[:, 1:] += n[:, :-1]; pr[1:, :] += n[:-1, :]; pr[1:, 1:] -= n[:-1, :-1]
        r = n - pr; z = np.where(r >= 0, 2 * r, -2 * r - 1) & 0xFFFF; P += [(z & 255).astype(np.uint8), (z >> 8).astype(np.uint8)]
    return np.vstack(P)
def val_unpack(group, A):
    """the way back: {key: field with the NORTH in the first row}"""
    out, row = {}, 0; ny = A.shape[0] // sum(q[2] for q in VAL_FILES[group])
    for k, unit, nb, step, off, code in VAL_FILES[group]:
        B = A[row:row + ny * nb].astype(np.int64); row += ny * nb
        if nb == 1: n = B.astype(np.float64); bad = B == 255
        else:
            z = B[:ny] | (B[ny:] << 8); r = np.where(z & 1, -((z + 1) >> 1), z >> 1); n = (np.cumsum(np.cumsum(r, 0), 1)) & 0xFFFF      # the sum of everything above and to the left undoes the prediction
            bad = n == 0; n = n.astype(np.float64)
        out[k] = np.where(bad, np.nan, (n / step) ** 2 if code == 'sqrt' else off + step * n)
    return out
VAL = {'frames': {}, 'bytes': 0}
def val_write(f, F, acc, lo=()):
    """one step of the official member as numbers; F as for val_pack, with 'prate' in mm/h over the last `acc` hours. lo: fields that come from the member
    files of the main run, kept in half precision (pressure in steps of 0.5 hPa, 500 hPa height of 0.5 dam): the app is told. Never stops the run"""
    try:
        from PIL import Image
        G = dict(F); os.makedirs(os.path.join(OUT, 'offv'), exist_ok=True); has, size = [], 0
        if G.get('prate') is not None and acc: G['pr'] = np.asarray(G['prate'], np.float64) * acc      # mm fallen in the interval
        for g in VAL_FILES:
            fn = os.path.join(OUT, 'offv', f'{f:03d}_{g}.png'); A = val_pack(g, G)
            if A is None:
                if os.path.exists(fn): os.remove(fn)
                continue
            Image.fromarray(A, 'L').save(fn + '.tmp', 'PNG', optimize=True); os.replace(fn + '.tmp', fn); has.append(g); size += os.path.getsize(fn)
        if 'msl' not in has: return False
        VAL['bytes'] += size - VAL['frames'].get(f, {}).get('bytes', 0); VAL['frames'][f] = dict({'acc': acc, 'has': has, 'bytes': size}, **({'lo': [k for k in lo if k in has]} if any(k in has for k in lo) else {})); return True
    except Exception as e: log('  valori del passo', f, 'non scritti:', repr(e)[:90]); return False
def val_drop(f):
    fr = VAL['frames'].pop(f, None)
    if fr: VAL['bytes'] -= fr['bytes']
    for g in VAL_FILES:
        try: os.remove(os.path.join(OUT, 'offv', f'{f:03d}_{g}.png'))
        except OSError: pass
def val_index(mid):
    """what the app needs to read the pictures; None when no step was written"""
    if not VAL['frames']: return None
    sl = sl_of(DOM['eu']); la, lo = LAT[sl[0]], LON[sl[1]]; fr = VAL['frames']; wind = sum(1 for x in fr.values() if 'w' in x['has']); gust = sum(1 for x in fr.values() if 'g' in x['has'])
    return {'v': 2, 'dir': 'offv', 'name': '{FFF}_{field}.png', 'nx': len(lo), 'ny': len(la), 'lat1': float(la[-1]), 'lon0': float(lo[0]), 'd': 0.25, 'grid': '0.25° (circa 25 km)',
            'files': {g: [dict(k=k, unit=unit, bytes=nb, step=step, off=off, code=code) for k, unit, nb, step, off, code in L] for g, L in VAL_FILES.items()},
            'pp': PP_THR, 'frames': {f'{f:03d}': fr[f] for f in sorted(fr)},
            'wind': {'steps': wind, 'level': '10 m', 'gust': gust > 0, 'note': 'raffiche: campo del modello' if gust else 'il modello di questo membro non pubblica le raffiche: solo il vento medio a 10 m'},
            'model': SYSNAME.get(mid.split()[0], mid.split()[0]), 'member': mid, 'bytes': VAL['bytes']}
# what the steps of the main run still need for the map of the phone: the 10 m wind, and pressure and 500 hPa height at full precision (the member files keep them in half precision)
MORE_E = {('sfc', '10u', ''), ('sfc', '10v', ''), ('sfc', '10fg', ''), ('sfc', '10fg3', ''), ('sfc', '10fg6', ''), ('sfc', 'msl', ''), ('pl', 'gh', '500'), ('pl', 'z', '500'), ('pl', 't', '500')}      # ECMWF; the gust only if the index of that run lists it
T5_G = ('t500', ('TMP:500 mb',))
WIND_G = [('u10', ('UGRD:10 m above ground',)), ('v10', ('VGRD:10 m above ground',)), ('gust', ('GUST:surface',))]
MORE_G = WIND_G + [('msl', ('PRMSL:mean sea level', 'MSLET:mean sea level')), ('z500', ('HGT:500 mb',)), T5_G]
def off_more(cyc, mid, f, get):
    """the official member at one step of the main run, on the main grid: {'u10', 'v10', 'gust' (only if the model has it), 'msl' (hPa), 'z500' (dam)}, whatever came"""
    sys_, num = mid.split()
    if sys_ == 'GEFS':
        o = {}; gefs_fields(GEFS_URL.format(d=cyc.strftime('%Y%m%d'), h=cyc.strftime('%H'), m=num, f=f), MORE_G, 'offw', o, get); o = {k: (o[k][0] if isinstance(o[k], tuple) else o[k]) for k in ('u10', 'v10', 'gust', 'msl', 'z500', 't500') if k in o}
        return dict(o, **({'t500': o['t500'] - 273.15} if 't500' in o else {}), **({'msl': o['msl'] / 100} if 'msl' in o else {}), **({'z500': o['z500'] / 10} if 'z500' in o else {}))
    o = off_ens(cyc, 'ifs' if sys_ == 'ENS' else 'aifs', num, f, MORE_E, get); g = next((o[k] for k in ('10fg', '10fg3', '10fg6') if k in o), None); z = o['gh'] / 10 if 'gh' in o else o['z'] / 98.0665 if 'z' in o else None
    return dict(({'u10': o['10u'], 'v10': o['10v']} if '10u' in o and '10v' in o else {}), **({'gust': g} if g is not None else {}), **({'t500': o['t500'] - 273.15} if 't500' in o else {}), **({'msl': o['msl'] / 100} if 'msl' in o else {}), **({'z500': z} if z is not None else {}))
WIND_E = {('sfc', '10u', ''), ('sfc', '10v', ''), ('sfc', '10fg', ''), ('sfc', '10fg3', ''), ('sfc', '10fg6', '')}
VAL_KEYS = ('t2', 'sn', 'u10', 'v10', 'gust', 't500')      # what the value grids carry beyond the fields of the pictures
OFF_AREAS = ('eu', 'it', 'med'); OFF_SFX = ('', '_zt', '_t')
def off_draw(D, cyc, f, mid):
    """the nine maps of one step (three areas, three products); True when all are there"""
    acc = D.pop('acc'); title = head(cyc + dt.timedelta(hours=f), cyc, f, 'MVFS Standard · Membro ufficiale MVFS', acc=acc); cr = member_credit(mid)
    if np.isfinite(D['z500']).mean() <= 0.8: return False
    for a in OFF_AREAS:
        k = dict(smooth=1.0 if a == 'it' else 1.4, credit=cr); fn = os.path.join(OUT, f'off_{a}_{f:03d}')
        _draw(D, a, title, fn + '.png', **k); _draw(D, a, title, fn + '_zt.png', mode='zt', **k); _draw(D, a, title, fn + '_t.png', mode='t850', **k)      # already inside a process of its own pool
    return True
def official_long(cyc, frames, fetch=off_fetch, workers=None, wind=None):
    """Returns {'member', 'gap', 'frames': [[f, valid, key, hours of precipitation], ...]} with every step that has its maps: key 'sc0' for the ones of
    the main run (every 6 h to +240 h, 6-hour precipitation), 'off' for the new ones. None when there is no official member."""
    mid = OFF.get('id')
    if not mid: return None
    t0 = time.time(); until = t0 + OFF_MAX; sys_ = mid.split()[0]
    have = lambda k, f: all(os.path.exists(os.path.join(OUT, f'{k}_{a}_{f:03d}{x}.png')) for a in OFF_AREAS for x in OFF_SFX)
    old = [fr[0] for fr in frames if have('sc0', fr[0])]; out = {'member': mid, 'gap': OFF.get('gap'), 'frames': [[f, (cyc + dt.timedelta(hours=f)).strftime('%Y-%m-%dT%H:00Z'), 'sc0', 6] for f in old]}
    new = [f for f in off_steps(sys_) if f not in old]; new = [f for f in new if f > 240] + [f for f in new if f <= 240]      # the days beyond the tenth first, then the 3-hourly steps
    # the values of the steps of the main run, from the fields kept for every member (no download): pressure, 500 hPa, 850 hPa, 2 m temperature, precipitation
    for f in list(VAL['frames']): val_drop(f)
    kept = {}
    for f in old:
        try:
            z = np.load(os.path.join(SCEN, f'f{f:03d}.npz')); ids_ = z['ids'].tolist(); i = ids_.index(mid) if mid in ids_ or not TEST else 0; g = lambda k: z[k][i].astype(np.float32) if k in z.files else None      # (the test's made-up member is not among the members: the first one stands in)
            kept[f] = dict(msl=g('msl'), z500=g('z500'), t850=g('t850'), t2=g('t2'), prate=g('pr'), sn=g('sn'))
            try: kept[f].update(prob_planes(z))
            except Exception as e: log('  probabilità del passo', f, 'non calcolata:', repr(e)[:90])
            val_write(f, kept[f], 6, lo=('msl', 'z500'))
        except Exception as e: log('  valori del passo', f, 'non letti:', repr(e)[:90])
    fin = lambda: out.update(val=val_index(mid)) or out
    if OFF_MAX <= 0: return fin()
    log('membro ufficiale', mid, '· passi in più:', len(new), '· tempo massimo', round(OFF_MAX / 60), 'min')
    done, pend, tpc, miss, wmiss, wok = {}, [], {}, 0, 0, 0; sl = sl_of(DOM['eu'])
    # order: the days beyond the tenth; then, for the steps of the main run, the 10 m wind and pressure and 500 hPa height at full precision (four small fields each); then the in-between 3-hourly steps
    tasks = [('new', f) for f in new if f > 240] + [('wind', f) for f in old if f in kept] + [('new', f) for f in new if f <= 240]
    import multiprocessing as mp
    try: pool = cf.ProcessPoolExecutor(workers or min(3, os.cpu_count() or 1), mp_context=mp.get_context('fork'))
    except Exception: pool = None
    try:
        for what, f in tasks:
            if time.time() > until - 25: log('  tempo scaduto: mi fermo a', len(done) + len(pend), 'passi su', len(new)); break
            if what == 'wind':
                if wmiss >= 4 and not wok: continue      # the first four did not come: no point in asking 40 times
                try:
                    Wd = (wind or off_more)(cyc, mid, f, lambda u, r=None: get_soft(u, r, until))
                    if Wd: val_write(f, dict(kept[f], **{k: np.asarray(v)[sl] for k, v in Wd.items()}), 6, lo=[k for k in ('msl', 'z500') if k not in Wd]); wok += 1
                    else: wmiss += 1
                except Exception as e: wmiss += 1; log('  vento del passo', f, 'non scaricato:', repr(e)[:90])
                continue
            if miss >= 4 and not done and not pend: log('  i primi 4 passi non sono arrivati: lascio stare'); continue
            try: D = fetch(cyc, mid, f, tpc, lambda u, r=None: get_soft(u, r, until))
            except Exception as e: D = None; log('  passo', f, 'non scaricato:', repr(e)[:90])
            if D is None: miss += 1; continue
            X = {k: D.pop(k) for k in VAL_KEYS if k in D}; val_write(f, dict(msl=D['msl'], z500=D['z500'], t850=D['t850'], prate=D['prate'], **X), D['acc'])      # the numbers of the step, before the pictures
            if pool is not None:
                try: pend.append((f, D['acc'], pool.submit(off_draw, D, cyc, f, mid))); continue
                except Exception: pool = None
            acc = D['acc']
            try: done[f] = acc if off_draw(D, cyc, f, mid) else None
            except Exception as e: log('  passo', f, 'non disegnato:', repr(e)[:90])
        for f, acc, fu in pend:
            try: done[f] = acc if fu.result(timeout=max(20, until + 60 - time.time())) else None
            except Exception as e: log('  passo', f, 'non disegnato:', repr(e)[:90])
    finally:
        if pool is not None: _pool_end(pool)      # its processes are ended and waited for: none is left behind when the run exits
    out['frames'] = sorted(out['frames'] + [[f, (cyc + dt.timedelta(hours=f)).strftime('%Y-%m-%dT%H:00Z'), 'off', acc] for f, acc in done.items() if acc and have('off', f)])
    ok = {fr[0] for fr in out['frames']}
    for f in [f for f in VAL['frames'] if f not in ok]: val_drop(f)      # a step without its pictures is not in the list of the steps: its numbers go too
    log('membro ufficiale', mid, '·', len(out['frames']), 'passi in tutto,', sum(1 for x in out['frames'] if x[2] == 'off'), 'nuovi, fino a +', out['frames'][-1][0] if out['frames'] else 0, 'h ·', round(time.time() - t0), 's')
    v = val_index(mid)
    if v: log('  valori per la mappa del telefono:', len(v['frames']), 'passi,', round(v['bytes'] / max(1, len(v['frames'])) / 1000), 'kB a passo,', round(v['bytes'] / 1e6, 1), 'MB · vento a', v['wind']['steps'], 'passi · raffiche:', 'sì' if v['wind']['gust'] else 'no', '· pressione a mezza precisione a', sum(1 for x in v['frames'].values() if 'msl' in x.get('lo', [])), 'passi')
    return fin()
# ---------------- hazards member by member ("quanto è sicura la previsione" of the travel section)
# For every step and every member, one bit per 0.25° cell of the Europe area says whether that member has the hazard there in the 6 hours that end at the
# step. With the bits of all members the app can count in how many scenarios a hazard is met ANYWHERE along a route, which the point probabilities cannot
# give (they do not say whether the 30% here and the 30% there are the same members).
#   OUT/mem/{FFF}_{s|f|r|i}.png: 8-bit greyscale, width nx, height ny * B with B = ceil(members / 8); plane k (rows k*ny .. (k+1)*ny - 1) holds the
#   members 8k .. 8k+7 of "ids", bit 0 (value 1) = member 8k; row 0 of every plane = north. A file that would be all zero is not written (frame flag 0).
# Thresholds (mm of water in the 6 hours, mean over a 0.25° cell, about 25 km):
#   s snow: type snow and >= 0.5 mm (about half a centimetre: the road starts to whiten), or mixed rain and snow / ice pellets and >= 1 mm
#   f freezing rain: type freezing rain and >= 0.3 mm (a film of ice is enough). Ice pellets cannot be told from the rain-snow mix in the member fields
#     (GEFS merges the two flags, ECMWF has no flag: its type comes from the 850 hPa and 2 m temperatures), so they are under s, not here
#   r heavy rain: liquid and >= 10 mm. On a 25 km cell and 6 hours this is the mean of the cell: showers inside it are typically 2-3 times stronger at a point
#     and last 1-2 hours, i.e. 10-15 mm/h on the road, where visibility and aquaplaning become a problem; 20 mm would miss most convective cases, 5 mm would
#     flag ordinary steady rain
#   i frozen wet surface: 2 m temperature <= 0 °C and liquid precipitation (rain or freezing rain, >= 0.3 mm) in this or in the previous step
# The members are a fixed list (bit positions never change during a run); a member missing at a step has all bits 0 there and is listed in "miss".
MEM_THR = {'s': 'snow >= 0.5 mm / 6 h, or mixed rain-snow and ice pellets >= 1 mm / 6 h', 'f': 'freezing rain >= 0.3 mm / 6 h', 'r': 'liquid >= 10 mm / 6 h (cell mean)',
           'i': 't2m <= 0 °C with liquid >= 0.3 mm / 6 h in this or the previous step', 'unit': 'mm of water in 6 hours, mean over a 0.25° cell; types: 1 rain, 2 snow, 3 mixed or ice pellets, 4 freezing rain'}
MEM_ROSTER = ['GEFS gec00'] + [f'GEFS gep{i:02d}' for i in range(1, 31)] + [f'ENS {i}' for i in range(1, 51)] + [f'AIFS {i}' for i in range(1, 51)]
def mem_new(cyc): return dict(cyc=cyc, ids=None, frames=[], miss={}, seen=set(), liq={}, liq_f=None, bytes=0)
def mem_pack(bits):
    """bits: bool array (members, ny, nx) -> uint8 picture (ny * B, nx): plane k = members 8k..8k+7, bit 0 = member 8k"""
    n, ny, nx = bits.shape; B = (n + 7) // 8; out = np.zeros((B, ny, nx), np.uint8)
    for m in range(n): out[m // 8] |= (bits[m].astype(np.uint8) << (m % 8)).astype(np.uint8)
    return out.reshape(B * ny, nx)
def mem_unpack(img, n):
    """the inverse of mem_pack (for the tests and as a reference for the app)"""
    B = (n + 7) // 8; ny = img.shape[0] // B; P = img.reshape(B, ny, img.shape[1]); return np.stack([(P[m // 8] >> (m % 8)) & 1 for m in range(n)]).astype(bool)
def mem_step(S, M, f):
    """the hazard bits of one step; S = state from mem_new()"""
    from PIL import Image
    sl = sl_of(DOM['eu']); la = LAT[sl[0]][::-1]; lo = LON[sl[1]]; ny, nx = len(la), len(lo)
    if S['ids'] is None:     # the fixed list; other names (the synthetic test) take the members of the first step as they are
        got = [m.get('id', '?') for m in M]; S['ids'] = list(MEM_ROSTER) if all(g in MEM_ROSTER for g in got) else got
    pos = {v: k for k, v in enumerate(S['ids'])}; n = len(S['ids']); bits = {h: np.zeros((n, ny, nx), bool) for h in 'sfri'}; here = set()
    prev = S['liq'] if S['liq_f'] == f - 6 else {}; liq_now = {}
    for m in M:
        k = pos.get(m.get('id'))
        if k is None or not has_rain(m): continue             # no rain value at this step: the member is listed among the missing ones, never counted as dry
        here.add(k); mm = np.nan_to_num(m['pr'][sl])[::-1] * 6; pt = m['pt'][sl][::-1]; liquid = ((pt == 1) | (pt == 4)) & (mm >= 0.3); liq_now[k] = liquid
        bits['s'][k] = ((pt == 2) & (mm >= 0.5)) | ((pt == 3) & (mm >= 1.0)); bits['f'][k] = (pt == 4) & (mm >= 0.3); bits['r'][k] = ((pt == 1) | (pt == 4)) & (mm >= 10.0)
        t2 = m.get('t2')
        if t2 is not None:
            t2 = t2[sl][::-1]; bits['i'][k] = np.isfinite(t2) & (t2 <= 0) & (liquid | prev.get(k, False))
    S['liq'], S['liq_f'] = liq_now, f; S['seen'] |= here; flags = {}; d = os.path.join(OUT, 'mem'); os.makedirs(d, exist_ok=True)
    for h in 'sfri':
        fn = os.path.join(d, f'{f:03d}_{h}.png'); flags[h] = int(bits[h].any())
        if flags[h]: Image.fromarray(mem_pack(bits[h]), 'L').save(fn, optimize=True); S['bytes'] += os.path.getsize(fn)
        elif os.path.exists(fn): os.remove(fn)
    gone = sorted(set(range(n)) - here)
    if gone: S['miss'][str(f)] = gone
    S['frames'].append([f, (S['cyc'] + dt.timedelta(hours=f)).strftime('%Y-%m-%dT%H:00Z'), flags])
def mem_index(S):
    """the "mem" key of index.json, or None when nothing was written"""
    if not S['frames'] or not S['ids']: return None
    sl = sl_of(DOM['eu']); la = LAT[sl[0]]; lo = LON[sl[1]]; ids = S['ids']; seen = S['seen']
    sysn = {}
    for k in seen: sysn[ids[k].split()[0]] = sysn.get(ids[k].split()[0], 0) + 1
    w = [round(1 / (len(sysn) * sysn[v.split()[0]]), 6) if k in seen else 0 for k, v in enumerate(ids)]     # each system weighs the same, as in consensus(); a member never seen weighs 0
    return {'v': 1, 'run': S['cyc'].strftime('%Y-%m-%dT%HZ'), 'box': [float(lo[0]), float(la[-1]), float(lo[-1]), float(la[0])], 'step': float(LON[1] - LON[0]), 'nx': len(lo), 'ny': len(la),
            'ids': ids, 'w': w, 'thr': MEM_THR, 'frames': S['frames'], 'miss': S['miss'], 'bytes': S['bytes'],
            'oro': None, 'note': 'f = end of the 6-hour interval. Members at 0.25° do not see the real height of a mountain pass: the model height is not downloaded (oro null); a hazard at a pass can be missed where the valley cells are above freezing'}
def spag_points(cyc, steps):
    """850 hPa temperature of the 50 ENS members at the points of the spaghetti, every 6 h: /tmp/ens850.npz, read by tools/mv_due.py (second update of the day). An extra"""
    P = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'mv.json')))['spag']['pts']; sl = sl_of(DOM['eu']); la, lo = LAT[sl[0]], LON[sl[1]]
    iy = [int(np.argmin(abs(la - p[1]))) for p in P]; ix = [int(np.argmin(abs(lo - p[0]))) for p in P]; ids = [f'ENS {k}' for k in range(1, 51)]; A = np.full((len(steps), 50, len(P)), np.nan, np.float32)
    for q, f in enumerate(steps):
        z = np.load(os.path.join(SCEN, f'f{f:03d}.npz')); pos = {str(v): k for k, v in enumerate(z['ids'])}; k = [i for i, v in enumerate(ids) if v in pos]
        X = z['t850'][[pos[ids[i]] for i in k]][:, iy, ix].astype(np.float32); A[q, k] = np.where(X == 0, np.nan, X)      # 0 = value missing in the file of the members
    np.savez_compressed('/tmp/ens850.npz', run=cyc.strftime('%Y-%m-%dT%HZ'), steps=np.array(steps), pts=np.array(P, float), t=A); log('membri ENS per gli spaghetti:', A.shape, 'mancanti', int(np.isnan(A).sum()))
def times():
    """where the time of the run went, and how the downloads behaved"""
    log('tempi (minuti):', ' · '.join(f'{k} {v / 60:.1f}' for k, v in T.items()), '· totale', round(sum(T.values()) / 60, 1))
    log('rete:', ' · '.join(f'{k} {v / 1e6:.0f} MB' if k == 'byte' else f'{k} {v}' for k, v in NET.items()) or 'nessuna richiesta')
def write_index(I):
    I['made'] = int(time.time())      # when these pictures were drawn: part of their address in the app
    tmp = os.path.join(OUT, 'index.json.tmp'); json.dump(I, open(tmp, 'w')); os.replace(tmp, os.path.join(OUT, 'index.json'))
START = time.time(); SOFT = float(os.environ.get('MV_SOFT_MIN', 90)); HARD = float(os.environ.get('MV_HARD_MIN', 150)); RESERVE = float(os.environ.get('MV_RESERVE_MIN', 20)); STOPPED = []
EXPECT = {'GEFS': 31, 'ENS': 50, 'AIFS': 50}; LOW = {}; NORAIN = {}
def note_step(f, M):
    """members used at this step, by system. Under 60 % of the 131 expected it goes into index.json (key "low"), so that the app can say it; so do the members without a rain value (key "norain")"""
    n = collections.Counter(m['id'].split()[0] for m in M if m.get('id')); tot = sum(n.values())
    if tot < 0.6 * sum(EXPECT.values()): LOW[str(f)] = {'n': tot, 'of': sum(EXPECT.values()), 'sys': {k: n.get(k, 0) for k in EXPECT}}
    nr = sum(1 for m in M if m.get('nr'))
    if nr: NORAIN[str(f)] = nr
def step_line(f, M, secs, b0):
    """everything about the downloads of one step in ONE line: members by system, complete and partial, fields recovered at the second pass and lost, 503/429 by server"""
    n = collections.Counter(m['id'].split()[0] for m in M if m.get('id')); nr = sum(1 for m in M if m.get('nr'))
    part = STEP['ENS parziali'] + STEP['AIFS parziali']; rec = STEP['ENS campi recuperati'] + STEP['AIFS campi recuperati']; lost = STEP['ENS campi persi'] + STEP['AIFS campi persi']
    busy = ', '.join(f"{h.split('.')[0]} {l.busy - b0.get(h, 0)} (ora {int(l.cur)} insieme)" for h, l in LIMS.items() if l.busy - b0.get(h, 0)) or 'nessuno'
    other = ', '.join(f'{k} {v}' for k, v in STEP.items() if not k.startswith(('ENS completi', 'AIFS completi', 'ENS parziali', 'AIFS parziali', 'ENS campi', 'AIFS campi')))
    return (f"  + {f} h: {len(M)} membri (GEFS {n.get('GEFS', 0)}, ENS {n.get('ENS', 0)}, AIFS {n.get('AIFS', 0)}) · parziali {part} · senza pioggia {nr} · campi recuperati {rec}, persi {lost} · 503/429: {busy}"
            + (f' · {other}' if other else '') + f' · scarico {secs:.0f} s')
def index_notes(I):
    if LOW: I['low'] = LOW
    if NORAIN: I['norain'] = NORAIN
    if STOPPED: I['stopped'] = {'at': STOPPED[0], 'why': 'time'}
    return I
START_X = {}
def start_step(M, f):
    """a start of the forecast that misleads the models: strong high between the Azores and Iberia with low pressure from Labrador to Greenland (tools/avvio.json, 19 winters of reforecasts). November-March"""
    if WORLD or f != 6 or CYC[0] is None or CYC[0].month not in (11, 12, 1, 2, 3): return
    try:
        J = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'avvio.json'))); c = J['clim'][str(CYC[0].month)]; Z = np.mean([m['z500'] for m in M if np.isfinite(m['z500']).any()], 0) * 10; cw = np.cos(np.radians(LAT))[:, None] * np.ones(len(LON))
        b = lambda a0, a1, o0, o1: float(np.average(Z[(LAT >= a0) & (LAT <= a1)][:, (LON >= o0) & (LON <= o1)], weights=cw[(LAT >= a0) & (LAT <= a1)][:, (LON >= o0) & (LON <= o1)])); x = (b(35, 50, -30, -10) - c[0]) / c[1] - (b(62.5, 70, -60, -45) - c[2]) / c[3]
        START_X.update(x=round(x, 2), hard=int(x >= J['q80']), say=J['say']); log('partenza della previsione: indice', round(x, 2), 'soglia', J['q80'])
    except Exception as e: log('partenza non valutata', repr(e)[:150])
LOWS = [None]
def lows_step(M, f):
    """chance of a low in each part of the Mediterranean (tools/lows.py): an extra, it never stops the run"""
    if WORLD or CYC[0] is None: return
    try:
        import lows; t = time.time(); LOWS[0] = LOWS[0] or lows.Lows(LAT, LON)
        LOWS[0].add([m.get('id', '?') for m in M], [m['sys'] for m in M], [m['msl'] for m in M], (CYC[0] + dt.timedelta(hours=f)).strftime('%Y-%m-%d')); T['minimi'] += time.time() - t
    except Exception as e: log('minimi non cercati', f, repr(e)[:150])
def lows_index():
    if not LOWS[0]: return None
    try:
        R = LOWS[0].result(); d = os.path.join(ARCH, CYC[0].strftime('%Y%m%d%H'))
        if R['days'] and os.path.isdir(d): json.dump(dict(R, run=CYC[0].strftime('%Y-%m-%dT%HZ')), open(os.path.join(d, 'lows.json'), 'w'))      # kept with the run, to check later how often they came true
        return R if R['days'] else None
    except Exception as e: log('minimi: riassunto non fatto', repr(e)[:150]); return None
def main():
    os.makedirs(OUT, exist_ok=True)
    if TEST:   # synthetic ensemble: 40 members around a Genoa low, 6 outliers, after +96 h two families
        LO, LA = np.meshgrid(LON, LAT); rng = np.random.default_rng(1); frames = []; cyc = dt.datetime(2026, 12, 18, 0, tzinfo=dt.timezone.utc); MS_ = mem_new(cyc)   # aware, as the real run makes it
        for f in (24, 120, 126):
            M = []
            for i in range(46):
                fam = (i % 3 == 0) and f >= 96; out_ = i >= 40
                x0 = 9 + rng.normal(0, 1.5) + (8 if fam else 0) + (18 if out_ else 0); y0 = 44 + rng.normal(0, 1) - (3 if fam else 0)
                r = np.hypot((LO - x0) * 0.7, LA - y0); msl = 1016 - (28 + rng.normal(0, 3)) * np.exp(-(r / 6) ** 2)
                t8 = 20 - 0.55 * (LA - 25) - 6 * np.exp(-(np.hypot(LO - x0 + 7, LA - y0 - 3) / 7) ** 2)
                pr = np.clip(5 * np.exp(-(np.hypot(LO - x0 - 3, LA - y0) / 3) ** 2) + rng.normal(0, .3, LO.shape) - .3, 0, None)
                z5 = (575 - 0.9 * (LA - 25) - 12 * np.exp(-(r / 9) ** 2) + (14 * np.exp(-(np.hypot(LO - 15, LA - 62) / 9) ** 2) if fam else 0)).astype(np.float32)
                M.append(dict(sys='gefs' if i % 2 else 'ens', id=('GEFS ' if i % 2 else 'ENS ') + str(i), msl=msl.astype(np.float32), t850=t8.astype(np.float32), t2=(t8 + 6).astype(np.float32), pr=pr.astype(np.float32), z500=z5,
                              pt=np.where(t8 < -1, 2, 1).astype(np.int8)))
            render(M, f, cyc, frames); save_members(M, f)
            if not WORLD: mem_step(MS_, M, f)
        global SC_MIN; SC_MIN = 2
        sc = draw_scenarios_world(cyc, [fr[0] for fr in frames], scenarios_world(cyc, [fr[0] for fr in frames])) if WORLD else draw_scenarios(cyc, [fr[0] for fr in frames], scenarios(cyc, [fr[0] for fr in frames]))
        I = {'run': '2026-12-18T00Z', 'frames': frames, 'scen': sc, 'reg': None if WORLD else regimes(cyc, [fr[0] for fr in frames])}; write_index(I)
        if not WORLD: I['mem'] = mem_index(MS_); write_index(I)
        if not WORLD:   # the long run of the official member on synthetic fields: +9 h fails, +252 h has no precipitation interval, the others are drawn
            def fake(cyc_, mid, f, tpc, get_):
                if f == 9: raise OSError('HTTP Error 503: Service Unavailable')
                if f == 252: return None
                sl = sl_of(DOM['eu']); lo, la = LO[sl], LA[sl]; x0 = 9 + f / 30; r = np.hypot((lo - x0) * 0.7, la - 44); t8 = 20 - 0.55 * (la - 25) - 6 * np.exp(-(np.hypot(lo - x0 + 7, la - 47) / 7) ** 2)
                pr = np.clip(5 * np.exp(-(np.hypot(lo - x0 - 3, la - 44) / 3) ** 2) - .3, 0, None)
                return dict(lat=LAT[sl[0]], lon=LON[sl[1]], msl=(1016 - 28 * np.exp(-(r / 6) ** 2)).astype(np.float32), t850=t8.astype(np.float32), z500=(575 - 0.9 * (la - 25) - 12 * np.exp(-(r / 9) ** 2)).astype(np.float32),
                            prate=pr.astype(np.float32), crain=(t8 >= -1) * 1.0, csnow=(t8 < -1) * 1.0, cicep=np.zeros_like(pr), cfrzr=np.zeros_like(pr), acc=3 if f % 6 else 6,
                            **({} if f == 258 else dict(t2=(t8 + 6).astype(np.float32), u10=(-(la - 44) / np.maximum(r, 1) * 12 * np.exp(-(r / 12) ** 2)).astype(np.float32), v10=((lo - x0) * 0.7 / np.maximum(r, 1) * 12 * np.exp(-(r / 12) ** 2)).astype(np.float32))))      # +258 h: a step without wind and 2 m temperature
            os.environ.setdefault('MV_OFF_STEPS', '3,9,246,252,258'); OFF.update(id=OFF.get('id') or 'AIFS 12', gap=OFF.get('gap') or 2.38)
            def fakew(cyc_, mid, f, get_):      # what the steps of the main run still need: +18 h fails, +24 h has nothing in the index, the others give the wind around the low and the precise pressure
                if f == 18: raise OSError('HTTP Error 503: Service Unavailable')
                if f == 24: return {}
                x0 = 9 + f / 30; r = np.hypot((LO - x0) * 0.7, LA - 44); k = 12 * np.exp(-(r / 12) ** 2) / np.maximum(r, 1); o = {'u10': (-(LA - 44) * k).astype(np.float32), 'v10': ((LO - x0) * 0.7 * k).astype(np.float32)}
                return o if f == 120 else dict(o, msl=(1016.04 - 28 * np.exp(-(r / 6) ** 2)).astype(np.float32), z500=(575.03 - 0.9 * (LA - 25) - 12 * np.exp(-(r / 9) ** 2)).astype(np.float32))      # +120 h: only the wind comes
            try: write_index(dict(I, off=official_long(cyc, frames, fetch=fake, wind=fakew)))
            except Exception as e: log('membro ufficiale: la parte lunga non è stata fatta', repr(e)[:200])
        jobs_wait(); times()
        return
    now = dt.datetime.now(dt.timezone.utc); cyc = None
    for back in range(6, 49, 6):                      # newest 00/12 run whose +240 h ENS file is out (and GEFS with it)
        c = now - dt.timedelta(hours=back); c = c.replace(hour=c.hour // 12 * 12, minute=0, second=0, microsecond=0)
        if ens_pick(c):
            try: get(GEFS_URL.format(d=c.strftime('%Y%m%d'), h=c.strftime('%H'), m='gep30', f=240) + '.idx', tries=2); cyc = c; break
            except Exception: log('GEFS non ancora completo per', c)
    if not cyc: log('nessuna corsa completa disponibile'); return
    log('corsa', cyc)
    CYC[0] = cyc
    frames, pg, pe, pa = [], {}, {}, {}; MEM = None if WORLD else mem_new(cyc)
    for f in STEPS:
        if time.time() - START > HARD * 60 - RESERVE * 60:      # the time is over: publish what is complete (scenarios and index still need a few minutes)
            log(f'tempo massimo ({HARD:.0f} min) vicino: mi fermo a + {frames[-1][0] if frames else 0} h e pubblico i passi completi'); STOPPED.append(f); break
        t0 = time.time(); M = []; STEP.clear(); b0 = {h: l.busy for h, l in LIMS.items()}
        for name, fn in (('GEFS', lambda: gefs_step(cyc, f, pg)), ('ENS', lambda: ens_step(cyc, f, pe)), ('AIFS', lambda: ens_step(cyc, f, pa, 'aifs'))):
            try: M += fn()
            except Exception as e: STEP[name + ' non scaricato: ' + str(e)[:50]] += 1
        t1 = time.time(); T['scarico'] += t1 - t0; note_step(f, M)
        if len(M) < 20: log(step_line(f, M, t1 - t0, b0), '· troppi pochi membri: passo saltato'); continue
        c0 = T['consenso']; render(M, f, cyc, frames); t2 = time.time(); T['disegno'] += t2 - t1 - (T['consenso'] - c0)
        try: save_members(M, f)
        except Exception as e: log('scenari: membri non salvati', f, str(e)[:120])
        T['membri su disco'] += time.time() - t2
        lows_step(M, f); start_step(M, f)
        if MEM is not None:
            try: t3 = time.time(); mem_step(MEM, M, f); T['pericoli per membro'] += time.time() - t3
            except Exception as e: log('pericoli per membro non scritti', f, repr(e)[:150])
        log(step_line(f, M, t1 - t0, b0), f'· consenso e disegno {t2 - t1:.0f} s')
    if time.time() - START > SOFT * 60: log(f'tempo: {(time.time() - START) / 60:.0f} min per i passi (obiettivo {SOFT:.0f} min per tutta la corsa)')
    scen = []; t0 = time.time()
    if WORLD:
        try: scen = draw_scenarios_world(cyc, [fr[0] for fr in frames], scenarios_world(cyc, [fr[0] for fr in frames]))
        except Exception as e: log('scenari non fatti', repr(e)[:200])
        jobs_wait(); T['scenari'] += time.time() - t0
        json.dump(index_notes({'made': int(time.time()), 'run': cyc.strftime('%Y-%m-%dT%HZ'), 'model': 'MVFS · consenso GEFS + ECMWF ENS + AIFS', 'frames': frames, 'scenw': scen, 'zt': True, 'fr': True, 'world': True, 't2': True,
                   'areas': {a: {'lab': AREAS[a]['lab'], 'g': AREAS[a]['g'], 'b': AREAS[a]['b'], 'polar': bool(AREAS[a].get('polar'))} for a in WAREAS}}), open(os.path.join(OUT, 'index.json'), 'w'))
        log('fatto (mondo)', len(frames), 'passi'); times(); return
    try: SC_ = scenarios(cyc, [fr[0] for fr in frames]); T['scenari: scelta'] += time.time() - t0; t0 = time.time(); scen = draw_scenarios(cyc, [fr[0] for fr in frames], SC_)
    except Exception as e: log('scenari non fatti', repr(e)[:200])
    jobs_wait(); T['scenari: disegno'] += time.time() - t0; t0 = time.time()
    reg = None
    try: reg = regimes(cyc, [fr[0] for fr in frames])
    except Exception as e: log('regimi non calcolati', repr(e)[:200])
    T['regimi'] += time.time() - t0
    I = {'run': cyc.strftime('%Y-%m-%dT%HZ'), 'model': 'MVFS · consenso GEFS + ECMWF ENS + AIFS', 'frames': frames, 'scen': scen, 'reg': reg, 'z5': True, 't2': os.path.exists(os.path.join(OUT, f"it_{frames[0][0]:03d}_2.png")) if frames else False, 'zt': os.path.exists(os.path.join(OUT, f"it_{frames[0][0]:03d}_zt.png")) if frames else False, 'fr': os.path.exists(os.path.join(OUT, f"it_{frames[0][0]:03d}_fr.png")) if frames else False, 'naf': os.path.exists(os.path.join(OUT, f"naf_{frames[0][0]:03d}.png")) if frames else False}
    try: spag_points(cyc, [fr[0] for fr in frames])
    except Exception as e: log('membri ENS per gli spaghetti non salvati', repr(e)[:200])
    lw = lows_index()
    if lw: I['lows'] = lw
    if START_X: I['start'] = dict(START_X)
    try: I['sysw'] = {str(f_): {k_: round(v_, 2) for k_, v_ in __import__('sysw').weights(SYSW, f_).items()} for f_ in (72, 120, 168, 240)}
    except Exception: pass
    write_index(index_notes(I)); log('fatto', len(frames), 'passi')
    try:   # hazards member by member: an extra, added to the index that is already complete
        mi = mem_index(MEM)
        if mi: I['mem'] = mi; write_index(I); log('pericoli per membro:', len(mi['frames']), 'passi,', len(MEM['seen']), 'membri,', round(mi['bytes'] / 1e6, 1), 'MB')
    except Exception as e: I.pop('mem', None); log('pericoli per membro: indice non scritto', repr(e)[:200])
    t0 = time.time()
    try:   # the official member to the end of its run: an extra, the index above is already complete without it
        off = official_long(cyc, frames) if scen and scen[0].get('name') == 'Membro ufficiale MVFS' and time.time() - START < HARD * 60 - 120 else None   # never past the time limit of the run
        if off: write_index(dict(I, off=off))
    except Exception as e: log('membro ufficiale: la parte lunga non è stata fatta', repr(e)[:200])
    T['membro ufficiale lungo'] += time.time() - t0; times()
if __name__ == '__main__':
    code = 0
    try: main()
    except SystemExit as e: code = e.code if isinstance(e.code, int) else 0
    except BaseException:
        import traceback; traceback.print_exc(); code = 1
    # the index is written: nothing may keep the interpreter alive (a drawing process that does not answer, a thread waiting on the network)
    try: _jobs_kill()
    except Exception: pass
    _children_end(); sys.stdout.flush(); sys.stderr.flush(); os._exit(code)

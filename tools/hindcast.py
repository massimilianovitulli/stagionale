"""Rebuild of past forecasts over the Euro-Atlantic area, to verify and correct the models on the large-scale patterns.

  python tools/hindcast.py <YYYY-MM> [<YYYY-MM> ...]      (one month of initialisations per argument)

Sources (open archives, byte ranges of the needed fields only):
  ifs   ECMWF IFS deterministic, 00 UTC, to 10 days (15 days from late 2024)   AWS ecmwf-forecasts, since Jan 2023 (0.4° until early 2024, then 0.25°)
  aifs  ECMWF AIFS single, 00 UTC, to 15 days                                   same bucket, since early 2025
  gefs  NOAA GEFS ensemble mean, 00 UTC, to 35 days (weeks 1-5)                AWS noaa-gefs-pds
  ana   ECMWF IFS analysis at 00 and 12 UTC of every day of the month (the "truth" for the patterns)
Initialisations: every Monday and Thursday (the same rhythm as the MV Model). Steps every 12 h.
Fields on a 1° grid, lon -40..45, lat 25..72: z500, z850 (geopotential height, m), t850, t2m (°C), tp (mm from the start).
Output: /tmp/hind/<model>_<YYYYMM>.npz with f[init, step, var, lat, lon] float16, inits, steps."""
import os, sys, json, time, datetime as dt, urllib.request, concurrent.futures as cf
import numpy as np
LAT = np.arange(25, 72.001, 1.0); LON = np.arange(-40, 45.001, 1.0)
VARS = ['z500', 'z850', 't850', 't2m', 'tp']
OUT = os.environ.get('HIND_OUT', '/tmp/hind'); os.makedirs(OUT, exist_ok=True)
UA = {'User-Agent': 'SeasonWeatherz/1.0 (github.com/massimilianovitulli/stagionale)'}
EC = 'https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com'
GEFS = 'https://noaa-gefs-pds.s3.amazonaws.com/gefs.{d}/00/atmos/pgrb2ap5/geavg.t00z.pgrb2a.0p50.f{f:03d}'
def log(*a): print('[hind]', *a, flush=True)
def get(url, rng=None, tries=6):
    for k in range(tries):
        try:
            h = dict(UA); h.update({'Range': f'bytes={rng[0]}-{rng[1]}'} if rng else {})
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=40) as r: return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (403, 404): raise
            time.sleep(3 + 5 * k)
        except Exception:
            if k == tries - 1: raise
            time.sleep(2 + 3 * k)
    raise RuntimeError('download fallito ' + url)
def regrid(vals, la0, lo0, dla, dlo, ni, nj):
    A = vals.reshape(nj, ni)
    fi = (LAT - la0) / dla; fj = ((LON - lo0) % 360) / dlo
    i0 = np.clip(np.floor(fi).astype(int), 0, nj - 2); j0 = np.floor(fj).astype(int); wi = (fi - i0)[:, None]; wj = (fj - j0)[None, :]; j1 = (j0 + 1) % ni; j0 = j0 % ni
    return (A[i0][:, j0] * (1 - wi) * (1 - wj) + A[i0 + 1][:, j0] * wi * (1 - wj) + A[i0][:, j1] * (1 - wi) * wj + A[i0 + 1][:, j1] * wi * wj).astype(np.float32)
def decode(buf):
    import eccodes
    g = eccodes.codes_new_from_message(buf)
    try:
        k = lambda n: eccodes.codes_get(g, n)
        dla = k('jDirectionIncrementInDegrees') * (1 if k('jScansPositively') else -1)
        v = eccodes.codes_get_values(g)
        return regrid(v, k('latitudeOfFirstGridPointInDegrees'), k('longitudeOfFirstGridPointInDegrees'), dla, k('iDirectionIncrementInDegrees'), k('Ni'), k('Nj'))
    finally: eccodes.codes_release(g)
def to_unit(var, a, src='ec'):
    if var in ('t850', 't2m'): return a - 273.15 if np.nanmean(a) > 150 else a
    if var in ('z500', 'z850'): return a / 9.80665 if np.nanmean(a) > 20000 else a     # geopotential -> height
    if var == 'tp': return a * 1000 if src == 'ec' else a                               # ECMWF m -> mm; GEFS already kg/m² (6-hour sums)
    return a

# ---------- ECMWF (IFS, AIFS)
EC_KEY = {('gh', '500'): 'z500', ('gh', '850'): 'z850', ('z', '500'): 'z500', ('z', '850'): 'z850', ('t', '850'): 't850', ('2t', ''): 't2m', ('tp', ''): 'tp'}
PREFIX = {'ifs': ['ifs/0p25/oper', '0p4-beta/oper', 'ifs/0p4-beta/oper'], 'aifs': ['aifs-single/0p25/oper', 'aifs/0p25/oper']}
_pref = {}
def ec_files(model, d, hh, step):
    ds = d.strftime('%Y%m%d'); key = (model, ds, hh)
    cands = [_pref[key]] if key in _pref else PREFIX[model]
    for p in cands:
        base = f'{EC}/{ds}/{hh:02d}z/{p}/{ds}{hh:02d}0000-{step}h-oper-fc'
        try: idx = get(base + '.index', tries=7)
        except Exception: continue
        _pref[key] = p; return base, [json.loads(l) for l in idx.decode().strip().split('\n')]
    return None, None
def ec_step(model, d, hh, step, ex):
    base, L = ec_files(model, d, hh, step)
    if not L: return None
    out = {}; futs = {}
    for x in L:
        v = EC_KEY.get((x.get('param'), x.get('levelist', '')))
        if v and v not in futs: futs[v] = ex.submit(get, base + '.grib2', (x['_offset'], x['_offset'] + x['_length'] - 1))
    for v, fu in futs.items():
        try: out[v] = to_unit(v, decode(fu.result()))
        except Exception as e: log(model, d, step, v, 'mancante', str(e)[:80])
    return out

# ---------- GEFS ensemble mean
G_TAG = {'HGT:500 mb': 'z500', 'HGT:850 mb': 'z850', 'TMP:850 mb': 't850', 'TMP:2 m above ground': 't2m', 'APCP:surface': 'tp'}
def gefs_step(d, step, ex):
    url = GEFS.format(d=d.strftime('%Y%m%d'), f=step)
    try: L = get(url + '.idx', tries=3).decode().strip().split('\n')
    except Exception: return None
    off = [int(l.split(':')[1]) for l in L]; futs = {}
    for i, l in enumerate(L):
        p = l.split(':'); v = G_TAG.get(p[3] + ':' + p[4])
        if not v or v in futs: continue
        if v == 'tp' and 'acc' not in l: continue
        end = off[i + 1] - 1 if i + 1 < len(L) else off[i] + 3_000_000
        futs[v] = ex.submit(get, url, (off[i], end))
    out = {}
    for v, fu in futs.items():
        try: out[v] = to_unit(v, decode(fu.result()), 'gefs')
        except Exception as e: log('gefs', d, step, v, 'mancante', str(e)[:80])
    return out

def inits(month):
    a = dt.date.fromisoformat(month + '-01'); b = (a + dt.timedelta(days=32)).replace(day=1)
    return [a + dt.timedelta(days=k) for k in range((b - a).days) if (a + dt.timedelta(days=k)).weekday() in (0, 3) and a + dt.timedelta(days=k) < dt.date.today() - dt.timedelta(days=1)]
STEPS = {'ifs': list(range(12, 361, 12)), 'aifs': list(range(12, 361, 12)), 'gefs': list(range(12, 841, 12))}
def build(model, month, ex):
    fn = os.path.join(OUT, f'{model}_{month.replace("-", "")}.npz')
    if os.path.exists(fn): log(fn, 'già presente'); return
    I = inits(month); S = STEPS[model]; F = np.full((len(I), len(S), len(VARS), len(LAT), len(LON)), np.nan, np.float16); ok = []
    with cf.ThreadPoolExecutor(4) as exs:
        for i, d in enumerate(I):
            t0 = time.time(); n = 0
            first = gefs_step(d, S[0], ex) if model == 'gefs' else ec_step(model, d, 0, S[0], ex)
            if first is None: log(model, d, 'non disponibile'); continue
            R = dict(zip(S[1:], exs.map(lambda s: gefs_step(d, s, ex) if model == 'gefs' else ec_step(model, d, 0, s, ex), S[1:]))); R[S[0]] = first
            for j, s in enumerate(S):
                for k, v in enumerate(VARS):
                    if R[s] and v in R[s]: F[i, j, k] = R[s][v].astype(np.float16); n += 1
            if n: ok.append(i)
            log(model, d, 'campi', n, f'{time.time() - t0:.0f} s')
    if not ok: log(model, month, 'nessun dato'); return
    np.savez_compressed(fn, f=F[ok], inits=np.array([I[i].isoformat() for i in ok]), steps=np.array(S), vars=np.array(VARS), lat=LAT, lon=LON)
    log('scritto', fn, os.path.getsize(fn) // 1024, 'kB')
def build_ana(month, ex):
    """IFS analysis (step 0) at 00 and 12 UTC for every day of the month"""
    fn = os.path.join(OUT, f'ana_{month.replace("-", "")}.npz')
    if os.path.exists(fn): return
    a = dt.date.fromisoformat(month + '-01'); b = (a + dt.timedelta(days=32)).replace(day=1)
    days = [a + dt.timedelta(days=k) for k in range((b - a).days) if a + dt.timedelta(days=k) < dt.date.today() - dt.timedelta(days=1)]
    A = np.full((len(days), 2, 4, len(LAT), len(LON)), np.nan, np.float16)
    def one(i, d, h):
        o = ec_step('ifs', d, h, 0, ex2) or {}
        for k, v in enumerate(VARS[:4]):
            if v in o: A[i, h // 12, k] = o[v].astype(np.float16)
    with cf.ThreadPoolExecutor(6) as ex1, cf.ThreadPoolExecutor(24) as ex2:
        globals()['ex2'] = ex2
        list(ex1.map(lambda a_: one(*a_), [(i, d, h) for i, d in enumerate(days) for h in (0, 12)]))
    np.savez_compressed(fn, a=A, days=np.array([d.isoformat() for d in days]), vars=np.array(VARS[:4]), lat=LAT, lon=LON)
    log('analisi', month, 'giorni', len(days), 'valide', int(np.isfinite(A[:, :, 0, 10, 10].astype(float)).sum()))

if __name__ == '__main__':
    months = [a for a in sys.argv[1:] if not a.startswith('--')]
    models = os.environ.get('HIND_MODELS', 'ana,ifs,aifs,gefs').split(',')
    with cf.ThreadPoolExecutor(16) as ex:
        for m in months:
            for mod in models:
                t0 = time.time()
                if mod == 'ana': build_ana(m, ex)
                else: build(mod, m, ex)
                log('==', mod, m, f'{(time.time() - t0) / 60:.1f} min')

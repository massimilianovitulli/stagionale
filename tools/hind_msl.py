"""Past forecasts of the pressure at sea level, beside the fields of tools/hindcast.py (same dates, same grid), plus the mean of the ECMWF ensemble.

  python tools/hind_msl.py <YYYY-MM> [...]      env HIND_MODELS = ana,ifs,aifs,gefs,ens

msl_<model>_<YYYYMM>.npz: f[init, step] (hPa - 1000, float16), steps 12..360 h; msl_ana: a[day, 0/12 UTC].
ens: ECMWF ensemble mean (type 'em' of the 'ep' files), steps 12..240 where published: msl and t850."""
import os, sys, json, time, datetime as dt, concurrent.futures as cf
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hindcast as H
from hindcast import LAT, LON, OUT, log, get, decode, EC, GEFS
S = list(range(12, 361, 12)); hpa = lambda a: ((a / 100 if np.nanmean(a) > 5000 else a) - 1000).astype(np.float32)
def ec(model, d, hh, step):
    base, L = H.ec_files(model, d, hh, step)
    x = next((x for x in L or [] if x.get('param') == 'msl'), None)
    return hpa(decode(get(base + '.grib2', (x['_offset'], x['_offset'] + x['_length'] - 1)))) if x else None
def gefs(d, step):
    u = GEFS.format(d=d.strftime('%Y%m%d'), f=step); L = get(u + '.idx', tries=3).decode().strip().split('\n'); off = [int(l.split(':')[1]) for l in L]
    i = next((i for i, l in enumerate(L) if ':PRMSL:mean sea level:' in l), None)
    return hpa(decode(get(u, (off[i], off[i + 1] - 1 if i + 1 < len(L) else off[i] + 3_000_000)))) if i is not None else None
def ens_index(d):
    """the records of the ensemble mean of one day: {(var, step): (url, offset, length)}"""
    ds = d.strftime('%Y%m%d'); out = {}
    for p in ('ifs/0p25/enfo', '0p4-beta/enfo', 'ifs/0p4-beta/enfo'):
        for h in (240, 360):
            b = f'{EC}/{ds}/00z/{p}/{ds}000000-{h}h-enfo-ep'
            try: I = [json.loads(l) for l in get(b + '.index', tries=2).decode().strip().split('\n')]
            except Exception: continue
            for x in I:
                v = {('msl', ''): 'msl', ('t', '850'): 't850'}.get((x.get('param'), str(x.get('levelist', ''))))
                if v and x.get('type') == 'em' and str(x.get('step', '')).isdigit(): out[(v, int(x['step']))] = (b + '.grib2', x['_offset'], x['_length'])
        if out: break
    return out
def safe(f, *a):
    try: return f(*a)
    except Exception as e: return None
def run(model, month, ex):
    fn = os.path.join(OUT, f'msl_{model}_{month.replace("-", "")}.npz')
    if os.path.exists(fn): return
    t0 = time.time(); nl, no = len(LAT), len(LON)
    if model == 'ana':
        a = dt.date.fromisoformat(month + '-01'); b = (a + dt.timedelta(days=32)).replace(day=1); D = [a + dt.timedelta(days=k) for k in range((b - a).days) if a + dt.timedelta(days=k) < dt.date.today() - dt.timedelta(days=1)]
        A = np.full((len(D), 2, nl, no), np.nan, np.float16); F = {(i, h): ex.submit(safe, ec, 'ifs', d, 12 * h, 0) for i, d in enumerate(D) for h in (0, 1)}
        for k, f in F.items():
            if f.result() is not None: A[k] = f.result()
        np.savez_compressed(fn, a=A, days=np.array([d.isoformat() for d in D])); log('msl ana', month, int(np.isfinite(A[:, :, 5, 5].astype(float)).sum()), 'di', 2 * len(D), f'{time.time() - t0:.0f} s'); return
    I = H.inits(month); vs = ['msl', 't850'] if model == 'ens' else ['msl']; A = np.full((len(I), len(S), len(vs), nl, no), np.nan, np.float16); F = {}
    if model == 'ens':
        X = list(ex.map(lambda d: safe(ens_index, d) or {}, I)); log('ens', month, 'passi', sorted({s for x in X for _, s in x})[:40])
        def one(r, v): a = decode(get(r[0], (r[1], r[1] + r[2] - 1))); return hpa(a) if v == 'msl' else H.to_unit('t850', a)
        for i, x in enumerate(X):
            for (v, s), r in x.items():
                if s in S: F[(i, S.index(s), vs.index(v))] = ex.submit(safe, one, r, v)
    else:
        for i, d in enumerate(I):
            for j, s in enumerate(S): F[(i, j, 0)] = ex.submit(safe, gefs, d, s) if model == 'gefs' else ex.submit(safe, ec, model, d, 0, s)
    for k, f in F.items():
        if f.result() is not None: A[k] = f.result()
    n = int(np.isfinite(A[:, :, 0, 5, 5].astype(float)).sum()); log('msl', model, month, 'campi', n, f'{time.time() - t0:.0f} s')
    if n: np.savez_compressed(fn, f=A, inits=np.array([d.isoformat() for d in I]), steps=np.array(S), vars=np.array(vs))
if __name__ == '__main__':
    with cf.ThreadPoolExecutor(24) as ex:
        for m in sys.argv[1:]:
            for mod in os.environ.get('HIND_MODELS', 'ana,ifs,aifs,gefs,ens').split(','): run(mod, m, ex)

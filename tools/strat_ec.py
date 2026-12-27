"""Stratosphere from ECMWF open data (CC BY 4.0), for the page of the indices:   python tools/strat_ec.py OUTDIR   ->  strat.json
  u    zonal mean of the west wind at 10 hPa, 60 N, m/s, every 24 h to 15 days: 'hr' the high resolution run, 'ens' the 50 members + control (one row each)
  nam  Northern Annular Mode of the high resolution run on the levels of pipeline/nam.py: -(height of the polar cap 65-90 N - normal) / spread, ERA5 1991-2020"""
import os, sys, json, time, datetime as dt, concurrent.futures as cf
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import fcw
from fcw import UTC
def log(*a): print('[stratosfera]', *a, flush=True)
def values(url, r):
    import eccodes
    raw = fcw.get(url, (r['_offset'], r['_offset'] + r['_length'] - 1))
    if not raw: return None
    g = eccodes.codes_new_from_message(raw); q = lambda k: eccodes.codes_get(g, k); v = eccodes.codes_get_values(g).reshape(q('Nj'), q('Ni')); s = q('latitudeOfFirstGridPointInDegrees') < 0; eccodes.codes_release(g); return v[::-1] if s else v      # north first
def idx(u):
    raw = fcw.get(u + '.index', to=60, tries=5); return [json.loads(l) for l in raw.decode().splitlines() if l.strip()] if raw else []
def main(out):
    now = dt.datetime.now(UTC); run = None
    for bk in range(6, 40):
        r = (now - dt.timedelta(hours=bk)).replace(minute=0, second=0, microsecond=0)
        if r.hour % 12: continue
        if idx(f'{r:%Y%m%d}/{r:%H}z/ifs/0p25/enfo/{r:%Y%m%d%H}0000-360h-enfo-ef'): run = r; break
    if not run: log('nessuna corsa'); return
    H = list(range(0, 361, 24)); b = f'{run:%Y%m%d}/{run:%H}z/ifs/0p25/'; J = []; row = 120      # 60 N in a grid of 0.25 degrees from 90 N
    for h in H:
        u = f'{b}enfo/{run:%Y%m%d%H}0000-{h}h-enfo-ef'; I = idx(u); J += [(h, int(r.get('number') or 0), u + '.grib2', r) for r in I if r['param'] == 'u' and str(r.get('levelist')) == '10' and r.get('type') in ('pf', 'cf')]
    log(run, len(J), 'campi dei membri')
    def one(j): v = values(j[2], j[3]); return j[0], j[1], None if v is None else round(float(v[row].mean()), 1)
    with cf.ThreadPoolExecutor(6) as ex: R = list(ex.map(one, J))
    M = sorted({m for _, m, _ in R}); D = {(h, m): x for h, m, x in R}; ens = [[D.get((h, m)) for h in H] for m in M]; hr, nam = [], {}
    cl = json.load(open(os.path.join(HERE, '..', 'pipeline', 'static', 'nam_clim.json'))); LEV = [1000, 925, 850, 700, 500, 300, 250, 200, 150, 100, 50, 10]; la = 90 - .25 * np.arange(101); w = np.cos(np.radians(la)); nam = {l: [] for l in LEV}
    def det(h):
        u = f'{b}oper/{run:%Y%m%d%H}0000-{h}h-oper-fc'; I = idx(u); f = lambda p, l: next((r for r in I if r['param'] == p and str(r.get('levelist')) == str(l)), None); r = f('u', 10); v = r and values(u + '.grib2', r); o = {}
        for l in LEV:
            q = f('gh', l); z = q and values(u + '.grib2', q)
            if z is not None: o[l] = float((z[:101].mean(1) * w).sum() / w.sum())
        return h, None if v is None else round(float(v[row].mean()), 1), o
    with cf.ThreadPoolExecutor(4) as ex: DT = list(ex.map(det, H))
    mids = [15 + 30.4 * m for m in range(12)]; per = lambda a, d: float(np.interp(d, [mids[-1] - 365] + mids + [mids[0] + 365], [a[-1]] + a + [a[0]]))
    for h, u, o in DT:
        hr.append(u); d = (run + dt.timedelta(hours=h)).timetuple().tm_yday
        for l in LEV: nam[l].append(None if l not in o else round(-(o[l] - per(cl['mean'][str(l)], d)) / max(1.6 * per(cl['std'][str(l)], d), 1), 2))
    J = {'run': f'{run:%Y%m%d%H}', 'days': [f'{run + dt.timedelta(hours=h):%Y-%m-%d}' for h in H], 'u': {'hr': hr, 'ens': ens}, 'nam': {'levels': LEV, 'v': [nam[l] for l in LEV]}}
    ok = sum(x is not None for r in ens for x in r); log('membri', len(ens), 'valori', ok, 'vento HRES', hr, 'NAM 10 hPa', nam[10], '1000', nam[1000])
    if ok < 300 or sum(x is not None for x in hr) < 10: log('incompleto'); return
    json.dump(J, open(os.path.join(out, 'strat.json'), 'w'), separators=(',', ':'))
if __name__ == '__main__': main(sys.argv[1])

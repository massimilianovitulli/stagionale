"""MV Deep: high-resolution consensus for Italy over the next 3 days, built from the open ItaliaMeteo models on MeteoHub (CC BY 4.0):
  ICON-2I (2.2 km, last two runs: the older one is a time-lagged member), ICON-2I-RUC (2.2 km, every 3 h, +24 h, last two runs)
  and WRF (1.5 km, ItaliaMeteo-CIMA-LaMMA, when its run is not older than 36 h).
Per period (UTC days and the whole 72 h) and per point:
  - precipitation = probability-matched weighted mean: placed where the weighted mean puts it, with the intensities of the members;
  - fresh snow = the same on the snowfall of the members that give it (1 mm of water = 1 cm of snow);
  - probability of at least 20 mm (days) / 50 mm (72 h) = weighted share of the members above the threshold.
Each period uses the members that cover it. Writes OUT/{var}_{area}_{period}.png + OUT/index.json; published on the branch 'mvdeep'.
Usage: python tools/mvdeep.py OUTDIR [--test]"""
import os, sys, json, re, datetime as dt
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import icon2i as I2
OUT = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('--') else '/tmp/mvdeep'; TEST = '--test' in sys.argv
I2.OUT = OUT
NWP = 'https://meteohub.agenziaitaliameteo.it/nwp/'
def log(*a): print('[mvdeep]', *a, flush=True)
# probability maps: share of members at or above the threshold
I2.VARS['prob'] = ('Probabilità di almeno 20 mm (50 mm sulle 72 h)', '%', [10, 20, 30, 40, 50, 60, 70, 80, 90, 1e9],
                   ['#e2eef9', '#b9d6f2', '#86b8e8', '#4f93d8', '#2f6cc0', '#6d4bb3', '#9c3aa6', '#c4317f', '#e2425a'])

def read_acc(path):
    """accumulated-from-the-start fields {hour: array} on the grid of the file, with 1-D or 2-D lat/lon"""
    import eccodes
    msgs, lat, lon = [], None, None
    with open(path, 'rb') as fh:
        while True:
            g = eccodes.codes_grib_new_from_file(fh)
            if g is None: break
            try:
                k = lambda n: eccodes.codes_get(g, n)
                if lat is None:
                    gt = k('gridType'); ni, nj = k('Ni'), k('Nj')
                    if gt == 'regular_ll':
                        la0, la1, lo0, lo1 = k('latitudeOfFirstGridPointInDegrees'), k('latitudeOfLastGridPointInDegrees'), k('longitudeOfFirstGridPointInDegrees'), k('longitudeOfLastGridPointInDegrees')
                        lat, lon = np.linspace(la0, la1, nj), ((np.linspace(lo0, lo1, ni) + 180) % 360) - 180
                    else:
                        lat = eccodes.codes_get_array(g, 'latitudes').reshape(nj, ni); lon = ((eccodes.codes_get_array(g, 'longitudes').reshape(nj, ni) + 180) % 360) - 180
                    shape = (nj, ni); log('  griglia', gt, ni, nj)
                st0 = eccodes.codes_get(g, 'startStep', ktype=int) if eccodes.codes_is_defined(g, 'startStep') else 0; st1 = eccodes.codes_get(g, 'endStep', ktype=int)
                v = eccodes.codes_get_values(g).reshape(shape).astype(np.float32); v[v > 1e19] = np.nan
                msgs.append((st0, st1, v))
            finally: eccodes.codes_release(g)
    acc = {}
    if msgs and all(m[0] == 0 for m in msgs):
        for a, b, v in msgs: acc[b] = acc.get(b, 0) + v
    else:                                                     # interval accumulations: add them up in time order
        tot = None
        for a, b, v in sorted(msgs, key=lambda m: m[1]):
            tot = v.copy() if tot is None else tot + np.nan_to_num(v); acc[b] = tot.copy()
    acc.setdefault(0, np.zeros(shape, np.float32))
    return lat, lon, acc

def to_grid(lat, lon, A, tlat, tlon):
    """a field of any grid onto the ICON-2I lat/lon grid (bilinear for regular grids, nearest point otherwise)"""
    if lat.ndim == 1:
        from scipy.interpolate import RegularGridInterpolator
        la, Ab = (lat, A) if lat[0] < lat[-1] else (lat[::-1], A[::-1])
        f = RegularGridInterpolator((la, lon), np.nan_to_num(Ab), bounds_error=False, fill_value=np.nan)
        LA, LO = np.meshgrid(tlat, tlon, indexing='ij'); return f(np.stack([LA.ravel(), LO.ravel()], -1)).reshape(LA.shape).astype(np.float32)
    from scipy.spatial import cKDTree
    key = (lat.shape, float(lat[0, 0]), float(lon[0, 0]))
    if to_grid.cache.get('k') != key:
        tr = cKDTree(np.stack([lat.ravel(), lon.ravel() * np.cos(np.radians(42))], -1)); LA, LO = np.meshgrid(tlat, tlon, indexing='ij')
        d, ix = tr.query(np.stack([LA.ravel(), LO.ravel() * np.cos(np.radians(42))], -1)); ix[d > 0.05] = -1; to_grid.cache = {'k': key, 'ix': ix, 'shape': LA.shape}
    ix = to_grid.cache['ix']; out = np.full(ix.shape, np.nan, np.float32); ok = ix >= 0; out[ok] = A.ravel()[ix[ok]]
    return out.reshape(to_grid.cache['shape'])
to_grid.cache = {}

def runs_of(ds):
    t = I2.get(NWP + ds + '/').decode('utf8', 'replace'); return sorted(re.findall(r'href="(\d{10})/"', t))
def fetch(ds, run, var):
    d = I2.get(f'{NWP}{ds}/{run}/{var}/').decode('utf8', 'replace'); f = re.findall(r'href="([^"]+\.grib)"', d)[0]
    p = f'/tmp/mvd_{ds}_{var}.grib'; open(p, 'wb').write(I2.get(f'{NWP}{ds}/{run}/{var}/{f}')); r = read_acc(p); os.remove(p); return r

def members(now):
    """[{name, run, weight, rain:{h:acc}, snow:{h:acc}|None, lat, lon}] on their own grids"""
    M = []
    R = runs_of('ICON-2I_SURFACE_PRESSURE_LEVELS')
    for k, (r, w) in enumerate(zip(reversed(R[-3:]), (0.35, 0.2))):
        try:
            lat, lon, tp = fetch('ICON-2I_SURFACE_PRESSURE_LEVELS', r, 'TOT_PREC')
            if max(tp) < 60: log('ICON-2I', r, 'incompleta'); continue
            sn = None
            try: _, _, s1 = fetch('ICON-2I_SURFACE_PRESSURE_LEVELS', r, 'SNOW_GSP'); _, _, s2 = fetch('ICON-2I_SURFACE_PRESSURE_LEVELS', r, 'SNOW_CON'); sn = {h: s1[h] + s2.get(h, 0) for h in s1}
            except Exception as e: log('neve ICON-2I', r, str(e)[:80])
            M.append(dict(name='ICON-2I', run=dt.datetime.strptime(r, '%Y%m%d%H'), w=w, rain=tp, snow=sn, lat=lat, lon=lon)); log('membro ICON-2I', r, 'passi', len(tp))
        except Exception as e: log('ICON-2I', r, 'non leggibile', str(e)[:100])
        if len([m for m in M if m['name'] == 'ICON-2I']) >= 2: break
    try:
        RR = runs_of('ICON_2I_RUC')
        for r in list(reversed(RR))[:4]:
            if len([m for m in M if m['name'] == 'ICON-2I-RUC']) >= 2: break
            try:
                lat, lon, tp = fetch('ICON_2I_RUC', r, 'TOT_PREC')
                if max(tp) < 18: continue
                sn = None
                try: _, _, s1 = fetch('ICON_2I_RUC', r, 'SNOW_GSP'); _, _, s2 = fetch('ICON_2I_RUC', r, 'SNOW_CON'); sn = {h: s1[h] + s2.get(h, 0) for h in s1}
                except Exception: pass
                M.append(dict(name='ICON-2I-RUC', run=dt.datetime.strptime(r, '%Y%m%d%H'), w=0.15, rain=tp, snow=sn, lat=lat, lon=lon)); log('membro RUC', r)
            except Exception as e: log('RUC', r, str(e)[:80])
    except Exception as e: log('RUC non disponibile', str(e)[:80])
    try:
        RW = runs_of('WRF')
        for r in reversed(RW[-2:]):
            run = dt.datetime.strptime(r, '%Y%m%d%H')
            if (now - run).total_seconds() > 36 * 3600: log('WRF', r, 'troppo vecchia'); break
            try: lat, lon, tp = fetch('WRF', r, 'tp'); M.append(dict(name='WRF 1,5 km', run=run, w=0.3, rain=tp, snow=None, lat=lat, lon=lon)); log('membro WRF', r); break
            except Exception as e: log('WRF', r, str(e)[:80])
    except Exception as e: log('WRF non disponibile', str(e)[:80])
    return M

def period_field(m, kind, t0, t1, tlat, tlon):
    """accumulation of one member between two valid times, on the ICON-2I grid; None if the member does not cover it"""
    D = m[kind]
    if D is None: return None
    a, b = int((t0 - m['run']).total_seconds() // 3600), int((t1 - m['run']).total_seconds() // 3600)
    if a < 0 or b not in D or a not in D: return None
    F = np.maximum(np.nan_to_num(D[b]) - np.nan_to_num(D[a]), 0) * (1 if kind == 'rain' else 1.0)
    if m['lat'].ndim == 1 and len(m['lat']) == len(tlat) and np.allclose(np.sort(m['lat']), tlat) and np.allclose(m['lon'], tlon):
        return F if m['lat'][0] < m['lat'][-1] else F[::-1]
    return to_grid(m['lat'], m['lon'], F, tlat, tlon)

def pm_mean(Fs, W):
    """probability-matched mean: ranks of the weighted mean, values from the pooled members"""
    W = np.array(W) / np.sum(W); mean = np.tensordot(W, np.stack([np.nan_to_num(f) for f in Fs]), 1)
    pool = np.sort(np.concatenate([np.nan_to_num(f).ravel() for f in Fs]))[::-1]; n = len(Fs); G = mean.size
    pick = pool[(np.arange(G) * n + n // 2).clip(0, pool.size - 1)]
    out = np.empty(G, np.float32); out[np.argsort(-mean.ravel(), kind='stable')] = pick; return out.reshape(mean.shape)

def build(M, ref_run, tlat, tlon):
    os.makedirs(OUT, exist_ok=True); per = []
    I2.GEO_CREDIT = 'MV Deep · consenso ' + ', '.join(sorted({m['name'] for m in M})) + ' · ItaliaMeteo-ARPAE, CIMA, LaMMA (CC BY 4.0)'
    SUM = {}
    for a, b in I2.periods(ref_run):
        t0, t1 = ref_run + dt.timedelta(hours=a), ref_run + dt.timedelta(hours=b); key = f'{a:02d}_{b:02d}'; mx, used = {}, {}; whole = (a, b) == (0, 72)
        for var, kind in (('pioggia', 'rain'), ('neve', 'snow')):
            Fs, W, N = [], [], []
            for m in M:
                F = period_field(m, kind, t0, t1, tlat, tlon)
                if F is not None: Fs.append(F); W.append(m['w']); N.append(m['name'] + ' ' + m['run'].strftime('%d/%m %HZ'))
            if whole and var in SUM:               # the 72 h total = sum of the day-by-day consensus (each day with all the members that cover it)
                C = SUM[var]; N = sorted({n for x in SUM[var + '_n'] for n in x})
            elif not Fs: continue
            else:
                C = pm_mean(Fs, W)
                if not whole: SUM[var] = SUM.get(var, 0) + C; SUM.setdefault(var + '_n', []).append(N)
            mx[var] = round(float(np.nanmax(C)), 1); used[var] = N
            ttl = f'MV Deep · {I2.VARS[var][0]} ({I2.VARS[var][1]}) · {t0:%d/%m %H}:00 → {t1:%d/%m %H}:00 UTC · {len(Fs)} membri'
            for ar in I2.AREAS: I2.draw(tlat, tlon, C, var, ar, os.path.join(OUT, f'{var}_{ar}_{key}.png'), ttl)
            if var == 'pioggia' and len(Fs) >= 2:
                th = 50 if (a, b) == (0, 72) else 20; Wn = np.array(W) / np.sum(W)
                P = np.tensordot(Wn, np.stack([(np.nan_to_num(f) >= th).astype(np.float32) for f in Fs]), 1) * 100
                mx['prob'] = int(round(float(P.max())))
                ttl = f'MV Deep · probabilità di almeno {th} mm (%) · {t0:%d/%m %H}:00 → {t1:%d/%m %H}:00 UTC · {len(Fs)} membri'
                for ar in I2.AREAS: I2.draw(tlat, tlon, P, 'prob', ar, os.path.join(OUT, f'prob_{ar}_{key}.png'), ttl)
        per.append({'k': key, 'from': t0.strftime('%Y-%m-%dT%H:00Z'), 'to': t1.strftime('%Y-%m-%dT%H:00Z'), 'max': mx, 'all': (a, b) == (0, 72), 'members': used}); log('periodo', key, mx, {k: len(v) for k, v in used.items()})
    # every 3 hours: rain and fresh snow of each 3-hour window, same consensus with the members that cover it
    st3 = []
    for h in range(0, 72, 3):
        t0, t1 = ref_run + dt.timedelta(hours=h), ref_run + dt.timedelta(hours=h + 3); key = f'h{h:02d}'; mx = {}
        for var, kind in (('pioggia', 'rain'), ('neve', 'snow')):
            Fs, W = [], []
            for m in M:
                F = period_field(m, kind, t0, t1, tlat, tlon)
                if F is not None: Fs.append(F); W.append(m['w'])
            if not Fs: continue
            C = pm_mean(Fs, W); mx[var] = round(float(np.nanmax(C)), 1); mx[var + '_n'] = len(Fs)
            ttl = f'MV Deep · {I2.VARS[var][0]} in 3 ore ({I2.VARS[var][1]}) · {t0:%d/%m %H}:00 → {t1:%d/%m %H}:00 UTC · {len(Fs)} membri'
            for ar in I2.AREAS: I2.draw(tlat, tlon, C, var, ar, os.path.join(OUT, f'{var}_{ar}_{key}.png'), ttl)
        if mx: st3.append({'k': key, 'from': t0.strftime('%Y-%m-%dT%H:00Z'), 'to': t1.strftime('%Y-%m-%dT%H:00Z'), 'max': mx})
    log('passi di 3 ore', len(st3))
    json.dump({'run': ref_run.strftime('%Y-%m-%dT%HZ'), 'model': 'MV Deep', 'periods': per, 'steps3': st3, 'areas': {k: v[0] for k, v in I2.AREAS.items()},
               'legend': {v: [I2.VARS[v][2][:-1], I2.VARS[v][3]] for v in I2.VARS}, 'credit': I2.GEO_CREDIT}, open(os.path.join(OUT, 'index.json'), 'w'))

def main():
    if TEST:
        tlat = np.arange(33.7, 48.91, 0.025); tlon = np.arange(3, 22.001, 0.025); LO, LA = np.meshgrid(tlon, tlat); run = dt.datetime(2026, 12, 18, 12); M = []
        for k, (dx, w, nm, r0) in enumerate([(0, .35, 'ICON-2I', run), (.3, .2, 'ICON-2I', run - dt.timedelta(hours=12)), (-.25, .3, 'WRF 1,5 km', run - dt.timedelta(hours=12))]):
            acc = {h: (min(1, (h + (run - r0).total_seconds() / 3600) / 48) * 110 * np.exp(-((LO - 14.6 - dx) ** 2 / .3 + (LA - 41.2) ** 2 / .15))).astype(np.float32) for h in range(0, 85)}
            M.append(dict(name=nm, run=r0, w=w, rain=acc, snow={h: a * .3 for h, a in acc.items()} if nm != 'WRF 1,5 km' else None, lat=tlat, lon=tlon))
        build(M, run, tlat, tlon); return
    now = dt.datetime.utcnow(); M = members(now)
    ic = [m for m in M if m['name'] == 'ICON-2I']
    if not ic: log('nessuna corsa ICON-2I disponibile'); return
    ref = max(m['run'] for m in ic); g = next(m for m in ic if m['run'] == ref); tlat, tlon = g['lat'], g['lon']
    if tlat[0] > tlat[-1]: tlat = tlat[::-1]
    old = os.path.join(OUT, 'index.json')
    build(M, ref, tlat, tlon)
if __name__ == '__main__': main()

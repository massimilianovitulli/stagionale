"""MV Deep: high-resolution consensus for Italy over the next 3 days, built from the open ItaliaMeteo models on MeteoHub (CC BY 4.0):
  ICON-2I (2.2 km, last two runs: the older one is a time-lagged member), ICON-2I-RUC (2.2 km, every 3 h, +24 h, last two runs)
  and WRF (1.5 km, ItaliaMeteo-CIMA-LaMMA, when its run is not older than 36 h).
Per period (UTC days and the whole 72 h) and per point:
  - precipitation = probability-matched weighted mean: placed where the weighted mean puts it, with the intensities of the members;
  - fresh snow = the same on the snowfall of the members that give it (1 mm of water = 1 cm of snow);
  - probability of at least 20 mm (days) / 50 mm (72 h) = weighted share of the members above the threshold.
Each period uses the members that cover it. Writes OUT/{var}_{area}_{period}.png + OUT/index.json; published on the branch 'mvdeep'.
Usage: python tools/mvdeep.py OUTDIR [--test]"""
import os, sys, json, re, time, datetime as dt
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

RAIN3 = {}; SNOW3 = {}; TTL3 = {}
# areas of Italy for the plain-words summary above the map (by province of each comune)
ZONE_IT = {'Nord-Ovest': 'TO VC NO CN AT AL BI VB AO MI BG BS CO CR LC LO MN PV SO VA MB', 'Liguria': 'GE SP SV IM', 'Nord-Est': 'TN BZ VE VR VI PD TV BL RO UD PN GO TS',
           'Emilia-Romagna': 'BO FE FC MO PR PC RA RE RN', 'Toscana': 'FI AR GR LI LU MS PI PT PO SI', 'Marche e Abruzzo': 'AN AP FM MC PU AQ CH PE TE CB IS',
           'Lazio e Umbria': 'RM FR LT RI VT PG TR', 'Campania': 'NA AV BN CE SA', 'Puglia e Basilicata': 'BA BT BR FG LE TA MT PZ', 'Calabria': 'CZ CS KR RC VV',
           'Sicilia': 'AG CL CT EN ME PA RG SR TP', 'Sardegna': 'CA NU OR SS SU'}
def zone_index(tlat, tlon):
    try: C = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'comuni.json')))
    except Exception as e: log('comuni non trovati', e); return {}
    pz = {p: z for z, L in ZONE_IT.items() for p in L.split()}; out = {}
    for c in C:
        z = pz.get(c[1])
        if not z or not (tlat[0] <= c[2] <= tlat[-1] and tlon[0] <= c[3] <= tlon[-1]): continue
        out.setdefault(z, []).append((int(np.abs(tlat - c[2]).argmin()), int(np.abs(tlon - c[3]).argmin())))
    return {z: (np.array([a for a, b in v]), np.array([b for a, b in v])) for z, v in out.items()}
def zone_sum(C, ZI):
    o = {}
    for z, (ii, jj) in ZI.items():
        v = np.nan_to_num(C[ii, jj]); o[z] = [round(float(np.percentile(v, 90)), 1), round(float(v.max()), 1), round(float((v >= 1).mean() * 100))]
    return o
def build(M, ref_run, tlat, tlon):
    os.makedirs(OUT, exist_ok=True); per = []; ZI = zone_index(tlat, tlon)
    I2.GEO_CREDIT = 'MV Deep · consenso ' + ', '.join(sorted({m['name'] for m in M})) + ' · ItaliaMeteo-ARPAE, CIMA, LaMMA (CC BY 4.0)'
    SUM = {}
    for a, b in I2.periods(ref_run):
        t0, t1 = ref_run + dt.timedelta(hours=a), ref_run + dt.timedelta(hours=b); key = f'{a:02d}_{b:02d}'; mx, used, zs = {}, {}, {}; whole = (a, b) == (0, 72)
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
            if ZI: zs.setdefault(var, zone_sum(C, ZI))
            ttl = f'MV Deep · {I2.VARS[var][0]} ({I2.VARS[var][1]}) · {t0:%d/%m %H}:00 → {t1:%d/%m %H}:00 UTC · {len(Fs)} membri'
            for ar in I2.AREAS: I2.draw(tlat, tlon, C, var, ar, os.path.join(OUT, f'{var}_{ar}_{key}.png'), ttl)
            if var == 'pioggia' and len(Fs) >= 2:
                th = 50 if (a, b) == (0, 72) else 20; Wn = np.array(W) / np.sum(W)
                P = np.tensordot(Wn, np.stack([(np.nan_to_num(f) >= th).astype(np.float32) for f in Fs]), 1) * 100
                mx['prob'] = int(round(float(P.max())))
                ttl = f'MV Deep · probabilità di almeno {th} mm (%) · {t0:%d/%m %H}:00 → {t1:%d/%m %H}:00 UTC · {len(Fs)} membri'
                for ar in I2.AREAS: I2.draw(tlat, tlon, P, 'prob', ar, os.path.join(OUT, f'prob_{ar}_{key}.png'), ttl)
        per.append({'k': key, 'from': t0.strftime('%Y-%m-%dT%H:00Z'), 'to': t1.strftime('%Y-%m-%dT%H:00Z'), 'max': mx, 'all': (a, b) == (0, 72), 'members': used, 'zone': zs}); log('periodo', key, mx, {k: len(v) for k, v in used.items()})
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
            if var == 'pioggia': RAIN3[key] = C
            else: SNOW3[key] = C; TTL3[key] = (t0, t1, len(Fs))
            ttl = f'MV Deep · {I2.VARS[var][0]} in 3 ore ({I2.VARS[var][1]}) · {t0:%d/%m %H}:00 → {t1:%d/%m %H}:00 UTC · {len(Fs)} membri'
            for ar in I2.AREAS: I2.draw(tlat, tlon, C, var, ar, os.path.join(OUT, f'{var}_{ar}_{key}.png'), ttl)
        if mx: st3.append({'k': key, 'from': t0.strftime('%Y-%m-%dT%H:00Z'), 'to': t1.strftime('%Y-%m-%dT%H:00Z'), 'max': mx})
    log('passi di 3 ore', len(st3))
    # rain rate of the consensus on the radar grid (app Italy map, half resolution) for the radar nowcast: it tells where the rain grows or dies
    # along its path (mountains, coasts) and is blended in as the nowcast goes on. mm/h as uint8 (x10, up to 25,5), one layer per 3-hour step, first 24 h
    try:
        R = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'grid', 'meta.json')))['regions']['it']; W_, H_ = R['w'] // 2, R['h'] // 2
        gx = R['lon0'] + (np.arange(W_) + 0.5) * R['nx'] * R['dlon'] / W_; gy = R['lat0'] - (np.arange(H_) + 0.5) * R['ny'] * R['dlat'] / H_
        from scipy import ndimage
        fi = np.interp(gy, tlat, np.arange(len(tlat))); fj = np.interp(gx, tlon, np.arange(len(tlon))); YY, XX = np.meshgrid(fi, fj, indexing='ij')
        keys = [s_['k'] for s_ in st3][:8]; L = []
        for k in keys: L.append(np.clip(np.round(ndimage.map_coordinates(np.nan_to_num(RAIN3[k]) / 3, [YY, XX], order=1) * 10), 0, 255).astype(np.uint8))
        np.savez_compressed(os.path.join(OUT, 'rain_now.npz'), r=np.stack(L), t0=np.array([s_['from'] for s_ in st3][:8]), w=W_, h=H_)
        log('pioggia per il radar', len(L), 'passi')
    except Exception as e: log('pioggia per il radar non scritta', str(e)[:200])
    json.dump({'run': ref_run.strftime('%Y-%m-%dT%HZ'), 'model': 'MV Deep', 'periods': per, 'steps3': st3, 'areas': {k: v[0] for k, v in I2.AREAS.items()},
               'legend': {v: [I2.VARS[v][2][:-1], I2.VARS[v][3]] for v in I2.VARS}, 'credit': I2.GEO_CREDIT}, open(os.path.join(OUT, 'index.json'), 'w'))

# ================= every 3 hours: precipitation type, clouds (low, middle, high, cumulonimbus), 10 m wind and gusts =================
def read_inst(path, steps):
    """instantaneous (or per-hour) fields {step: array} for the wanted steps, on the grid of the file"""
    import eccodes
    out, lat, lon, shape = {}, None, None, None
    with open(path, 'rb') as fh:
        while True:
            g = eccodes.codes_grib_new_from_file(fh)
            if g is None: break
            try:
                st = eccodes.codes_get(g, 'endStep', ktype=int)
                if st not in steps: continue
                if lat is None:
                    k = lambda n: eccodes.codes_get(g, n); gt = k('gridType'); ni, nj = k('Ni'), k('Nj'); shape = (nj, ni)
                    if gt == 'regular_ll':
                        lat = np.linspace(k('latitudeOfFirstGridPointInDegrees'), k('latitudeOfLastGridPointInDegrees'), nj); lon = ((np.linspace(k('longitudeOfFirstGridPointInDegrees'), k('longitudeOfLastGridPointInDegrees'), ni) + 180) % 360) - 180
                    else: lat = eccodes.codes_get_array(g, 'latitudes').reshape(nj, ni); lon = ((eccodes.codes_get_array(g, 'longitudes').reshape(nj, ni) + 180) % 360) - 180
                v = eccodes.codes_get_values(g).reshape(shape).astype(np.float32); v[v > 1e19] = np.nan; out[st] = v
            finally: eccodes.codes_release(g)
    return lat, lon, out
def inst_member(ds, run, var, steps, tlat, tlon):
    d = I2.get(f'{NWP}{ds}/{run}/{var}/').decode('utf8', 'replace'); f = re.findall(r'href="([^"]+\.grib)"', d)[0]
    pth = f'/tmp/mvx_{var}.grib'; open(pth, 'wb').write(I2.get(f'{NWP}{ds}/{run}/{var}/{f}')); lat, lon, F = read_inst(pth, steps); os.remove(pth)
    same = lat is not None and lat.ndim == 1 and len(lat) == len(tlat) and np.allclose(np.sort(lat), tlat) and np.allclose(lon, tlon)
    return {s_: (a if lat[0] < lat[-1] else a[::-1]) if same else to_grid(lat, lon, a, tlat, tlon) for s_, a in F.items()}
def ww_type(w):
    """WMO present-weather code -> 0 none, 1 rain, 2 snow, 3 rain and snow, 4 freezing rain/drizzle"""
    w = np.nan_to_num(w).astype(int)
    return np.select([np.isin(w, [56, 57, 66, 67]), np.isin(w, [68, 69, 83, 84]), np.isin(w, [70, 71, 72, 73, 74, 75, 76, 77, 78, 79, 85, 86, 87, 88]), (w >= 50) & (w <= 99)], [4, 3, 2, 1], 0).astype(np.int8)
def stops(S):
    v = np.array([q[0] for q in S], float); c = np.array([q[1] for q in S], float) / 255
    return lambda x: c[np.clip(np.searchsorted(v, x, 'right') - 1, 0, len(v) - 1)]
PT = {2: stops([(0.1, (165, 225, 150, 235)), (0.5, (85, 190, 85, 240)), (1, (25, 140, 55, 245)), (3, (250, 220, 40, 248)), (6, (250, 150, 20, 250)), (12, (230, 50, 30, 252)), (25, (150, 0, 60, 255))]),
      1: stops([(0.1, (195, 235, 255, 235)), (0.5, (125, 200, 255, 240)), (1, (60, 140, 240, 245)), (3, (30, 80, 220, 248)), (6, (110, 50, 210, 250)), (12, (170, 30, 190, 255))]),
      3: stops([(0.1, (240, 175, 230, 235)), (1, (205, 95, 205, 245)), (4, (140, 30, 150, 252))]),
      4: stops([(0.1, (255, 140, 170, 240)), (1, (230, 30, 90, 250)), (4, (150, 0, 50, 255))])}
# areas of the snow map on the 500 m relief (Emilia: Apennine snow with cold air trapped in the Po valley, a local case)
AREAS5 = {'nordovest': I2.AREAS['nordovest'], 'emilia': ('Emilia e Appennino', (9.2, 12.9, 43.6, 45.2)), 'nordest': I2.AREAS['nordest'], 'centro': I2.AREAS['centro'], 'sud': I2.AREAS['sud'], 'sicilia': I2.AREAS['sicilia'], 'sardegna': I2.AREAS['sardegna']}
MIX_RGBA = (0.62, 0.85, 0.50, 0.9)          # light green: rain and snow mixed (sleet)
def paint_snowmix(Z):
    """fresh snow in 3 hours with the usual colours, plus light green where most models give rain and snow mixed
    and the snow does not settle (under 2 cm): wet snow, sleet, the rain-snow boundary"""
    s = np.nan_to_num(Z['s']); L = I2.VARS['neve'][2]; C = np.array([[int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)] + [1.0] for c in I2.VARS['neve'][3]], np.float32)
    out = np.zeros(s.shape + (4,), np.float32); k = np.clip(np.searchsorted(L, s, 'right') - 1, 0, len(C) - 1); m = s >= L[0]; out[m] = C[k[m]]
    mx = (Z['mix'] > 0.5) & (s < 2); out[mx] = MIX_RGBA; return out
def paint_ptype(Z):
    a, t = Z['amt'], Z['typ']; out = np.zeros(a.shape + (4,), np.float32)
    for k, fn in PT.items():
        m = (t == k) & (a >= 0.1)
        if m.any(): out[m] = fn(a[m])
    return out
SKY = (78, 150, 222)
CL_W, CL_G = np.array((255, 255, 255)) / 255, np.array((138, 144, 154)) / 255      # thin cloud: white and see-through; compact (100%): grey and opaque
def _cloud(c, out, grey=CL_G):
    """clouds over the clear sky: colour from white to grey and opacity from 30% to 100% as the cover goes from 0 to 100%"""
    c = np.clip(c, 0, 1)[..., None]; a = np.where(c > 0.05, 0.3 + 0.7 * c, 0)
    rgb = CL_W * (1 - c) + grey * c; out[..., :3] = rgb * a + out[..., :3] * (1 - a); out[..., 3:] = a + out[..., 3:] * (1 - a); return out
def paint_clouds(Z):
    out = np.zeros(Z['high'].shape + (4,), np.float32); out[..., :3] = np.array(SKY) / 255; out[..., 3] = 0.72     # clear sky: light blue, like a satellite picture
    h, m, l = (np.clip(Z[k] / 100, 0, 1) for k in ('high', 'mid', 'low'))
    tot = 1 - (1 - 0.6 * h) * (1 - m) * (1 - l)                         # total cover; high veils count less
    _cloud(tot, out)
    # cumulonimbus: from grey to dark grey with the share of models that see one (a proxy of how deep and organised the storm cloud is)
    p = Z['cb']; cb = p >= 0.2; f = np.clip((p - 0.2) / 0.8, 0, 1)[..., None]
    dark = np.array((112, 116, 124)) / 255 * (1 - f) + np.array((38, 40, 46)) / 255 * f
    out[..., :3] = np.where(cb[..., None], dark, out[..., :3]); out[..., 3] = np.where(cb, 0.96, out[..., 3])
    return out
def paint_layer(Z, nm, rgb, amax):
    """one cloud layer alone: light blue where the sky is clear, white and see-through for thin cloud, grey and opaque when compact"""
    out = np.zeros(Z[nm].shape + (4,), np.float32); out[..., :3] = np.array(SKY) / 255; out[..., 3] = 0.72
    return _cloud(Z[nm] / 100, out, np.array(rgb) / 255)
def paint_cb(Z):
    """cumulonimbus: share of the models with lightning potential (20-50% light, from 50% red)"""
    p = Z['cb']; out = np.zeros(p.shape + (4,), np.float32)
    out[p >= 0.2] = (0.98, 0.70, 0.35, 0.75); out[p >= 0.5] = (0.82, 0.12, 0.10, 0.9); out[p >= 0.8] = (0.55, 0.05, 0.12, 0.95); return out
CLOUD_ONE = {'nubib': ('low', (128, 134, 144), 0.95, 'nuvolosità bassa (sotto 2 km)'), 'nubim': ('mid', (146, 152, 162), 0.93, 'nuvolosità media (2-6 km)'),
             'nubia': ('high', (176, 182, 192), 0.9, 'nuvolosità alta (sopra 6 km)')}
W_LEV = {'vento': [5, 10, 15, 20, 30, 40, 50, 60, 75, 90, 110, 1e9], 'raffiche': [20, 30, 40, 50, 60, 70, 80, 90, 100, 120, 140, 1e9]}
W_COL = ['#e8f4f8', '#c3e6ee', '#8fd3d9', '#5cbfb0', '#7fc65c', '#d8d43a', '#f2a72e', '#ea6a2a', '#d4302b', '#a3195b', '#6d1a7a']
Q_LEV = [0, 200, 400, 600, 800, 1000, 1200, 1400, 1600, 1800, 2000, 2200, 2400, 2600, 2800, 3000, 1e9]
Q_COL = ['#4a54c4', '#5a74d8', '#6f93e6', '#8eb0ee', '#b3cbf1', '#d6e2f1', '#ecebe4', '#f3e2c6', '#f2d2a8', '#efbf8a', '#e9a96f', '#e09257', '#d27b45', '#bf6538', '#a8512f', '#8f402a']
I2.VARS['quota'] = ('Quota neve (colori) e zero termico (linee ogni 100 m)', 'm', Q_LEV, Q_COL)
T_LEV = [-1e9] + list(range(-20, 41, 2)) + [1e9]
T_COL = ['#3b0f70', '#45208a', '#4b3aa3', '#4a57b6', '#4674c2', '#4a90c8', '#56a9c8', '#6cbfc2', '#8cd0b9', '#b2ddb2', '#d6e8aa', '#eef0a6', '#fbe79a', '#fdd486', '#fcbd72',
         '#f9a35f', '#f3874f', '#e96a43', '#db4f3a', '#c83833', '#b1262e', '#972029', '#7c1a24', '#62141f', '#4b1019', '#380c13', '#2a090e', '#1f070a', '#170507', '#100304', '#0b0203', '#070102']
I2.VARS['t2m'] = ('Temperatura a 2 m (°C), rilievo a 500 m', '°C', T_LEV, T_COL[:len(T_LEV) - 1])
I2.VARS['vento'] = ('Vento medio a 10 m', 'km/h', W_LEV['vento'], W_COL); I2.VARS['raffiche'] = ('Raffiche massime a 10 m', 'km/h', W_LEV['raffiche'], W_COL)
I2.VARS['tipo'] = ('Tipo di precipitazione', 'mm', [0.1, 1e9], ['#000000']); I2.VARS['nubi'] = ('Nuvolosità', '%', [0, 1e9], ['#000000'])
def extra(ref_run, tlat, tlon, now, st3):
    """members: last two ICON-2I runs (and RUC for the first 24 h), the same weights as the precipitation consensus"""
    R = runs_of('ICON-2I_SURFACE_PRESSURE_LEVELS'); mem = []
    for r, w in zip(reversed(R[-2:]), (0.35, 0.2)):
        rr = dt.datetime.strptime(r, '%Y%m%d%H')
        if rr <= ref_run: mem.append(('ICON-2I_SURFACE_PRESSURE_LEVELS', r, rr, w))
    try:
        RR = runs_of('ICON_2I_RUC')
        for r in list(reversed(RR))[:2]: mem.append(('ICON_2I_RUC', r, dt.datetime.strptime(r, '%Y%m%d%H'), 0.15))
    except Exception as e: log('RUC', str(e)[:80])
    wins = [(h, ref_run + dt.timedelta(hours=h), ref_run + dt.timedelta(hours=h + 3)) for h in range(0, 72, 3)]
    def steps_for(rr, t0, t1, hourly=False):
        a, b = int((t0 - rr).total_seconds() // 3600), int((t1 - rr).total_seconds() // 3600)
        return list(range(a + 1, b + 1)) if hourly else [b]
    def collect(var, hourly):
        """{member index: {step: field}} for all windows"""
        out = {}
        for i, (ds, r, rr, w) in enumerate(mem):
            want = set(s_ for _, t0, t1 in wins for s_ in steps_for(rr, t0, t1, hourly) if s_ >= 0)
            try: out[i] = inst_member(ds, r, var, want, tlat, tlon); log('  ', var, ds, r, len(out[i]))
            except Exception as e: log('  manca', var, ds, r, str(e)[:80])
        return out
    info = {x['k']: x for x in st3}
    FG = fine_grid(tlat, tlon); log('rilievo 500 m', 'sì' if FG is not None else 'no')
    # --- precipitation type
    WW = collect('WW', True)
    for h, t0, t1 in wins:
        key = f'h{h:02d}'; amt = RAIN3.get(key)
        if amt is None: continue
        votes = np.zeros((5,) + amt.shape, np.float32)
        for i, F in WW.items():
            rr, w = mem[i][2], mem[i][3]
            for s_ in steps_for(rr, t0, t1, True):
                if s_ in F: t = ww_type(F[s_]); [votes.__setitem__(c, votes[c] + w * (t == c)) for c in (1, 2, 3, 4)]
        if not votes[1:].sum(): continue
        typ = np.where(votes[1:].sum(0) > 0, votes[1:].argmax(0) + 1, 1).astype(np.int8)
        share = {n: round(float(((typ == c) & (amt >= 0.1)).sum() / max(1, (amt >= 0.1).sum()) * 100)) for c, n in ((2, 'neve'), (3, 'mista'), (4, 'gelicidio'))}
        info.setdefault(key, {}).setdefault('max', {})['tipo'] = share
        ttl = f'MV Deep · tipo di precipitazione in 3 ore · {t0:%d/%m %H}:00 → {t1:%d/%m %H}:00 UTC'
        for ar in I2.AREAS: I2.draw(tlat, tlon, {'amt': amt, 'typ': typ}, 'tipo', ar, os.path.join(OUT, f'tipo_{ar}_{key}.png'), ttl, paint=paint_ptype)
        # fresh snow map of the same window redrawn with the rain-and-snow (sleet) zones in light green
        mix = ((typ == 3) & (amt >= 0.1)).astype(np.float32)
        if key in SNOW3 and mix.any():
            a_, b_, n_ = TTL3[key]; info[key]['max']['mista'] = round(float(mix.sum() / max(1, (amt >= 0.1).sum()) * 100))
            ttl = f'MV Deep · neve fresca in 3 ore (cm) e pioggia mista a neve (verde) · {a_:%d/%m %H}:00 → {b_:%d/%m %H}:00 UTC · {n_} membri'
            for ar in I2.AREAS: I2.draw(tlat, tlon, {'s': SNOW3[key], 'mix': mix}, 'neve', ar, os.path.join(OUT, f'neve_{ar}_{key}.png'), ttl, paint=paint_snowmix)
    del WW; log('tipo di precipitazione fatto')
    # --- clouds and cumulonimbus (lightning potential)
    CL = {v: collect(v, False) for v in ('CLCL', 'CLCM', 'CLCH')}; LP = collect('LPI', True)
    for h, t0, t1 in wins:
        key = f'h{h:02d}'; L = {}
        for v, nm in (('CLCL', 'low'), ('CLCM', 'mid'), ('CLCH', 'high')):
            Fs, W = [], []
            for i, F in CL[v].items():
                s_ = steps_for(mem[i][2], t0, t1)[0]
                if s_ in F: Fs.append(np.nan_to_num(F[s_])); W.append(mem[i][3])
            if Fs: L[nm] = np.tensordot(np.array(W) / sum(W), np.stack(Fs), 1)
        if len(L) < 3: continue
        Fs, W = [], []
        for i, F in LP.items():
            ss = [F[s_] for s_ in steps_for(mem[i][2], t0, t1, True) if s_ in F]
            if ss: Fs.append((np.nanmax(np.stack(ss), 0) >= 1.5).astype(np.float32)); W.append(mem[i][3])
        L['cb'] = np.tensordot(np.array(W) / sum(W), np.stack(Fs), 1) if Fs else np.zeros_like(L['low'])
        info.setdefault(key, {}).setdefault('max', {})['nubi'] = {'cb': round(float((L['cb'] >= 0.5).mean() * 100), 1)}
        ttl = f'MV Deep · nuvolosità (basse, medie, alte) e cumulonembi · {t1:%d/%m %H}:00 UTC'
        for ar in I2.AREAS: I2.draw(tlat, tlon, L, 'nubi', ar, os.path.join(OUT, f'nubi_{ar}_{key}.png'), ttl, paint=paint_clouds)
        for v, (nm, rgb, amax, lab) in CLOUD_ONE.items():
            t_ = f'MV Deep · {lab} · {t1:%d/%m %H}:00 UTC'
            for ar in I2.AREAS: I2.draw(tlat, tlon, L, 'nubi', ar, os.path.join(OUT, f'{v}_{ar}_{key}.png'), t_, paint=lambda Z, nm=nm, rgb=rgb, amax=amax: paint_layer(Z, nm, rgb, amax))
        t_ = f'MV Deep · cumulonembi (quota di modelli con fulmini possibili) · {t0:%d/%m %H}:00 → {t1:%d/%m %H}:00 UTC'
        for ar in I2.AREAS: I2.draw(tlat, tlon, L, 'nubi', ar, os.path.join(OUT, f'cb_{ar}_{key}.png'), t_, paint=paint_cb)
    del CL, LP; log('nubi fatte')
    # --- 10 m wind (vector mean, speed from the mean of the speeds) and gusts
    U, V, G = collect('U_10M', False), collect('V_10M', False), collect('VMAX_10M', True)
    for h, t0, t1 in wins:
        key = f'h{h:02d}'; us, vs, sp, W, gs, WG = [], [], [], [], [], []
        for i in U:
            s_ = steps_for(mem[i][2], t0, t1)[0]
            if s_ in U[i] and i in V and s_ in V[i]: u_, v_ = np.nan_to_num(U[i][s_]), np.nan_to_num(V[i][s_]); us.append(u_); vs.append(v_); sp.append(np.hypot(u_, v_)); W.append(mem[i][3])
        for i in G:
            ss = [G[i][s_] for s_ in steps_for(mem[i][2], t0, t1, True) if s_ in G[i]]
            if ss: gs.append(np.nan_to_num(np.nanmax(np.stack(ss), 0))); WG.append(mem[i][3])
        if not us: continue
        w_ = np.array(W) / sum(W); u = np.tensordot(w_, np.stack(us), 1); v = np.tensordot(w_, np.stack(vs), 1); spd = np.tensordot(w_, np.stack(sp), 1) * 3.6
        info.setdefault(key, {}).setdefault('max', {})['vento'] = round(float(np.nanmax(spd)))
        ttl = f'MV Deep · vento medio a 10 m (km/h) · {t1:%d/%m %H}:00 UTC'
        for ar in I2.AREAS: I2.draw(tlat, tlon, {'s': spd, 'u': u, 'v': v}, 'vento', ar, os.path.join(OUT, f'vento_{ar}_{key}.png'), ttl,
                                    paint=lambda Z: _wfill(Z['s'], 'vento'), arrows=True)
        if gs:
            gst = np.tensordot(np.array(WG) / sum(WG), np.stack(gs), 1) * 3.6; info[key]['max']['raffiche'] = round(float(np.nanmax(gst)))
            ttl = f'MV Deep · raffiche massime a 10 m (km/h) · {t0:%d/%m %H}:00 → {t1:%d/%m %H}:00 UTC'
            for ar in I2.AREAS: I2.draw(tlat, tlon, {'s': gst, 'u': u, 'v': v}, 'raffiche', ar, os.path.join(OUT, f'raffiche_{ar}_{key}.png'), ttl, paint=lambda Z: _wfill(Z['s'], 'raffiche'), arrows=True)
    log('vento fatto')
    # --- snow level (colours) and freezing level (isolines every 100 m, each one labelled)
    HZ, SL = collect('HZEROCL', False), collect('SNOWLMT', False)
    from scipy import ndimage
    for h, t0, t1 in wins:
        key = f'h{h:02d}'; hz, sl, W, WS = [], [], [], []
        for i in HZ:
            s_ = steps_for(mem[i][2], t0, t1)[0]
            if s_ in HZ[i]: hz.append(HZ[i][s_]); W.append(mem[i][3])
            if i in SL and s_ in SL[i]: sl.append(SL[i][s_]); WS.append(mem[i][3])
        if not hz: continue
        bad = lambda a: np.where((a > 6000) | (a < -500), np.nan, a)    # undefined (frozen ground, missing): the model writes huge values
        hz = [bad(a) for a in hz]; sl = [bad(a) for a in sl]
        z0 = np.nansum(np.stack(hz) * np.array(W)[:, None, None], 0) / np.nansum(np.isfinite(np.stack(hz)) * np.array(W)[:, None, None], 0)
        if sl:
            S_ = np.stack(sl); q = np.nansum(np.nan_to_num(S_) * np.array(WS)[:, None, None], 0) / np.maximum(np.nansum(np.isfinite(S_) * np.array(WS)[:, None, None], 0), 1e-6)
            q = np.where(np.isfinite(S_).any(0), q, z0 - 300)
        else: q = z0 - 300                       # no snowfall limit given: about 300 m below the freezing level
        cold = ~np.isfinite(z0)                  # freezing level below the ground: snow down to the ground there
        q = np.where(cold | ~np.isfinite(q), 0, np.clip(q, 0, None))
        idx = ndimage.distance_transform_edt(cold, return_distances=False, return_indices=True)
        z0f = z0[tuple(idx)] if cold.any() and (~cold).any() else np.nan_to_num(z0, nan=0)
        z0s = ndimage.gaussian_filter(z0f, 2.5); z0s[ndimage.binary_dilation(cold, iterations=2)] = np.nan
        if not np.isfinite(z0s).any(): continue
        info.setdefault(key, {}).setdefault('max', {})['quota'] = {'min': int(np.nanmin(q)), 'zmin': int(np.nanmin(z0s)), 'zmax': int(np.nanmax(z0s))}
        lv = np.arange(max(0, (np.nanmin(z0s) // 100) * 100), min(np.nanmax(z0s), 4500) + 100, 100)
        ttl = f'MV Deep · quota neve (colori) e zero termico (linee ogni 100 m) · {t1:%d/%m %H}:00 UTC'
        if FG is not None:
            qf = FG['up'](q); zf = FG['up'](ndimage.gaussian_filter(z0f, 2.5)); zf[FG['up'](np.isnan(z0s).astype(np.float32)) > 0.5] = np.nan;   # fill before upsampling: no jagged lines at the edges of the cold areas
            gnd = (FG['z'] >= qf) & (FG['z'] > 50)
            info[key]['max']['quota']['suolo'] = round(float(gnd.mean() * 100), 1)
            for ar in I2.AREAS: I2.draw(FG['lat'], FG['lon'], {'q': qf, 'z': zf, 'g': gnd.astype(np.float32)}, 'quota', ar, os.path.join(OUT, f'quota_{ar}_{key}.png'), ttl,
                                        paint=lambda Z: _qfill(Z['q'], Z['g']), contour=('z', lv, 100), k=1)
            # fresh snow on the 500 m relief: the consensus precipitation of the window falls as snow where the terrain is above the snow
            # level (all snow 150 m above it, all rain 150 m below), mixed in between; snow depth from water with a ratio rising with height
            P3 = RAIN3.get(key)
            if P3 is not None:
                Pf = np.clip(FG['up'](np.nan_to_num(P3)), 0, None); d = FG['z'] - qf
                frac = np.clip((d + 150) / 300, 0, 1); cm = Pf * frac * (0.7 + 0.4 * np.clip(d / 1000, 0, 1))      # wet heavy snow near the snow level (about 7:1), drier higher up
                mix = ((frac > 0.1) & (frac < 0.9) & (Pf >= 0.2)).astype(np.float32)      # from 120 m under the limit of the model, which is a wet bulb of +1.3 °C: dew point and wet flakes are already in it, nothing to add
                info[key]['max']['neve5'] = round(float(np.nanmax(cm)), 1)
                ttl = f'MV Deep · neve fresca in 3 ore sul rilievo a 500 m (cm) e pioggia mista a neve (verde) · {t0:%d/%m %H}:00 → {t1:%d/%m %H}:00 UTC'
                for ar, bb in AREAS5.items():
                    I2.AREAS.setdefault(ar, bb); I2.draw(FG['lat'], FG['lon'], {'s': cm, 'mix': mix}, 'neve', ar, os.path.join(OUT, f'neve5_{ar}_{key}.png'), ttl, paint=paint_snowmix, k=1)
                for ar in AREAS5:
                    if ar not in ('nordovest', 'nordest', 'centro'): I2.AREAS.pop(ar, None)
        else:
            for ar in I2.AREAS: I2.draw(tlat, tlon, {'q': q, 'z': z0s}, 'quota', ar, os.path.join(OUT, f'quota_{ar}_{key}.png'), ttl,
                                        paint=lambda Z: _qfill(Z['q']), contour=('z', lv, 100))
    log('quota neve e zero termico fatti')
    # --- 2 m temperature brought onto the 500 m relief
    if FG is not None:
        T2 = collect('T_2M', False)
        for h, t0, t1 in wins:
            key = f'h{h:02d}'; Fs, W = [], []
            for i in T2:
                s_ = steps_for(mem[i][2], t0, t1)[0]
                if s_ in T2[i]: Fs.append(T2[i][s_]); W.append(mem[i][3])
            if not Fs: continue
            A = np.stack(Fs); A = A - 273.15 if np.nanmean(A) > 150 else A
            T = np.nansum(A * np.array(W)[:, None, None], 0) / np.nansum(np.isfinite(A) * np.array(W)[:, None, None], 0)
            tf = downscale_t(T.astype(np.float32), FG)
            info.setdefault(key, {}).setdefault('max', {})['t2m'] = {'min': round(float(np.nanmin(tf)), 1), 'max': round(float(np.nanmax(tf)), 1)}
            ttl = f'MV Deep · temperatura a 2 m sul rilievo a 500 m · {t1:%d/%m %H}:00 UTC'
            for ar in I2.AREAS: I2.draw(FG['lat'], FG['lon'], {'t': tf}, 't2m', ar, os.path.join(OUT, f't2m_{ar}_{key}.png'), ttl, paint=lambda Z: _tfill(Z['t']), k=1)
        log('temperatura a 2 m fatta')
def fine_grid(tlat, tlon):
    """the 0.005° grid of the Copernicus relief and helpers to bring model fields (2.2 km) onto it"""
    D = I2.dem()
    if D is None: return None
    from scipy import ndimage
    flat, flon, z = D['lat'], D['lon'], D['z'].astype(np.float32)
    fi = np.interp(flat, tlat, np.arange(len(tlat))); fj = np.interp(flon, tlon, np.arange(len(tlon)))
    FI, FJ = np.meshgrid(fi, fj, indexing='ij')
    up = lambda A: ndimage.map_coordinates(np.nan_to_num(A, nan=np.nanmean(A)), [FI, FJ], order=1, mode='nearest').astype(np.float32)
    # orography as the model sees it: the relief averaged on the 2.2 km cells and smoothed
    zi = np.interp(tlat, flat, np.arange(len(flat))); zj = np.interp(tlon, flon, np.arange(len(flon)))
    zm = ndimage.gaussian_filter(ndimage.uniform_filter(z, 5), 1.5)
    ZM = ndimage.map_coordinates(zm, np.meshgrid(zi, zj, indexing='ij'), order=1).astype(np.float32)
    return dict(lat=flat, lon=flon, z=z, up=up, zmodel=ZM)
def downscale_t(T, G):
    """2 m temperature on the 500 m relief: local vertical gradient of the model (regression of T on height in ~35 km windows,
    from -9.8 to +6 °C/km so that valley inversions survive; -6.5 where the ground is flat), applied to the height difference"""
    from scipy import ndimage
    z = G['zmodel']; m = lambda a: ndimage.uniform_filter(a, 15)
    cov = m(T * z) - m(T) * m(z); var = m(z * z) - m(z) ** 2
    lap = np.where(var > 150 ** 2, np.clip(cov / np.maximum(var, 1), -0.0098, 0.006), -0.0065)
    return G['up'](T) + G['up'](lap) * (G['z'] - G['up'](z))
def _tfill(t):
    lev = np.array(T_LEV); c = np.array([[int(h[k:k + 2], 16) / 255 for k in (1, 3, 5)] for h in T_COL]); i = np.clip(np.searchsorted(lev, t, 'right') - 1, 0, len(T_COL) - 1)
    out = np.zeros(t.shape + (4,), np.float32); out[..., :3] = c[i]; out[..., 3] = 0.9; return out
def _qfill(q, g=None):
    lev = Q_LEV; c = np.array([[int(h[k:k + 2], 16) / 255 for k in (1, 3, 5)] for h in Q_COL]); i = np.clip(np.searchsorted(lev, q, 'right') - 1, 0, len(Q_COL) - 1)
    out = np.zeros(q.shape + (4,), np.float32); out[..., :3] = c[i]; out[..., 3] = 0.78
    if g is not None: m = g > 0.5; out[m] = (0.97, 0.98, 1.0, 0.95)      # terrain above the snow level: snow reaches the ground
    return out
def _wfill(sp, var):
    lev = W_LEV[var]; c = np.array([[int(h[k:k + 2], 16) / 255 for k in (1, 3, 5)] for h in W_COL]); i = np.clip(np.searchsorted(lev, sp, 'right') - 1, -1, len(W_COL) - 1)
    out = np.zeros(sp.shape + (4,), np.float32); m = i >= 0; out[m, :3] = c[i[m]]; out[m, 3] = 0.82; return out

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
    build(M, ref, tlat, tlon)
    J = json.load(open(os.path.join(OUT, 'index.json')))
    try: extra(ref, tlat, tlon, now, J.get('steps3', []))
    except Exception as e: log('mappe aggiuntive non completate:', str(e)[:200])
    J['legend'].update({v: [I2.VARS[v][2][:-1], I2.VARS[v][3]] for v in ('vento', 'raffiche', 'quota')}); J['legend']['t2m'] = [T_LEV[1:-1], T_COL[1:len(T_LEV) - 1]]; J['extra'] = sorted({f.split('_')[0] for f in os.listdir(OUT) if f.split('_')[0] in ('tipo', 'nubi', 'nubib', 'nubim', 'nubia', 'cb', 'vento', 'raffiche', 'quota', 't2m', 'neve5')}); J['areas5'] = {k: v[0] for k, v in AREAS5.items()}
    J['made'] = int(time.time()); json.dump(J, open(os.path.join(OUT, 'index.json'), 'w'))
if __name__ == '__main__': main()

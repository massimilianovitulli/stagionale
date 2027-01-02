"""Foreclime – weekly build: downloads, scenario clustering, 5-km downscaling, grids + data.json for the app."""
import os, sys, json, math, shutil, datetime as dt, numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import core as C
import fetch as F
from scipy.stats import norm
OUT_GRID = os.path.join(ROOT, 'grid'); OUT_DATA = os.path.join(ROOT, 'data')
CFG = json.load(open(os.path.join(HERE, 'config.json')))
MESI = ['', 'gen', 'feb', 'mar', 'apr', 'mag', 'giu', 'lug', 'ago', 'set', 'ott', 'nov', 'dic']
def lab(d0, d1):
    return f'{d0.day}–{d1.day} {MESI[d1.month]}' if d0.month == d1.month else f'{d0.day} {MESI[d0.month]}–{d1.day} {MESI[d1.month]}'
def log(*a): print('[build]', *a, flush=True)

# ---------------- points ----------------
def frange(a, b, s): return [round(a + i * s, 3) for i in range(int(round((b - a) / s)) + 1)]
DENSE = [(x, y) for y in frange(33, 72, 2.5) for x in frange(-25, 45, 2.5)] + [(x, y) for y in frange(36, 47.25, 0.75) for x in frange(6, 19.5, 0.75)]
CLUS = [(x, y) for y in frange(35, 65, 10) for x in frange(-20, 40, 10)] + [(9.2, 45.5), (11.3, 43.8), (12.5, 41.9), (14.3, 40.9), (16.9, 41.1), (13.4, 38.1), (9.1, 39.2), (13.4, 42.4)]
IT_CL = [i for i, (x, y) in enumerate(CLUS) if 6 <= x <= 19 and 36 <= y <= 47.5]

VER_PTS = [(7.69, 45.07), (9.19, 45.46), (12.33, 45.44), (11.34, 44.49), (11.25, 43.77), (12.5, 41.9), (14.21, 42.46), (14.27, 40.85), (16.87, 41.12), (15.8, 40.64), (13.36, 38.12), (9.11, 39.22)]
def norms():
    p = os.path.join(HERE, 'static', 'norms_tmax.json')
    if os.path.exists(p): return json.load(open(p))
    log('calcolo una tantum delle norme 1991–2020 (ERA5) per la verifica')
    res = F.era5(VER_PTS, '1991-01-01', '2020-12-31')
    out = []
    for r in res:
        t = r['daily']['time']; v = r['daily']['temperature_2m_max']; acc = np.zeros(366); n = np.zeros(366)
        for d, x in zip(t, v):
            if x is None: continue
            k = dt.date.fromisoformat(d).timetuple().tm_yday - 1; acc[k] += x; n[k] += 1
        m = acc / np.maximum(n, 1); m = np.convolve(np.r_[m[-15:], m, m[:15]], np.ones(31) / 31, 'same')[15:-15]
        out.append([round(float(x), 2) for x in m])
    json.dump(out, open(p, 'w')); return out
def observed_anomaly(a, b):
    N_ = norms(); res = F.era5(VER_PTS, a.isoformat(), b.isoformat()); an_ = []
    for r, nm in zip(res, N_):
        for d, x in zip(r['daily']['time'], r['daily']['temperature_2m_max']):
            if x is not None: an_.append(x - nm[dt.date.fromisoformat(d).timetuple().tm_yday - 1])
    return float(np.mean(an_)) if an_ else None

def main():
    today = dt.date.fromisoformat(os.environ.get('RUN_DATE', dt.date.today().isoformat()))
    log('data di riferimento', today)
    # ---------- download ----------
    # weekly anomalies (EC46) change every day; monthly ones (SEAS5) only with the monthly run: kept between the daily runs
    s5m = F.seas5_month(today)
    an = {'weekly': F.cached(f'anomw_{today}.json', lambda: F.anomalies(DENSE, 'weekly')),
          'monthly': F.kept('anom_monthly', lambda m: m.get('run') == s5m and m.get('n') == len(DENSE), lambda: ({'run': s5m, 'n': len(DENSE)}, F.anomalies(DENSE, 'monthly')))}
    # light extra fields (soil moisture, cloud cover) on a coarse subset: Italy every 0.5°, Europe every 1.5°
    XPTS = [p for p in DENSE if (6 <= p[0] <= 19 and 36 <= p[1] <= 47.5 and abs(p[0] * 2 - round(p[0] * 2)) < 1e-6 and abs(p[1] * 2 - round(p[1] * 2)) < 1e-6)
            or (not (6 <= p[0] <= 19 and 36 <= p[1] <= 47.5) and abs(p[0] / 1.5 - round(p[0] / 1.5)) < 1e-6 and abs(p[1] / 1.5 - round(p[1] / 1.5)) < 1e-6)]
    try: soil = F.cached(f'extra_{today}.json', lambda: F.extra(XPTS))
    except Exception as e: soil = None; log('suolo e nuvole non scaricati:', e)
    log('punti per suolo e nuvole:', len(XPTS))
    m46 = F.cached(f'ec46_{today}.json', lambda: F.members_ec46(CLUS))
    cpc = F.cached(f'cpc_{today}.json', F.cpc)
    try: cpc['vortex'] = F.cached(f'vortex_{today}.json', F.vortex)
    except Exception as e: log('vortice da GFS non disponibile:', e); cpc['vortex'] = None
    try: cpc['hflux'] = F.cached(f'hflux_{today}.json', F.heatflux)
    except Exception as e: log('flusso di calore da GFS non disponibile:', e); cpc['hflux'] = None
    try: cpc['iod'] = F.iod()
    except Exception as e: log('IOD non disponibile:', e); cpc['iod'] = None
    try: cpc['block'] = F.cached(f'block_{today}.json', F.blocking)
    except Exception as e: log('blocchi non calcolati:', e); cpc['block'] = None
    try:
        import sea as SEA_; t_, xs_, ys_, an_ = SEA_.oisst()
        box = lambda a0, a1, o0, o1, ex=lambda x, y: False: [a for x, y, a in zip(xs_, ys_, an_) if a0 <= y <= a1 and o0 <= x <= o1 and not ex(x, y)]
        med = box(30, 46, -5.5, 36.5, lambda x, y: (x < 0 and y > 41) or (x > 27 and y > 40.5)); atl = box(40, 65, -25, -5)   # no Bay of Biscay, no Black Sea
        cpc['sst'] = {'date': t_, 'med': round(float(np.mean(med)), 2) if med else None, 'atl': round(float(np.mean(atl)), 2) if atl else None}; log('anomalia del mare', cpc['sst'])
    except Exception as e: log('anomalia del mare non disponibile:', e); cpc['sst'] = None
    # ---------- intervals: 6 weeks + 3 fortnights ----------
    wt = [dt.date.fromisoformat(t) for t in an['weekly'][0]['weekly']['time']]
    w0 = max([t for t in wt if t <= today] or [wt[0]])
    weeks_avail = [t for t in wt if t >= w0][:6]
    iv = [(t, t + dt.timedelta(days=6), 'w') for t in weeks_avail]
    s = iv[-1][1] + dt.timedelta(days=1)
    for k in range(3): iv.append((s + dt.timedelta(days=14 * k), s + dt.timedelta(days=14 * k + 13), 'f'))
    D0 = iv[0][0]; NDAY = (iv[-1][1] - D0).days + 1
    s5a = min(a for a, b, k in iv if k == 'f' or (a - today).days >= 33)
    # SEAS5 members: one download covers the next ~3 weeks of daily runs (same monthly run, window with 21 days to spare)
    s5b = iv[-1][1] + dt.timedelta(days=21)
    ms5 = F.kept('seas5_members', lambda m: m.get('run') == s5m and m.get('n') == len(CLUS) and m.get('a', '9') <= s5a.isoformat() and m.get('b', '0') >= iv[-1][1].isoformat(),
                 lambda: ({'run': s5m, 'n': len(CLUS), 'a': s5a.isoformat(), 'b': s5b.isoformat()}, F.members_seas5(CLUS, s5a, s5b)))
    labels = [lab(a, b) for a, b, _ in iv]
    log('intervalli', labels)
    # ---------- ensemble-mean anomalies at dense points per interval ----------
    def mean_anom(var, a, b, kind):
        vals = []
        for pw, pm in zip(an['weekly'], an['monthly']):
            if kind == 'w':
                tt = pw['weekly']['time']; v = pw['weekly'].get(var)
                x = v[tt.index(a.isoformat())] if a.isoformat() in tt and v else None
            else:
                tt = [dt.date.fromisoformat(t) for t in pm['monthly']['time']]; v = pm['monthly'].get(var) or []
                acc, wsum = 0, 0
                for d in range((b - a).days + 1):
                    day = a + dt.timedelta(days=d); key = day.replace(day=1)
                    if key in tt and v[tt.index(key)] is not None: acc += v[tt.index(key)]; wsum += 1
                x = acc / wsum if wsum else None
            vals.append(np.nan if x is None else float(x))
        return np.array(vals)
    # ---------- member deviations at cluster points ----------
    def member_block(src, a, b, var):
        """returns array [members, points] of interval-mean values (absolute)."""
        res = []
        for p in src:
            d = p['daily']; tt = [dt.date.fromisoformat(t) for t in d['time']]
            idx = [i for i, t in enumerate(tt) if a <= t <= b]
            keys = sorted(k for k in d if k.startswith(var))
            row = [np.nanmean([d[k][i] if d[k][i] is not None else np.nan for i in idx]) if idx else np.nan for k in keys]
            res.append(row)
        L = min(len(r) for r in res); return np.array([r[:L] for r in res], dtype=float).T
    tvar = lambda src: 'temperature_2m_mean' if any('temperature_2m_mean' in k for k in src[0]['daily']) else 'temperature_2m_max'
    has_p = lambda src: any(k.startswith('pressure_msl_mean') for k in src[0]['daily'])
    def kmeans(X, k, it=60, seeds=12):
        best = None; rng = np.random.default_rng(0)
        for s_ in range(seeds):
            c = X[rng.choice(len(X), k, replace=False)]
            for _ in range(it):
                lab_ = np.argmin(((X[:, None] - c[None]) ** 2).sum(-1), 1)
                c = np.array([X[lab_ == j].mean(0) if (lab_ == j).any() else c[j] for j in range(k)])
            sse = ((X - c[lab_]) ** 2).sum()
            if best is None or sse < best[0]: best = (sse, lab_, c)
        return best[1]
    def silhouette(X, lab_):
        D = np.sqrt(((X[:, None] - X[None]) ** 2).sum(-1)); s_ = []
        for i in range(len(X)):
            same = lab_ == lab_[i]; a_ = D[i, same].sum() / max(same.sum() - 1, 1)
            b_ = min(D[i, lab_ == j].mean() for j in set(lab_) if j != lab_[i])
            s_.append((b_ - a_) / max(a_, b_))
        return float(np.mean(s_))
    SC = []   # per interval: dict(probs, devT[s, pts], devP[s, pts], memT_it[m])
    for a, b, kind in iv:
        src = m46 if kind == 'w' and (a - today).days < 33 else ms5
        T = member_block(src, a, b, tvar(src))
        P = member_block(src, a, b, 'pressure_msl_mean') if has_p(src) else None
        ok = ~np.isnan(T).any(1)
        if P is not None: ok &= ~np.isnan(P).any(1)
        T = T[ok]; P = P[ok] if P is not None else None
        dT = T - T.mean(0); dP = (P - P.mean(0)) if P is not None else np.zeros_like(dT)
        # A/B: the members split by temperature (A warmer, B colder); C/D: the same members split by pressure
        # (C higher pressure over Italy = anticyclonic, D lower = perturbed). Each pair adds up to 100%.
        it_w = np.where(np.isin(np.arange(dT.shape[1]), IT_CL), 2.0, 1.0)
        XT = dT * it_w / (dT.std() + 1e-6); lT = kmeans(XT, 2)
        if min(np.bincount(lT, minlength=2)) < 2: lT = (dT[:, IT_CL].mean(1) < np.median(dT[:, IT_CL].mean(1))).astype(int)   # degenerate split: halves around the median
        itT = np.array([dT[lT == j][:, IT_CL].mean() for j in range(2)]); oT = list(np.argsort(-itT))
        res = {'n': len(dT), 'k': 2, 'sil': [round(silhouette(XT, lT), 3)]}
        for nm, j in zip(('A', 'B'), oT): res[nm] = dict(p=float((lT == j).mean()), dT=dT[lT == j].mean(0), dP=dP[lT == j].mean(0))
        if P is not None and dP.std() > 1e-3:
            XP = dP * it_w / (dP.std() + 1e-6); lP = kmeans(XP, 2)
            itP = np.array([dP[lP == j][:, IT_CL].mean() if (lP == j).any() else 0 for j in range(2)]); oP = list(np.argsort(-itP))
            if min(np.bincount(lP, minlength=2)) >= 2:
                for nm, j in zip(('C', 'D'), oP): res[nm] = dict(p=float((lP == j).mean()), dT=dT[lP == j].mean(0), dP=dP[lP == j].mean(0))
                res['sil'].append(round(silhouette(XP, lP), 3))
        names = [n for n in ('A', 'B', 'C', 'D') if n in res]
        itm = dT[:, IT_CL].mean(1); res['itdev'] = itm
        SC.append(res)
        log(lab(a, b), 'membri', len(dT), 'scenari', {nm: round(res[nm]['p'], 2) for nm in names}, 'silhouette', res['sil'])
    # optional manual override from config (probabilities per interval)
    ov = CFG.get('scenarioOverride')
    if ov:
        for i, s_ in enumerate(SC):
            if str(i) in ov: [s_[k_].__setitem__('p', v) for k_, v in ov[str(i)].items() if k_ in s_]
    # ---------- fields ----------
    dx, dy = zip(*DENSE); cx, cy = zip(*CLUS)
    os.makedirs(OUT_GRID, exist_ok=True)
    stats = {'areas': {}, 'iv': []}
    it = C.LAND & (C.ELEV < 1000)
    MASK = {'CN': it & (C.LA >= 42.3) & (C.LO <= 14.5), 'CS': it & (C.LA < 42.3) & (C.LO >= 12.4),
            'Nord': it & (C.LA >= 44.0) & (C.LO >= 6.6) & (C.LO <= 14.0), 'Centro': it & (C.LA >= 41.6) & (C.LA < 44.0) & (C.LO >= 9.9) & (C.LO <= 16.0),
            'Sud': it & (C.LA < 41.6) & (C.LA >= 37.9) & (C.LO >= 13.6) & (C.LO <= 18.6),
            'Isole': it & (((C.LO >= 8.1) & (C.LO <= 9.9) & (C.LA >= 38.8) & (C.LA <= 41.3)) | ((C.LO >= 12.3) & (C.LO <= 15.7) & (C.LA >= 36.6) & (C.LA <= 38.3)))}
    REGS = {'Nord-Ovest': (6.6, 10.2, 44.0, 46.3), 'Nord-Est': (10.2, 13.9, 44.4, 46.6), 'Centro tirrenico': (10.0, 13.6, 41.2, 44.0), 'Centro adriatico': (12.8, 15.2, 41.7, 44.0),
            'Sud': (13.9, 18.6, 38.0, 41.7), 'Sicilia': (12.3, 15.7, 36.6, 38.3), 'Sardegna': (8.1, 9.9, 38.8, 41.3)}
    RMASK = {n: C.LAND & (C.ELEV < 500) & (C.LO >= a) & (C.LO <= b) & (C.LA >= c) & (C.LA <= d) for n, (a, b, c, d) in REGS.items()}
    MNT = {'Alpi': (6.6, 13.8, 45.5, 47.2), 'Appennino settentrionale': (9.2, 12.4, 43.6, 44.6), 'Appennino centrale': (12.5, 14.6, 41.6, 43.2), 'Appennino meridionale': (14.6, 16.6, 39.3, 41.4)}
    MMASK = {n: C.LAND & (C.ELEV > 200) & (C.LO >= a) & (C.LO <= b) & (C.LA >= c) & (C.LA <= d) for n, (a, b, c, d) in MNT.items()}
    SEA = {'Mar Ligure': (7.8, 10.2, 43.3, 44.3), 'Alto Adriatico': (12.3, 14.2, 44.2, 45.6), 'Medio e basso Adriatico': (14.0, 18.5, 40.6, 43.8), 'Tirreno': (10.0, 15.0, 38.6, 42.4)}
    SMASK = {n: ~C.LAND & (C.LO >= a) & (C.LO <= b) & (C.LA >= c) & (C.LA <= d) for n, (a, b, c, d) in SEA.items()}
    POINTS = json.load(open(os.path.join(HERE, 'points.json')))
    pstats = {n: [] for n in POINTS}
    slead = []
    for i, ((a, b, kind), sc) in enumerate(zip(iv, SC)):
        days = (b - a).days + 1; mid = a + dt.timedelta(days=days // 2)
        coff = C.clim_offset(mid.timetuple().tm_yday)
        lead = (mid - today).days; slead.append(round(0.45 + 0.85 * min(lead, 80) / 80, 2))
        Tm = C.interp_points(dx, dy, mean_anom('temperature_2m_anomaly', a, b, kind))
        Pm = C.interp_points(dx, dy, mean_anom('precipitation_anomaly', a, b, kind))
        Mm = C.interp_points(dx, dy, mean_anom('pressure_msl_anomaly', a, b, kind))
        # precipitation anomaly from Open-Meteo is in mm (weekly sum) -> convert to % of climatology
        if kind == 'f': Pm = Pm * days / 30.5     # monthly anomaly (mm/month) -> period total
        clim_mm = C.PJAN_OR * days / 30.5
        Ppct = np.clip(100 * Pm / np.maximum(clim_mm, 5), -95, 250)
        names = [n for n in ('A', 'B', 'C', 'D') if n in sc]
        F_ = {}
        for nm in names:
            dT = C.interp_points(cx, cy, sc[nm]['dT']); dP = C.interp_points(cx, cy, sc[nm]['dP'])
            t_ls = Tm + dT; msl = Mm + dP
            p_ls = np.clip(Ppct - 6.0 * dP, -95, 250)
            z = 8.0 * msl + 2.5 * t_ls
            F_[nm] = C.downscale(t_ls, p_ls, z, days, coff, slead[-1], nm, mid.timetuple().tm_yday)
        for n in ('C', 'D'):
            if n not in F_: F_[n] = F_['A' if n == 'C' else 'B']
        for k_, key in C.KEYS.items():
            for r in C.REG:
                im = np.dstack([C.enc(C.crop(F_[n][key], r), k_) for n in ('A', 'B', 'C')])
                Image.fromarray(im, 'RGB').save(os.path.join(OUT_GRID, f'{k_}_{r}_{i}.png'), optimize=True)
                d4 = C.enc(C.crop(F_['D'][key], r), k_)                  # scenario D in a second image (red channel)
                Image.fromarray(np.dstack([d4, d4, d4]), 'RGB').save(os.path.join(OUT_GRID, f'{k_}_{r}_{i}d.png'), optimize=True)
        for r in C.REG:
            sc_ = C.enc(C.crop(F_['A']['sclim'], r), 's')
            Image.fromarray(np.dstack([sc_, sc_, sc_]), 'RGB').save(os.path.join(OUT_GRID, f'sc_{r}_{i}.png'), optimize=True)
        P_ = {n: sc[n]['p'] for n in ('A', 'B')}; P2 = {n: sc[n]['p'] for n in ('C', 'D') if n in sc}
        rec = {'probs': {n: P_[n] / sum(P_.values()) for n in P_}, 'probs2': {n: P2[n] / sum(P2.values()) for n in P2} if P2 else {}, 'days': days, 'coff': coff}
        for n in names:
            f = F_[n]
            rec[n] = dict(areas={k_: float(f['tmax'][m].mean()) for k_, m in MASK.items()},
                          reg={k_: dict(tmean=float(f['tmean'][m].mean()), p=float(f['panom'][m].mean()), z=float(f['z'][m].mean()), snow=float(f['snow'][m].mean()), fog=float(f['fog'][m].mean()), stag=float(f['stag'][m].mean())) for k_, m in RMASK.items()},
                          mnt={k_: float(np.median(f['snowlevel'][m])) for k_, m in MMASK.items()},
                          mnt0={k_: float(np.median(C.snow_level(coff, mid.timetuple().tm_yday)[m])) for k_, m in MMASK.items()},
                          sea={k_: dict(u=float(f['u'][m].mean()), v=float(f['v'][m].mean()), sp=float(np.hypot(f['u'][m], f['v'][m]).mean())) for k_, m in SMASK.items()},
                          jet={'Europa': float(f['uj'][(C.LO >= -10) & (C.LO <= 30) & (C.LA >= 40) & (C.LA <= 60)].mean()), 'Italia': float(f['uj'][(C.LO >= 6) & (C.LO <= 19) & (C.LA >= 37) & (C.LA <= 47)].mean())})
        stats['iv'].append(rec)
        for pn, pv in POINTS.items():
            yy, xx = C.cell(pv['lat'], pv['lon'])
            pstats[pn].append({n: dict(tmax=float(F_[n]['tmax'][yy, xx]), tmin=float(F_[n]['tmin'][yy, xx]), tmean=float(F_[n]['tmean'][yy, xx]), fog=float(F_[n]['fog'][yy, xx]),
                                       z=float(F_[n]['z'][yy, xx])) for n in names})
        log('intervallo', i, labels[i], 'fatto')
    # ---------- static layers ----------
    for r in C.REG:
        tj = C.enc(C.crop(C.TSL, r), 'c'); pj = C.enc(C.crop(C.PJAN_OR, r), 'cp')   # R = January mean T at sea level, G = monthly precipitation (mm)
        Image.fromarray(np.dstack([tj, pj, tj]), 'RGB').save(os.path.join(OUT_GRID, f'clim_{r}.png'), optimize=True)
    for r in C.REG:
        p = os.path.join(OUT_GRID, f'static_{r}.png')
        if not os.path.exists(p):
            land = C.crop(C.LAND.astype(float), r); el = C.crop(np.clip(C.ELEV, 0, 4080), r)
            Image.fromarray(np.dstack([(land > 0.5).astype(np.uint8) * 255, np.round(el / 16).astype(np.uint8), np.zeros_like(el, dtype=np.uint8)]), 'RGB').save(p, optimize=True)
    # ---------- data.json ----------
    import assemble
    prev = json.load(open(os.path.join(OUT_DATA, 'data.json'))) if os.path.exists(os.path.join(OUT_DATA, 'data.json')) else None
    CFG2 = dict(CFG); CFG2['_obs_fn'] = lambda a, b: observed_anomaly(a, b)
    # ---------- teleconnection indices projected from the model pressure fields (EC46 weekly, SEAS5 monthly, scenario deviations) ----------
    try:
        def near(pts, x, y): return int(np.argmin([(px - x) ** 2 + (py - y) ** 2 for px, py in pts]))
        CEN = {'weu': [(0, 52), (10, 52)], 'wru': [(40, 52), (45, 55)], 'azz': (-25, 38), 'isl': (-22.5, 63), 'irl': (-22.5, 55.5), 'sca': (20, 60.5), 'pol': [(x, 70.5) for x in (-20, -10, 0, 10, 20, 30, 40)], 'mid': [(x, 45.5) for x in (-20, -10, 0, 10, 20, 30, 40)]}
        CCL = {'weu': [(0, 50), (10, 50)], 'wru': [(40, 50), (40, 55)], 'azz': (-20, 35), 'isl': (-20, 65), 'irl': (-20, 55), 'sca': (20, 65), 'pol': [(x, 65) for x in (-20, -10, 0, 10, 20, 30, 40)], 'mid': [(x, 45) for x in (-20, -10, 0, 10, 20, 30, 40)]}
        proj = {k: {'mid': [], 'A': [], 'B': []} for k in ('NAO', 'AO', 'EA', 'SCAND', 'EAWR')}
        for i, (a, b, kind) in enumerate(iv):
            M = mean_anom('pressure_msl_anomaly', a, b, kind)
            g = lambda key: float(np.nanmean([M[near(DENSE, *q)] for q in (CEN[key] if isinstance(CEN[key], list) else [CEN[key]])]))
            sd = 1.0 if kind == 'w' else 0.8                                                  # longer averages vary less
            base = {'NAO': (g('azz') - g('isl')) / (9 * sd), 'AO': (g('mid') - g('pol')) / (6 * sd), 'EA': -g('irl') / (7 * sd), 'SCAND': g('sca') / (6 * sd), 'EAWR': (g('weu') - g('wru')) / (8 * sd)}
            sc = SC[i]
            def dev(nm, key):
                q = CCL[key]; ids = [near(CLUS, *x) for x in (q if isinstance(q, list) else [q])]
                return float(np.mean(sc[nm]['dP'][ids])) if nm in sc else 0.0
            for nm in ('A', 'B'):
                d = {'NAO': (dev(nm, 'azz') - dev(nm, 'isl')) / (9 * sd), 'AO': (dev(nm, 'mid') - dev(nm, 'pol')) / (6 * sd), 'EA': -dev(nm, 'irl') / (7 * sd), 'SCAND': dev(nm, 'sca') / (6 * sd), 'EAWR': (dev(nm, 'weu') - dev(nm, 'wru')) / (8 * sd)}
                for k_ in proj: proj[k_][nm].append(round(float(base[k_] + d[k_]), 2) if np.isfinite(base[k_]) else None)
            for k_ in proj: proj[k_]['mid'].append((a - D0).days + (b - a).days / 2)
        cpc['proj'] = proj; log('indici dai campi di pressione:', {k_: proj[k_]['A'][:3] for k_ in proj})
    except Exception as e:
        import traceback; traceback.print_exc(); log('indici dai modelli non calcolati:', e)
    try:
        import nam; cpc['nam'] = nam.run(today)
    except Exception as e:
        import traceback; traceback.print_exc(); log('NAM non calcolato:', e)
    D = assemble.make(today, D0, NDAY, iv, labels, SC, stats, pstats, POINTS, slead, cpc, prev, CFG2)
    D['coffDaily'] = [round(C.clim_offset((D0 + dt.timedelta(days=k)).timetuple().tm_yday), 2) for k in range(NDAY)]
    if prev: shutil.copy(os.path.join(OUT_DATA, 'data.json'), os.path.join(OUT_DATA, 'prev.json'))
    json.dump(D, open(os.path.join(OUT_DATA, 'data.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
    meta = json.load(open(os.path.join(OUT_GRID, 'meta.json')))
    meta['enc'] = C.ENC; meta['slead'] = slead; meta['n'] = len(iv); meta['labels'] = labels
    meta['scales'].update({
        'f': dict(lev=[0, 0.5, 1, 2, 3, 4, 5, 7, 10, 15], col=['#f7f4ea', '#ece6d2', '#ddd5bb', '#c9c0a4', '#b3aa90', '#9a927b', '#807966', '#655f51', '#4a463c'], label='Giorni con nebbia o forte inversione nel periodo', land=True),
        'q': dict(lev=[0, 200, 400, 600, 800, 1000, 1200, 1500, 1800, 2200, 2600, 3500], col=['#3b0f70', '#5a2a8c', '#6d4ea6', '#7f72bf', '#8f95d3', '#a3b5e1', '#bcd2ec', '#d6e6f3', '#eaf2f8', '#f6f9fb', '#ffffff'], label='Quota neve media durante le precipitazioni (m) · viola = neve fino a quote basse', land=True),
        'a': dict(lev=[0, 0.2, 0.35, 0.5, 0.65, 0.8, 1.01], col=['#e5f5e0', '#c7e9c0', '#fdd49e', '#fdae6b', '#e6550d', '#a63603'], label='Rischio di ristagno dell\'aria (accumulo di inquinanti): verde basso, marrone alto', land=True)})
    for k, v in {'t': 'Temperatura massima: scostamento dalla media 1991–2020 (°C, media del periodo) · bianco = entro ±0,25 °C', 'n': 'Temperatura minima: scostamento dalla media 1991–2020 (°C, media del periodo) · bianco = entro ±0,25 °C', 'p': 'Precipitazioni: scostamento dalla media 1991–2020 (%) · marrone = più secco, verde = più piovoso', 's': 'Neve fresca cumulata nel periodo (cm)', 'z': 'Geopotenziale a 850 hPa: scostamento dalla media 1991–2020 (m) · A = alta, B = bassa · grigio = rilievi oltre 1.500 m', 'j': 'Vento zonale a 250 hPa: scostamento dalla media 1991–2020 (m/s) · viola = getto più forte da ovest, arancio = più debole · frecce = vento anomalo'}.items():
        if k in meta['scales']: meta['scales'][k]['label'] = v
    log('fatto:', len(iv), 'intervalli')
    try:
        import mv
        try: prof = F.cached(f'prof850_{today}.json', lambda: F.profile_850(CLUS))
        except Exception as e: prof = None; log('profilo 2 m - 850 hPa non disponibile:', e)
        try: h6 = F.cached(f'h6_{today}.json', lambda: F.members_6h(CLUS))
        except Exception as e: h6 = None; log('dati a 6 ore non disponibili:', e)
        sc_mv = mv.run(today, D0, labels, iv=iv, an=an, DENSE=DENSE, CLUS=CLUS, m46=m46, ms5=ms5, D=D, kinds=[k for _, _, k in iv], prof=prof, h6=h6)
        for k_, src in (('v', 't'), ('w', 'p')): sc_mv[k_]['col'] = meta['scales'][src]['col']
        meta['scales'].update(sc_mv)
    except Exception as e:
        import traceback; traceback.print_exc(); log('MV Model non aggiornato:', e)
    try:      # after the 15th day: weather regimes and probabilities of weeks 3-5, from what is already here
        import oltre
        q = oltre.run(today, m46, an['weekly'], DENSE, CLUS, os.path.join(HERE, '..', 'data', 'oltre15.json')); log('dopo i 15 giorni:', [w['r'] for w in q['w']] if q else 'nessun dato')
    except Exception as e:
        import traceback; traceback.print_exc(); log('dopo i 15 giorni non calcolato:', e)
    try:
        import layers
        meta['scales'].update(layers.run(iv, XPTS, soil, OUT_GRID)); meta['enc'] = C.ENC
    except Exception as e:
        import traceback; traceback.print_exc(); log('livelli extra non calcolati:', e)
    json.dump(meta, open(os.path.join(OUT_GRID, 'meta.json'), 'w'), ensure_ascii=False)
    log('budget API usato in questa esecuzione:', round(F.TOTAL[0]), 'chiamate equivalenti')

if __name__ == '__main__':
    main()

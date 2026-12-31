"""MV Model (beta 0.2) – single-scenario European model.

For every period of the app (6 weeks + 3 fortnights) and every point of a European grid (5° in Europe, 1.5° in Italy):
  1. anomalies of the mean temperature (°C) and of precipitation (%) from ECMWF EC46 (weekly), ECMWF SEAS5 (monthly,
     weighted on the days of the period) and NOAA GEFS (first 5 weeks, from its members against ERA5 normals);
  2. bias correction and inverse-error weights per model and lead time, learned from the verification against ERA5;
  3. a drift driven by large-scale predictors (NAO, AO, polar vortex, QBO, zonal wind, MJO, ENSO, Eurasian snow) whose
     coefficients start from physical priors and are re-estimated (ridge regression) as verifications accumulate.
Spaghetti: the real EC46 and SEAS5 members at the cluster points are re-centred on the MV Model and perturbed with
parameters drawn inside their ranges (bias scaling, spread inflation, predictor coefficients), creating new members.
"""
import os, json, math, time, datetime as dt, numpy as np
from PIL import Image
import fetch as F
import core as C
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
STATE = os.path.join(HERE, 'static', 'mv_state.json'); NORMS = os.path.join(HERE, 'static', 'mv_norms.json')
OUT = os.path.join(ROOT, 'data', 'mv.json'); GRID = os.path.join(ROOT, 'grid')
VERSION = 'beta 0.4'
NORM_YEARS = ('2011-01-01', '2020-12-31')   # ERA5 normals (10 years, close to the hindcast period of the models)
NORMS_PER_RUN = 30                          # one-off normals are downloaded progressively to respect the free API limits
NSYN = 50                                   # synthetic members in the spaghetti
MODELS = ['EC46', 'SEAS5', 'GEFS', 'GEM', 'UKMO', 'C3S-UKMO', 'C3S-MF', 'C3S-DWD', 'C3S-CMCC', 'C3S-NCEP', 'C3S-JMA', 'C3S-ECCC']
LCLASS = lambda lead_days: 0 if lead_days < 7 else 1 if lead_days < 14 else 2 if lead_days < 28 else 3 if lead_days < 42 else 4
LCNAME = ['settimana 1', 'settimana 2', 'settimane 3–4', 'settimane 5–6', 'oltre 6 settimane']
PRIOR = {'EC46': {'t': [0.9, 1.6, 2.3, 2.6, 2.9], 'p': [900, 1300, 1700, 1800, 1900]},
         'SEAS5': {'t': [1.4, 2.0, 2.4, 2.6, 2.7], 'p': [1200, 1500, 1750, 1800, 1850]},
         'GEFS': {'t': [1.0, 1.8, 2.6, 3.0, 9.9], 'p': [1000, 1400, 1900, 2100, 9e9]},
         'GEM': {'t': [1.1, 1.9, 2.7, 3.0, 9.9], 'p': [1050, 1450, 1950, 2100, 9e9]},
         'UKMO': {'t': [0.85, 1.7, 9.9, 9.9, 9.9], 'p': [880, 1350, 9e9, 9e9, 9e9]}}
for _c in ('C3S-UKMO', 'C3S-MF', 'C3S-DWD', 'C3S-CMCC', 'C3S-NCEP', 'C3S-JMA', 'C3S-ECCC'):   # seasonal systems: little skill in the first weeks
    PRIOR[_c] = {'t': [2.2, 2.5, 2.6, 2.7, 2.8], 'p': [1500, 1700, 1800, 1850, 1900]}
C3S_NAME = {'ukmo': 'C3S-UKMO', 'meteo_france': 'C3S-MF', 'dwd': 'C3S-DWD', 'cmcc': 'C3S-CMCC', 'ncep': 'C3S-NCEP', 'jma': 'C3S-JMA', 'eccc': 'C3S-ECCC'}
C3S_NPZ = os.path.join(HERE, 'static', 'c3s.npz'); C3S_META = os.path.join(HERE, 'static', 'c3s.json')
PRIOR_N = 30
# predictors: (key in data.json indices name prefix, label, prior coefficient °C per unit, range, scale used to normalise)
# All coefficients are ZERO since 25 Dec 2026. On eleven winters never used to choose anything (2016-2026) the old weights (NAO 0.25, AO 0.2, wind 0.03,
# QBO 0.01, NAM 0.25, El Nino -0.05, snow -0.1) made the temperature worse than saying nothing beyond 20 days, in Italy and in most of Europe. Four of them are
# the same signal counted four times. The single signal that replaces them (artico(), tools/idx_weight.py) runs in parallel, on trial: docs/studio-segnali.md.
PRED = [('NAO', 'NAO', 0.0, (0.0, 0.0)), ('AO', 'AO', 0.0, (0.0, 0.0)), ('Vortice', 'Vortice polare (anomalia vento 10 hPa)', 0.0, (0.0, 0.0)),
        ('QBO', 'QBO (vento a 30 hPa)', 0.0, (0.0, 0.0)), ('Circolazione', 'Flusso di calore a 100 hPa', 0.0, (0.0, 0.0)),       # the places stay, so the archived forecasts can still be read
        ('MJO', 'MJO (ampiezza)', 0.0, (0.0, 0.0)), ('NAM – modo anulare a 100', 'NAM a 100 hPa', 0.0, (0.0, 0.0)), ('El Niño', 'El Niño (Niño 3.4)', 0.0, (0.0, 0.0)), ('Neve', 'Neve in Eurasia', 0.0, (0.0, 0.0))]
ARTICO = os.path.join(HERE, 'static', 'mv_artico.json')
def artico(D, today):
    """the single Arctic signal of today (standard units, mean of five days around today), None out of November-March or when an index is missing"""
    if today.month not in (11, 12, 1, 2, 3) or not os.path.exists(ARTICO): return None
    J = json.load(open(ARTICO)); m = str(today.month); q = 0.0
    try: i0 = (today - dt.date.fromisoformat(D['d0'])).days
    except Exception: i0 = 0
    # the wind is an anomaly in the app: its mean is already out
    for key, n, v in zip(('NAO', 'AO', 'Vortice', 'NAM – modo anulare a 100'), J['names'], J['v']):
        o = next((x for x in D.get('indices', []) if x['n'].startswith(key)), None)
        if not o or o.get('today') is None: return None
        a, b = o.get('A') or [], o.get('B') or []; w = [(x + y) / 2 for x, y in list(zip(a, b))[max(0, i0 - 2):i0 + 3] if x is not None and y is not None]; x = float(np.mean(w)) if len(w) >= 3 else float(o['today'])
        q += v * (x - (0.0 if n == 'u60_10' else J['mu'][n][m])) / J['sd'][n][m]
    return float(q)
def artico_gain(lead):
    """0 until day 17 (there the models already know the signal: adding it made GEFS worse), whole from day 24, fading out from day 50 to 63"""
    return float(np.clip((lead - 17) / 7, 0, 1) * np.clip((63 - lead) / 13, 0, 1))
def artico_weight(pts, lead):
    """degC per unit of the signal at the points, between the fields of day 27 and day 42"""
    J = json.load(open(ARTICO)); la, lo = np.array(J['lat']), np.array(J['lon']); f = float(np.clip((lead - J['days'][1]) / (J['days'][2] - J['days'][1]), 0, 1)); B = ((1 - f) * np.array(J['t'][1]) + f * np.array(J['t'][2])).reshape(len(la), len(lo)); out = []
    for p in pts:
        x, y = np.clip((p[0] - lo[0]) / 2.5, 0, len(lo) - 1.001), np.clip((p[1] - la[0]) / 2.5, 0, len(la) - 1.001); i, j = int(y), int(x); u, v = y - i, x - j
        out.append((1 - u) * ((1 - v) * B[i, j] + v * B[i, j + 1]) + u * ((1 - v) * B[i + 1, j] + v * B[i + 1, j + 1]))
    return np.array(out) * artico_gain(lead)
def trial(hist, pts):
    """the forecast with the signal against the one without, on the verified periods where it had a say (lead above 17 days)"""
    a, b, n = [], [], 0
    for h in hist:
        if 'MV+A' not in h['fc'] or 'MV' not in h['fc'] or artico_gain(h['lead']) <= 0: continue
        o, x, y = (np.array(v, float) for v in (h['obs']['t'], h['fc']['MV+A']['t'], h['fc']['MV']['t'])); ok = np.isfinite(o) & np.isfinite(x) & np.isfinite(y)
        if ok.sum() < 5: continue
        a.append(float(np.mean((x[ok] - o[ok]) ** 2))); b.append(float(np.mean((y[ok] - o[ok]) ** 2))); n += 1
    return {'n': n, 'con': round(float(np.sqrt(np.mean(a))), 2) if n else None, 'senza': round(float(np.sqrt(np.mean(b))), 2) if n else None}
def log(*a): print('[mv]', *a, flush=True)
def frange(a, b, s): return [round(a + i * s, 3) for i in range(int(round((b - a) / s)) + 1)]

def grid_points(DENSE):
    eu = [(x, y) for (x, y) in DENSE if abs((x + 25) / 5 - round((x + 25) / 5)) < 1e-6 and abs((y - 33) / 5 - round((y - 33) / 5)) < 1e-6 and not (5.5 <= x <= 20 and 35.5 <= y <= 47.5)]
    it = [(x, y) for (x, y) in DENSE if 6 <= x <= 19.5 and 36 <= y <= 47.25 and abs((x - 6) / 1.5 - round((x - 6) / 1.5)) < 1e-6 and abs((y - 36) / 1.5 - round((y - 36) / 1.5)) < 1e-6]
    def landish(x, y):
        i, j = C.cell(y, x); return bool(C.LAND[max(0, i - 4):i + 5, max(0, j - 4):j + 5].any())
    return [p for p in eu + it if landish(*p)]

# ---------------- ERA5 normals ----------------
def load_norms():
    return json.load(open(NORMS)) if os.path.exists(NORMS) else {}
def update_norms(nm, pts):
    key = lambda p: f'{p[0]:.2f},{p[1]:.2f}'
    todo = [p for p in pts if key(p) not in nm][:NORMS_PER_RUN]
    if not todo: return nm
    log('normali ERA5 2011–2020 per', len(todo), 'punti (', sum(1 for p in pts if key(p) not in nm), 'mancanti )')
    for var, short in (('temperature_2m_mean', 't'), ('precipitation_sum', 'p')):
        try: res = F.era5(todo, *NORM_YEARS, var)
        except Exception as e: log('normali non disponibili:', e); return nm
        for p, r in zip(todo, res):
            acc = np.zeros(366); n = np.zeros(366)
            for d, x in zip(r['daily']['time'], r['daily'][var]):
                if x is None: continue
                k = dt.date.fromisoformat(d).timetuple().tm_yday - 1; acc[k] += x; n[k] += 1
            m = acc / np.maximum(n, 1); m[365] = m[364] if n[365] == 0 else m[365]
            m = np.convolve(np.r_[m[-15:], m, m[:15]], np.ones(31) / 31, 'same')[15:-15]
            nm.setdefault(key(p), {})[short] = [round(float(v), 2) for v in m]
    nm = {k: v for k, v in nm.items() if 't' in v and 'p' in v}
    json.dump(nm, open(NORMS, 'w'), separators=(',', ':')); return nm
def norm_of(nm, p):
    return nm.get(f'{p[0]:.2f},{p[1]:.2f}')
def clim(nv, a, b, var):
    days = [a + dt.timedelta(days=k) for k in range((b - a).days + 1)]
    v = [nv[var][d.timetuple().tm_yday - 1] for d in days]
    return float(np.mean(v)) if var == 't' else float(np.sum(v))

# ---------------- model anomalies per point and period ----------------
def from_products(an_pts, DENSE, pts, iv):
    """EC46 (weekly product) and SEAS5 (monthly product) anomalies at the MV points: T in °C, P in mm over the period."""
    idx = {p: DENSE.index(p) for p in pts}
    out = {m: {'t': np.full((len(pts), len(iv)), np.nan), 'pmm': np.full((len(pts), len(iv)), np.nan)} for m in ('EC46', 'SEAS5')}
    for j, p in enumerate(pts):
        pw, pm = an_pts['weekly'][idx[p]], an_pts['monthly'][idx[p]]
        wt = pw['weekly']['time']; mt = [dt.date.fromisoformat(t) for t in pm['monthly']['time']]
        for k, (a, b, kind) in enumerate(iv):
            days = (b - a).days + 1
            if kind == 'w' and a.isoformat() in wt:
                i = wt.index(a.isoformat()); t = pw['weekly'].get('temperature_2m_anomaly', [None] * (i + 1))[i]; pr = pw['weekly'].get('precipitation_anomaly', [None] * (i + 1))[i]
                if t is not None: out['EC46']['t'][j, k] = t
                if pr is not None: out['EC46']['pmm'][j, k] = pr * days / 7.0 if days != 7 else pr
            accT = accP = n = 0
            for d in range(days):
                day = a + dt.timedelta(days=d); key = day.replace(day=1)
                if key in mt:
                    i = mt.index(key); t = pm['monthly'].get('temperature_2m_anomaly', [None] * (i + 1))[i]; pr = pm['monthly'].get('precipitation_anomaly', [None] * (i + 1))[i]
                    if t is not None and pr is not None: accT += t; accP += pr / 30.5; n += 1
            if n >= days * 0.6: out['SEAS5']['t'][j, k] = accT / n; out['SEAS5']['pmm'][j, k] = accP / n * days
    return out
def from_members(res, pts, iv, nm):
    T = np.full((len(pts), len(iv)), np.nan); Pmm = np.full((len(pts), len(iv)), np.nan)
    for j, (p, r) in enumerate(zip(pts, res)):
        nv = norm_of(nm, p)
        if nv is None: continue
        d = r['daily']; tt = d['time']
        def ens(var):
            keys = [k for k in d if k == var or k.startswith(var + '_member')]
            arr = np.array([[np.nan if v is None else v for v in d[k]] for k in keys], dtype=float)
            return dict(zip(tt, np.nanmean(arr, 0)))
        tm, pr = ens('temperature_2m_mean'), ens('precipitation_sum')
        for k, (a, b, kind) in enumerate(iv):
            days = [(a + dt.timedelta(days=i)) for i in range((b - a).days + 1)]
            have = [d for d in days if d.isoformat() in tm and np.isfinite(tm[d.isoformat()])]
            if len(have) < 0.7 * len(days): continue
            T[j, k] = np.mean([tm[d.isoformat()] - nv['t'][d.timetuple().tm_yday - 1] for d in have])
            Pmm[j, k] = np.mean([pr[d.isoformat()] - nv['p'][d.timetuple().tm_yday - 1] for d in have]) * len(days)
    return {'t': T, 'pmm': Pmm}
def pct(pmm, pts, iv, nm):
    """precipitation anomaly in mm -> % of the normal of the period (ERA5 normals where available, else the 5-km climatology)"""
    out = np.full_like(pmm, np.nan)
    for j, p in enumerate(pts):
        nv = norm_of(nm, p)
        for k, (a, b, kind) in enumerate(iv):
            if not np.isfinite(pmm[j, k]): continue
            if nv: c = clim(nv, a, b, 'p')
            else: i, jj = C.cell(p[1], p[0]); c = float(C.PJAN_OR[i, jj]) * ((b - a).days + 1) / 30.5
            out[j, k] = float(np.clip(100 * pmm[j, k] / max(c, 3.0), -95, 250))
    return out

# ---------------- learning from the verification ----------------
def learn(hist):
    """bias and MSE per model, variable and lead class, shrunk towards the priors"""
    S = {}
    for m in [x for x in MODELS if x in PRIOR]:
        S[m] = {}
        for v in ('t', 'p'):
            S[m][v] = []
            for lc in range(5):
                e = []
                for h in hist:
                    if LCLASS(h['lead']) != lc or m not in h['fc']: continue
                    f, o = np.array(h['fc'][m][v], float), np.array(h['obs'][v], float); ok = np.isfinite(f) & np.isfinite(o)
                    e += list(f[ok] - o[ok])
                n = len(e); e = np.array(e) if n else np.zeros(0)
                bias = float(e.mean()) * n / (n + PRIOR_N * 4) if n else 0.0
                mse = (PRIOR[m][v][lc] * PRIOR_N * 4 + float(np.sum((e - bias) ** 2))) / (PRIOR_N * 4 + n)
                S[m][v].append({'bias': round(bias, 3), 'mse': round(mse, 4), 'n': n})
    return S
def learn_beta(hist, beta0):
    """ridge regression of the MV temperature residuals on the predictors (from lead 14 days), prior = physical coefficients"""
    X, y = [], []
    for h in hist:
        if h['lead'] < 14 or 'MV0' not in h['fc'] or 'pred' not in h or len(h['pred']) != len(beta0): continue
        f, o = np.array(h['fc']['MV0']['t'], float), np.array(h['obs']['t'], float); ok = np.isfinite(f) & np.isfinite(o)
        if ok.sum() < 5: continue
        g = np.array(h.get('g', [1.0] * len(f)))[ok]
        X += [[h['pred'][k] * gi for k in range(len(beta0))] for gi in g]; y += list((o - f)[ok])
    b0 = np.array(beta0)
    if len(y) < 200: return b0, len(y)
    X, y = np.array(X), np.array(y); lam = 400.0
    X = X * np.array([float(q[3][1] > q[3][0]) for q in PRED])   # a predictor with an empty range is out: it must not take part in the learning either
    b = np.linalg.solve(X.T @ X + lam * np.eye(len(b0)), X.T @ y + lam * b0)
    lo, hi = np.array([r[3][0] for r in PRED]), np.array([r[3][1] for r in PRED])
    return np.clip(b, lo - (hi - lo), hi + (hi - lo)), len(y)

def predictors(D):
    vals = []
    for key, *_ in PRED:
        o = next((x for x in D.get('indices', []) if x['n'].startswith(key)), None)
        v = float(o['today']) if o and o.get('today') is not None else 0.0
        if key == 'Vortice' and o: v = v                          # anomaly of the 10 hPa wind (m/s)
        if key == 'QBO': v = v - 4.0                              # departure from the long-term mean (about +4 m/s)
        vals.append(v)
    return vals
def lat_gain(y): return float(np.clip((y - 35) / 25, 0.3, 1.0))     # predictors weigh more in central-northern Europe
def lead_gain(lead): return float(np.clip((lead - 10) / 20, 0, 1))   # models keep their own signal in the first two weeks

# ---------------- main ----------------
def load_c3s(pts, iv, nm):
    """C3S member anomalies (monthly) -> ensemble-mean anomaly per period and point; also returns members for the spaghetti"""
    out = {'mods': {}, 'members': {}, 'init': None}
    if not (os.path.exists(C3S_NPZ) and os.path.exists(C3S_META)): return out
    meta = json.load(open(C3S_META)); Z = np.load(C3S_NPZ); P0 = [tuple(p) for p in meta['pts']]; out['init'] = meta['init']
    init = dt.date.fromisoformat(meta['init']); months = [(init.replace(day=1) + dt.timedelta(days=32 * i)).replace(day=1) for i in range(6)]
    idx = {tuple(p): i for i, p in enumerate(P0)}
    for c, inf in meta['centres'].items():
        if f'{c}_t' not in Z: continue
        T, Pd = Z[f'{c}_t'], Z[f'{c}_p']                       # pts x members x months
        if T.shape[-1] > 12:   # some centres (UKMO) come as daily values from the start date: monthly means, as for the others
            mon = np.array([(init + dt.timedelta(days=d)).replace(day=1).toordinal() for d in range(T.shape[-1])]); um = sorted(set(mon))[:6]
            with np.errstate(all='ignore'):
                T = np.stack([np.nanmean(T[..., mon == u], -1) for u in um], -1); Pd = np.stack([np.nanmean(Pd[..., mon == u], -1) for u in um], -1)
            log('C3S', c, 'giornaliero convertito in', len(um), 'mesi')
        months = [(init.replace(day=1) + dt.timedelta(days=32 * i)).replace(day=1) for i in range(T.shape[-1])]   # as many lead months as the centre gives
        name = C3S_NAME.get(c, 'C3S-' + c.upper()); mt = np.full((len(pts), len(iv)), np.nan); mp = np.full((len(pts), len(iv)), np.nan)
        for j, p in enumerate(pts):
            i = idx.get(tuple(p))
            if i is None: continue
            tm, pm = np.nanmean(T[i], 0), np.nanmean(Pd[i], 0)
            for k, (a, b, kind) in enumerate(iv):
                dd = [a + dt.timedelta(days=x) for x in range((b - a).days + 1)]
                mi = [months.index(d.replace(day=1)) for d in dd if d.replace(day=1) in months]
                if len(mi) < 0.6 * len(dd): continue
                mt[j, k] = float(np.mean(tm[mi])); mp[j, k] = float(np.mean(pm[mi])) * len(dd)
        out['mods'][name] = {'t': mt, 'p': pct(mp, pts, iv, nm)}
        out['members'][name] = (T, months, idx)
    return out

def run(today, D0, labels, iv, an, DENSE, CLUS, m46, ms5, D, kinds, prof=None, h6=None):
    pts = grid_points(DENSE); NP_ = len(iv); NDAY = (iv[-1][1] - D0).days + 1
    log('punti della griglia', len(pts))
    nm = update_norms(load_norms(), [tuple(p) for p in CLUS] + [tuple(p) for p in pts])   # cluster points first: they feed the spaghetti
    log('normali disponibili per', sum(1 for p in pts if norm_of(nm, p)), 'punti su', len(pts))
    prod = from_products(an, DENSE, pts, iv)
    mods = {m: {'t': prod[m]['t'], 'p': pct(prod[m]['pmm'], pts, iv, nm)} for m in prod}
    norms_done = all(norm_of(nm, p) for p in list(pts) + [tuple(c) for c in CLUS])
    gem_cl = None
    # ensemble models read from their members: GEFS (35 days), UK Met Office MOGREPS-G (8 days: first week only), GEM (up to 36 days, only once the normals are complete)
    for name, ids, days, nmem, extra in (('GEFS', ['ncep_gefs05'], 35, 31, False), ('UKMO', ['ukmo_global_ensemble_20km', 'ukmo_global_ensemble'], 8, 18, False),
                                         ('GEM', ['gem_global_ensemble', 'gem_global'], 36, 21, True)):
        if name == 'GEM' and not norms_done: log('GEM rimandato: prima si completano le medie climatiche'); continue
        for mid_ in ids:
            try:
                # GEM only on Italy and on the spaghetti points, to stay within the free API limits
                sel = [i for i, p in enumerate(pts) if not extra or (6 <= p[0] <= 19.5 and 36 <= p[1] <= 47.5)]
                qp = [pts[i] for i in sel] + ([tuple(c) for c in CLUS] if extra else [])
                res = F.om_points(F.ENS, qp, {'models': mid_, 'daily': 'temperature_2m_mean,precipitation_sum', 'forecast_days': days}, weight=F._w(2, nmem, days))
                full = [res[sel.index(i)] if i in sel else {'daily': {'time': []}} for i in range(len(pts))]
                g = from_members(full, pts, iv, nm); mods[name] = {'t': g['t'], 'p': pct(g['pmm'], pts, iv, nm)}
                if extra: gem_cl = res[len(sel):]
                log(name, 'ok (' + mid_ + ')'); break
            except Exception as e: log(name, mid_, 'non disponibile:', str(e)[:160])
    for name in ('GEFS', 'UKMO', 'GEM'):   # no model climate of their own here: remove their offset from EC46 in the first week (point by point)
        if name not in mods: continue
        for v in ('t', 'p'):
            off = mods[name][v][:, 0] - mods['EC46'][v][:, 0]
            off = np.where(np.isfinite(off), off, np.nanmean(off) if np.isfinite(off).any() else 0.0)
            mods[name][v] = mods[name][v] - off[:, None]
    c3s = load_c3s(pts, iv, nm)
    for k_, v_ in c3s['mods'].items(): mods[k_] = v_
    if c3s['mods']: log('Copernicus C3S:', ', '.join(c3s['mods']), '· inizializzazione', c3s['init'])
    st = json.load(open(STATE)) if os.path.exists(STATE) else {}
    hist, pend, obs_cache = st.get('history', []), st.get('pending', []), st.get('obs', {})
    if st.get('points') and [tuple(p) for p in st['points']] != [tuple(p) for p in pts]: log('griglia cambiata: storico azzerato'); hist, pend, obs_cache = [], [], {}
    # ---- verification of the periods that ended at least 5 days ago
    done = {(h['start'], h['issued']) for h in hist}; keep = []
    vp = [p for p in pts if norm_of(nm, p)]
    for x in pend:
        a, b = dt.date.fromisoformat(x['start']), dt.date.fromisoformat(x['end'])
        if b > today - dt.timedelta(days=5): keep.append(x); continue
        if (x['start'], x['issued']) in done: continue
        ck = x['start'] + '/' + x['end']
        if ck in obs_cache: x['obs'] = obs_cache[ck]; hist.append(x); continue
        try:
            sel = [i for i, p in enumerate(pts) if norm_of(nm, p)]
            obsT, obsP = F.era5([pts[i] for i in sel], a.isoformat(), b.isoformat(), 'temperature_2m_mean'), F.era5([pts[i] for i in sel], a.isoformat(), b.isoformat(), 'precipitation_sum')
            ot = np.full(len(pts), np.nan); op = np.full(len(pts), np.nan)
            for i, rt, rp in zip(sel, obsT, obsP):
                nv = norm_of(nm, pts[i]); tv = [v for v in rt['daily']['temperature_2m_mean'] if v is not None]; pv = [v for v in rp['daily']['precipitation_sum'] if v is not None]
                if len(tv) >= 0.8 * ((b - a).days + 1): ot[i] = np.mean(tv) - clim(nv, a, b, 't')
                if len(pv) >= 0.8 * ((b - a).days + 1): c = clim(nv, a, b, 'p'); op[i] = float(np.clip(100 * (np.sum(pv) * ((b - a).days + 1) / len(pv) - c) / max(c, 3.0), -95, 250))
            x['obs'] = {'t': [None if not np.isfinite(v) else round(float(v), 2) for v in ot], 'p': [None if not np.isfinite(v) else round(float(v), 1) for v in op]}
            obs_cache[ck] = x['obs']; hist.append(x); log('verificato il periodo', x['start'], '–', x['end'], 'emesso il', x['issued'])
        except Exception as e:
            log('verifica non disponibile per', x['start'], e); keep.append(x)
    pend = keep; hist = hist[-60:]
    S = learn(hist)
    beta0 = [r[2] for r in PRED]; beta, nb = learn_beta(hist, beta0)
    pv = predictors(D)
    try: art = artico(D, today)
    except Exception as e: art = None; log('segnale artico non calcolato:', e)
    log('segnale artico (in prova, non entra nella previsione):', None if art is None else round(art, 2))
    # ---- MV forecast
    W = {m: {'t': [], 'p': []} for m in mods}
    MV = {'t': np.full((len(pts), NP_), np.nan), 'p': np.full((len(pts), NP_), np.nan)}; MV0 = {'t': np.full((len(pts), NP_), np.nan)}
    drift = np.zeros((len(pts), NP_))
    for k, (a, b, kind) in enumerate(iv):
        mid = a + dt.timedelta(days=(b - a).days // 2); lead = max(0, (mid - today).days); lc = LCLASS(lead)
        for v in ('t', 'p'):
            num = np.zeros(len(pts)); den = np.zeros(len(pts)); wk = {}
            for m in mods:
                x = mods[m][v][:, k]; ok = np.isfinite(x)
                if not ok.any(): continue
                s_ = S[m][v][lc]; w = 1.0 / s_['mse']; wk[m] = w
                num[ok] += w * (x[ok] - s_['bias']); den[ok] += w
            tot = sum(wk.values()) or 1
            for m in mods: W[m][v].append(round(wk.get(m, 0) / tot, 3))
            MV[v][:, k] = np.where(den > 0, num / np.maximum(den, 1e-9), np.nan)
        MV0['t'][:, k] = MV['t'][:, k]
        for j, p in enumerate(pts): drift[j, k] = lead_gain(lead) * lat_gain(p[1]) * float(np.dot(beta, pv))
        MV['t'][:, k] = MV['t'][:, k] + drift[:, k]
    # ---- pending forecasts to verify later
    for k, (a, b, kind) in enumerate(iv):
        mid = a + dt.timedelta(days=(b - a).days // 2)
        rec = {'start': a.isoformat(), 'end': b.isoformat(), 'issued': today.isoformat(), 'lead': max(0, (mid - today).days), 'pred': [round(v, 3) for v in pv],
               'g': [round(lead_gain(max(0, (mid - today).days)) * lat_gain(p[1]), 3) for p in pts], 'fc': {}}
        for m in mods: rec['fc'][m] = {v: [None if not np.isfinite(x) else round(float(x), 2) for x in mods[m][v][:, k]] for v in ('t', 'p')}
        rec['fc']['MV'] = {v: [None if not np.isfinite(x) else round(float(x), 2) for x in MV[v][:, k]] for v in ('t', 'p')}
        rec['fc']['MV0'] = {'t': [None if not np.isfinite(x) else round(float(x), 2) for x in MV0['t'][:, k]]}
        if art is not None and artico_gain(rec['lead']) > 0:
            rec['art'] = round(art, 2); rec['fc']['MV+A'] = {'t': [None if not np.isfinite(x) else round(float(x), 2) for x in MV['t'][:, k] + art * artico_weight(pts, rec['lead'])]}
        pend.append(rec)
    pend = [x for x in pend if dt.date.fromisoformat(x['end']) > today - dt.timedelta(days=60)][-200:]
    obs_cache = {k: v for k, v in obs_cache.items() if dt.date.fromisoformat(k.split('/')[1]) > today - dt.timedelta(days=120)}
    st = {'history': hist, 'pending': pend, 'points': pts, 'obs': obs_cache}
    json.dump(st, open(STATE, 'w'), separators=(',', ':'))
    # ---- scores (mean absolute error of the period mean) and history for the app
    # GEFS, UKMO and GEM have no climate of their own: in the period closest to the run they are shifted onto EC46 point by point, so there they are
    # a copy of it and must not be scored as another model
    def anchored(h, m):
        if m not in ('GEFS', 'UKMO', 'GEM') or 'EC46' not in h['fc'] or m not in h['fc']: return False
        g, e = np.array(h['fc'][m]['t'], float), np.array(h['fc']['EC46']['t'], float); ok = np.isfinite(g) & np.isfinite(e); return bool(ok.any() and np.allclose(g[ok], e[ok], atol=.011))
    score = {}
    for m in MODELS + ['MV']:
        et, ep, byl = [], [], [[] for _ in range(5)]
        for h in hist:
            f = h['fc'].get(m)
            if not f or anchored(h, m): continue
            for v, acc in (('t', et), ('p', ep)):
                a_, o_ = np.array(f[v], float), np.array(h['obs'][v], float); ok = np.isfinite(a_) & np.isfinite(o_)
                acc += list(np.abs(a_[ok] - o_[ok]))
                if v == 't': byl[LCLASS(h['lead'])] += list(np.abs(a_[ok] - o_[ok]))
        if et or ep: score[m] = {'t': round(float(np.mean(et)), 2) if et else None, 'p': round(float(np.mean(ep)), 1) if ep else None,
                                 'n': sum(1 for h in hist if m in h['fc'] and not anchored(h, m)), 'lead': [round(float(np.mean(x)), 2) if x else None for x in byl]}
    it = [i for i, p in enumerate(pts) if 6 <= p[0] <= 19.5 and 36 <= p[1] <= 47.5]
    vh = []
    for h in hist[-24:]:
        o = np.array(h['obs']['t'], float)[it]; f = np.array(h['fc'].get('MV', {}).get('t', [np.nan] * len(pts)), float)[it]
        if np.isfinite(o).any(): vh.append({'start': h['start'], 'end': h['end'], 'issued': h['issued'], 'lead': h['lead'], 'obs': round(float(np.nanmean(o)), 2), 'mv': round(float(np.nanmean(f)), 2) if np.isfinite(f).any() else None,
                                            **{m: round(float(np.nanmean(np.array(h['fc'][m]['t'], float)[it])), 2) for m in MODELS if m in h['fc'] and not anchored(h, m) and np.isfinite(np.array(h['fc'][m]['t'], float)[it]).any()}})
    # ---- maps (5-km gradient) of the MV temperature and precipitation
    for k in range(NP_):
        for v, key in (('t', 'v'), ('p', 'w')):
            x = MV[v][:, k]; ok = np.isfinite(x)
            if ok.sum() < 8: x = np.zeros(len(pts)); ok = np.ones(len(pts), bool)
            fld = C.interp_points([p[0] for i, p in enumerate(pts) if ok[i]], [p[1] for i, p in enumerate(pts) if ok[i]], x[ok])
            for r in C.REG:
                e = C.enc(C.crop(fld, r), 't' if v == 't' else 'p')
                Image.fromarray(np.dstack([e, e, e]), 'RGB').save(os.path.join(GRID, f'{key}_{r}_{k}.png'))
    # ---- spaghetti at the cluster points
    spag = spaghetti(today, D0, NDAY, iv, CLUS, m46, ms5, nm, pts, MV, MV0, beta, pv, mods=mods, W=W, gem=gem_cl, c3s=c3s, prof=prof, h6=h6)
    if spag is None:                                            # never leave the page without its curves: the previous ones stay, if they are of the same week
        try:
            old = json.load(open(OUT)); spag = old.get('spag') if old.get('d0') == D0.isoformat() else None
        except Exception: spag = None
        log('spaghetti non calcolati:', 'restano quelli della corsa precedente' if spag else 'nessuna corsa precedente della stessa settimana')
    r2 = lambda a: [None if not np.isfinite(x) else round(float(x), 2) for x in a]
    out = {'updated': today.isoformat(), 'at': int(time.time()), 'version': VERSION, 'periods': labels, 'kinds': kinds, 'd0': D0.isoformat(),
           'pts': [[p[0], p[1]] for p in pts], 't': [r2(MV['t'][j]) for j in range(len(pts))], 'p': [[None if not np.isfinite(x) else round(float(x), 1) for x in MV['p'][j]] for j in range(len(pts))],
           'models': {m: {v: [r2(mods[m][v][j]) for j in range(len(pts))] for v in ('t', 'p')} for m in mods},
           'italy': {v: r2(np.nanmean(MV[v][it], 0)) for v in ('t', 'p')},
           'weights': W, 'lclass': LCNAME, 'stats': S, 'score': score, 'verif': vh, 'pending': len(pend), 'verified': len(hist),
           'pred': [{'k': r[0], 'n': r[1], 'today': round(pv[i], 2), 'beta': round(float(beta[i]), 4), 'prior': r[2], 'range': list(r[3]), 'effect': round(float(beta[i] * pv[i]), 2)} for i, r in enumerate(PRED)],
           'predN': nb, 'trial': dict(trial(hist, pts), today=None if art is None else round(art, 2)), 'spag': spag}
    json.dump(out, open(OUT, 'w'), ensure_ascii=False, separators=(',', ':'))
    log('MV Model scritto:', len(pts), 'punti,', len(mods), 'modelli, Italia T', out['italy']['t'][:6], 'verifiche', len(hist), 'in attesa', len(pend))
    return {'v': dict(lev=[-5, -4, -3, -2.5, -2, -1.5, -1, -0.5, -0.25, 0.25, 0.5, 1, 1.5, 2, 2.5, 3, 4, 5], label='MV Model · temperatura media: scostamento dalla media (°C)', land=False),
            'w': dict(lev=[-70, -60, -50, -40, -30, -20, -15, -10, -5, 5, 10, 15, 20, 30, 40, 50, 60, 70], label='MV Model · precipitazioni: scostamento dalla media (%)', land=False)}

# ---------------- perturbation parameters of the MV members (name, range, description) ----------------
PERT = [
    ('membro', 'EC46/SEAS5', 'membro reale di partenza, scelto a caso'),
    ('correzione', (0.5, 1.5), 'intensità della correzione verso il centro MVFS'),
    ('dispersione', (0.85, 1.3), 'gonfiamento della dispersione del membro'),
    ('sfasamento', (-4, 4), 'giorni di anticipo/ritardo delle ondate di caldo e freddo'),
    ('ssw', (10, 30), 'riscaldamento stratosferico improvviso: probabilità dal vortice, ritardo di discesa (giorni) e impulso freddo'),
    ('regimi', (5, 12), 'regimi europei (NAO+, NAO−, blocco scandinavo, dorsale atlantica) con persistenza in giorni'),
    ('analoghi', (0.0, 0.3), 'quota di membri costruiti da inverni passati simili (ERA5)'),
    ('pesi', 'Dirichlet', 'pesi di EC46, SEAS5 e GEFS estratti attorno a quelli appresi'),
    ('tendenza', (0.1, 0.5), 'riscaldamento climatico rispetto alle medie 2011–2020 (°C)'),
    ('persistenza', (3, 10), 'memoria del rumore rosso delle anomalie (giorni)'),
    ('locali', 'mare, neve, Padania', 'mare più caldo sulle coste, lago d\'aria fredda in Pianura Padana'),
    ('islanda', (0.0, 0.03), 'approfondimento progressivo della depressione d\'Islanda sottostimato dai modelli (NAO+ per giorno)'),
    ('cutoff', (0.5, 1.0), 'durata dei minimi chiusi (cut-off) sul Mediterraneo centrale, spesso prolungata dai modelli'),
    ('scambio', (0.6, 1.0), 'scambio meridiano polo-equatore: riduce irruzioni fredde da est fino a Spagna e Nordafrica'),
    ('partenza', '0–14 giorni', 'nei primi 5 giorni ogni membro parte dalla situazione di oggi e segue un membro dell\'ensemble ECMWF, poi passa gradualmente al calcolo MVFS'),
    ('smorzamento', (0.1, 0.4), 'ridimensionamento di riscaldamenti e raffreddamenti sovrastimati a medio-lungo termine'),
]
REG_P = {  # temperature imprint (°C) of the four European regimes as a function of the point
    'NAO+': lambda x, y: 1.4 * np.clip((y - 40) / 20, 0, 1) + 0.4,
    'NAO-': lambda x, y: -1.2 * np.clip((y - 42) / 18, 0, 1) + 0.4 * (y < 40),
    'SCAND': lambda x, y: -1.6 * np.clip((x + 0) / 30, 0, 1) * (y < 58) + 1.5 * (y >= 58) * (x > 0),
    'ATL': lambda x, y: -1.1 * np.clip((x + 5) / 25, 0, 1) * (y > 40) - 0.4,
}
HIST = os.path.join(HERE, 'static', 'mv_hist.npz'); HIST_START = dt.date(1995, 10, 1); HIST_END = dt.date(2025, 5, 31); HIST_PER_RUN = 8
def update_hist(CLUS, nm):
    """one-off ERA5 daily mean temperature 1995–2025 at the cluster points, for the analogue members (downloaded progressively)"""
    H = dict(np.load(HIST)) if os.path.exists(HIST) else {}
    if any(norm_of(nm, p) is None for p in CLUS): return H              # normals first: they share the free API budget
    todo = [i for i in range(len(CLUS)) if f'p{i}' not in H][:HIST_PER_RUN]
    if not todo: return H
    log('storico ERA5 per gli analoghi:', len(todo), 'punti')
    try: res = F.era5([CLUS[i] for i in todo], HIST_START.isoformat(), HIST_END.isoformat(), 'temperature_2m_mean')
    except Exception as e: log('storico non disponibile:', e); return H
    for i, r in zip(todo, res): H[f'p{i}'] = np.array([np.nan if v is None else v for v in r['daily']['temperature_2m_mean']], np.float32)
    np.savez_compressed(HIST, **H); return H
def analogues(H, CLUS, nm, D0, NDAY, target, k=10):
    """trajectories of past winters whose first 2 weeks resemble the MV centre at the cluster points"""
    idx = [i for i in range(len(CLUS)) if f'p{i}' in H and norm_of(nm, CLUS[i])]
    if len(idx) < 10: return None
    n = len(H[f'p{idx[0]}']); doy = np.array([(HIST_START + dt.timedelta(days=d)).timetuple().tm_yday - 1 for d in range(n)])
    A = np.array([H[f'p{i}'] - np.array(norm_of(nm, CLUS[i])['t'])[doy] for i in idx])        # anomalies, points x days
    cands = []
    for y in range(HIST_START.year, HIST_END.year):
        for off in range(-15, 16, 3):
            try: st = D0.replace(year=y if D0.month >= 7 else y + 1) + dt.timedelta(days=off)
            except ValueError: continue
            d = (st - HIST_START).days
            if d < 0 or d + NDAY > n: continue
            seg = A[:, d:d + 14]
            if not np.isfinite(seg).all(): continue
            dist = float(np.sqrt(np.mean((seg.mean(1) - target[idx]) ** 2))); cands.append((dist, d))
    cands.sort(); sel = [d for _, d in cands[:k]]
    if not sel: return None
    out = np.full((len(sel), len(CLUS), NDAY), np.nan)
    for a, d in enumerate(sel): out[a][idx] = A[:, d:d + NDAY]
    # summary for the app: the analogue winters and how they went on in Italy and in Europe, week by week
    it = [i for i in idx if 6 <= CLUS[i][0] <= 19 and 36 <= CLUS[i][1] <= 47.5] or idx
    ANA_INFO.clear()
    for (dist, d) in cands[:k]:
        st = HIST_START + dt.timedelta(days=d); nw = NDAY // 7
        wk = lambda rows: [None if not np.isfinite(v) else round(float(v), 1) for v in [np.nanmean(rows[:, 7 * w:7 * w + 7]) for w in range(nw)]]
        ANA_INFO.append({'start': st.isoformat(), 'winter': f'{st.year if st.month >= 7 else st.year - 1}/{str((st.year if st.month >= 7 else st.year - 1) + 1)[2:]}', 'dist': round(dist, 2),
                         'it': wk(A[[idx.index(i) for i in it], d:d + NDAY]), 'eu': wk(A[:, d:d + NDAY])})
    return out
ANA_INFO = []

def day_noise(src, h=15):
    """daily variability of a member: departure from its 31-day running mean, computed only from its first valid day (the SEAS5 copy starts in
    the 5th-6th week). Before, the empty days spread 15 days forward, the member was thrown away, and too few were left to draw the spaghetti."""
    out = np.full(len(src), np.nan); f_ = np.where(np.isfinite(src))[0]
    if len(f_) < 2 * h: return out
    a, b = f_[0], f_[-1] + 1; g = np.interp(np.arange(a, b), f_, src[f_])
    out[a:b] = g - np.convolve(np.r_[g[:h][::-1], g, g[-h:][::-1]], np.ones(2 * h + 1) / (2 * h + 1), 'same')[h:-h]; return out
HDAYS = 26                                  # the page shows the spaghetti for 25 days from today, in steps of 12 hours
def six(src, j, var, D0, nd):
    """members x days x 4 of a six-hourly download at a point (00, 06, 12, 18 UTC), None when it is missing"""
    try:
        h = src[j]['hourly']; K = sorted(k for k in h if k == var or k.startswith(var + '_member')); A = np.full((len(K), nd, 4), np.nan)
        for i, t in enumerate(h['time']):
            d = (dt.date.fromisoformat(t[:10]) - D0).days; q = int(t[11:13]) // 6
            if 0 <= d < nd: A[:, d, q] = [np.nan if h[k][i] is None else h[k][i] for k in K]
        return A if np.isfinite(A).any() else None
    except Exception: return None
def halves(A, rain=False):
    """members x days x 2: mean of 00-12 and of 12-24 UTC (rain: the sum; the value of an hour is what fell in the six hours before)"""
    nx = np.concatenate([A[:, 1:, 0], np.full((A.shape[0], 1), np.nan)], 1)
    if rain: return np.stack([A[..., 1] + A[..., 2], A[..., 3] + nx], -1)
    return np.stack([(A[..., 0] + 2 * A[..., 1] + A[..., 2]) / 4, (A[..., 2] + 2 * A[..., 3] + nx) / 4], -1)
def steps12(day):
    """daily values (n x days) seen at the middle of each half day, on a line between the days, with the mean of the day kept"""
    n = day.shape[1]; x = np.arange(n) + .5; y = (np.arange(2 * n) + .5) / 2; o = np.array([np.interp(y, x, r) for r in day]).reshape(-1, n, 2); return o + (day - o.mean(-1))[..., None]
def launch(t8, A, lead, full=5, end=14, e=None):
    """the members leave from the same point: until day `full` each one is a real member of the ECMWF ensemble (which starts from today's analysis with tiny differences and opens day after day),
    then it passes little by little to the MV member, whole from day `end`. The spread is kept: the mix of two different curves alone would be too calm.
    t8: MV members x days at 850 hPa; A: six-hourly members of the ensemble. Returns the new t8"""
    e = halves(A).mean(-1) if e is None else e; e = np.array([np.where(np.arange(len(r)) < (f := int(np.argmax(np.isfinite(r)))), r[f], r) for r in e]); nd = min(t8.shape[1], e.shape[1]); o = t8.copy(); e = e[np.isfinite(e).sum(1) > 8]
    if len(e) < 20: return o
    e = e[np.arange(len(t8)) % len(e)]
    for d in range(nd):
        if not np.isfinite(e[:, d]).all() or not np.isfinite(t8[:, d]).all(): break
        w = .5 + .5 * math.cos(math.pi * min(1, max(0, (lead[d] - full) / (end - full))))
        if w <= 0: break
        x = w * e[:, d] + (1 - w) * t8[:, d]; s = w * e[:, d].std() + (1 - w) * t8[:, d].std(); o[:, d] = x.mean() + (x - x.mean()) * s / max(x.std(), .01)
    return o
def spaghetti(today, D0, NDAY, iv, CLUS, m46, ms5, nm, pts, MV, MV0, beta, pv, mods=None, W=None, gem=None, c3s=None, prof=None, h6=None):
    rng = np.random.default_rng(int(today.strftime('%Y%m%d')))
    days = [D0 + dt.timedelta(days=i) for i in range(NDAY)]
    per = np.array([next(k for k, (a, b, _) in enumerate(iv) if a <= d <= b) for d in days])
    lead = np.array([(d - today).days for d in days], float)
    P = np.array(pts, float); rows = []; used = []
    def members(src, j, var='temperature_2m_mean'):
        d = src[j]['daily']; keys = sorted(k for k in d if k == var or k.startswith(var + '_member'))
        if not keys and var.startswith('temperature'): keys = sorted(k for k in d if k.startswith('temperature_2m_max'))
        if not keys: raise KeyError(var)
        tt = d['time']; arr = np.full((len(keys), NDAY), np.nan)
        for i, t in enumerate(tt):
            dd = (dt.date.fromisoformat(t) - D0).days
            if 0 <= dd < NDAY: arr[:, dd] = [np.nan if d[k][i] is None else d[k][i] for k in keys]
        return arr
    lo, hi = np.array([r[3][0] for r in PRED]), np.array([r[3][1] for r in PRED])
    vort = pv[[r[0] for r in PRED].index('Vortice')]; nao = pv[[r[0] for r in PRED].index('NAO')]
    p_ssw = float(np.clip(0.08 + max(0.0, -vort) / 35, 0.05, 0.6))                      # weak vortex -> higher chance of a sudden warming
    # regime chain: starting probabilities from today's NAO
    R = list(REG_P); p0 = np.array([max(0.1, 0.25 + 0.12 * nao), max(0.1, 0.25 - 0.12 * nao), 0.25, 0.25]); p0 /= p0.sum()
    # MV centre at the cluster points (also per model, for the weight perturbation)
    def idw(c, arr):
        dist = np.hypot((P[:, 0] - c[0]) * math.cos(math.radians(c[1])), P[:, 1] - c[1]); nn = np.argsort(dist)[:4]; w = 1 / np.maximum(dist[nn], 0.3) ** 2; w /= w.sum()
        return np.array([np.nansum(w * np.nan_to_num(arr[nn, per[i]])) for i in range(NDAY)])
    sm = lambda x, k=7: np.convolve(np.r_[x[:k // 2][::-1], x, x[-(k // 2):][::-1]], np.ones(k) / k, 'same')[k // 2:-(k // 2)]
    H = update_hist(CLUS, nm)
    target = np.array([np.nan_to_num(idw(c, MV0['t'])[:14].mean()) for c in CLUS])
    ANA = analogues(H, CLUS, nm, D0, NDAY, target) if H else None
    log('spaghetti: probabilità SSW', round(p_ssw, 2), '· analoghi', 0 if ANA is None else len(ANA))
    damp = np.clip((lead - 10) / 50, 0, 1)                                                # medium-long range
    def dz850(j):
        """T(2 m) - T(850 hPa) per day: from ECMWF IFS for the first 15 days, then relaxed to the mean of its last week"""
        try:
            h = prof[j]['hourly']; a2, a8 = {}, {}
            for t, x2, x8 in zip(h['time'], h['temperature_2m'], h['temperature_850hPa']):
                if x2 is None or x8 is None: continue
                d_ = (dt.date.fromisoformat(t[:10]) - D0).days; a2.setdefault(d_, []).append(x2); a8.setdefault(d_, []).append(x8)
            v = np.full(NDAY, np.nan)
            for d_ in a2:
                if 0 <= d_ < NDAY and len(a2[d_]) >= 12: v[d_] = np.mean(a2[d_]) - np.mean(a8[d_])
            f_ = np.where(np.isfinite(v))[0]
            if len(f_) < 7: return None
            v[:f_[0]] = v[f_[0]]; tail = float(np.mean(v[f_[-1] - 6:f_[-1] + 1]))
            for d_ in range(f_[-1] + 1, NDAY): v[d_] = tail
            return sm(v, 3)
        except Exception: return None
    # --- coherent members: every random choice of a synthetic member is drawn ONCE and used at every point,
    #     so member k is the same evolution everywhere (same source member, same wave shift, same regimes...), not a mosaic
    SR = np.random.default_rng(int(today.strftime('%Y%m%d')) * 7 + 1); PS = []
    UL = SR.uniform(size=400); UC = SR.uniform(size=400)          # which late (seasonal) member continues each early member
    for s_ in range(NSYN):
        q = dict(um=SR.uniform(), bsc=SR.uniform(0.5, 1.5), inf=SR.uniform(0.85, 1.3), bj=SR.uniform(lo, hi), ana_thr=SR.uniform(0.0, 0.3), ana_u=SR.uniform(), ana_i=SR.uniform(),
                 sh=int(SR.integers(-4, 5)), wz=SR.normal(size=16), tr=SR.uniform(0, 0.03), ssw_u=SR.uniform(), ssw_on=SR.uniform(3, 25) + SR.uniform(10, 30), ssw_amp=SR.uniform(1.0, 3.0),
                 ssw_dur=SR.uniform(20, 40), tau=SR.uniform(5, 12), amp_r=SR.uniform(0.0, 0.6), drift=SR.uniform(0.1, 0.5) - 0.3, tn=SR.uniform(3, 10), sg=SR.uniform(0.2, 0.6),
                 cf=SR.uniform(0.5, 1.0), ib=SR.uniform(0.6, 1.0), dmp=SR.uniform(0.1, 0.4), kk=SR.uniform(1.8, 2.6), rnz=SR.normal(size=NDAY))
        r_ = SR.choice(4, p=p0); seqr = np.zeros(NDAY, int)
        for d_ in range(NDAY):
            if SR.uniform() < 1 / q['tau']: r_ = SR.choice(4, p=p0)
            seqr[d_] = r_
        q['seqr'] = seqr; PS.append(q)
    OUTS = []                                                   # anomalies of every member at every point, to choose the official member
    t8rows, prows, skip = [], [], []; base = []       # base: 850 hPa of the members before launch(), for the second update of the day (tools/mv_due.py)
    ND2 = min(NDAY, (today - D0).days + HDAYS); t8h, prh = [], []
    for j, c in enumerate(CLUS):
        nv = norm_of(nm, c)
        if nv is None: continue
        try: e46, s5 = members(m46, j), members(ms5, j)
        except Exception: continue
        n = np.array([nv['t'][d.timetuple().tm_yday - 1] for d in days])
        def ffill(arr):   # days before the first forecast day (start of the current week)
            for r_ in arr:
                f_ = np.where(np.isfinite(r_))[0]
                if len(f_): r_[:f_[0]] = r_[f_[0]]
            return arr
        try: p46 = members(m46, j, 'precipitation_sum'); p46 = p46 if len(p46) == len(e46) else None
        except Exception: p46 = None
        try: p5 = members(ms5, j, 'precipitation_sum'); p5 = p5 if len(p5) == len(s5) else None
        except Exception: p5 = None
        nan_ = np.full(NDAY, np.nan)
        srcp = list(range(len(e46)))                             # which EC46 member gives the rain of each early member
        early = list(ffill(e46.copy()) - n); earlyp = list(p46) if p46 is not None else [nan_] * len(early)
        if gem is not None:
            try:
                g_ = list(ffill(members(gem, j).copy()) - n); early += g_
                gp = [int(rng.integers(len(p46))) if p46 is not None else 0 for _ in g_]; earlyp += [p46[k_] if p46 is not None else nan_ for k_ in gp]; srcp += gp
            except Exception: pass
        ke = [i_ for i_, r_ in enumerate(early) if np.isfinite(r_[:7]).all()]; early = [early[i_] for i_ in ke]; earlyp = [earlyp[i_] for i_ in ke]; srcp = [srcp[i_] for i_ in ke]
        kl = [i_ for i_, r_ in enumerate(s5 - n) if np.isfinite(r_[-10:]).all()]; late = [(s5 - n)[i_] for i_ in kl]
        latep = [p5[i_] if p5 is not None else nan_ for i_ in kl]
        # Copernicus C3S members: monthly anomalies -> smooth daily curve + daily variability borrowed from a SEAS5 member
        if c3s and c3s.get('members') and late:
            dnum = np.arange(NDAY)
            for name, (T, months, idx) in c3s['members'].items():
                i_ = idx.get(tuple(c))
                if i_ is None: continue
                mx = np.array([(mo - D0).days + 14 for mo in months], float)[:T.shape[-1]]
                for mm in range(T.shape[1]):
                    curve = np.interp(dnum, mx, T[i_, mm][:len(mx)]); k_s = int(UC[(len(late) + mm) % 400] * len(late)); src = late[k_s]; latep.append(latep[k_s])
                    late.append(curve + day_noise(src))
        if len(early) < 10 or not late: skip.append((c, 'membri', len(early), len(late))); continue
        an, anp = [], []
        for ie_, (e_, ep_) in enumerate(zip(early, earlyp)):
            cut = int(np.where(np.isfinite(e_))[0].max()) + 1
            k_l = int(UL[ie_ % 400] * len(late)); l_ = late[k_l]; tr = np.array(e_, float); trp = np.array(ep_, float)
            for dd in range(max(0, cut - 5), NDAY):
                if not np.isfinite(l_[dd]): continue
                tr[dd] = l_[dd] if dd >= cut else (1 - (dd - cut + 5) / 6) * e_[dd] + (dd - cut + 5) / 6 * l_[dd]
                if dd >= cut or not np.isfinite(trp[dd]): trp[dd] = latep[k_l][dd]
            an.append(tr); anp.append(trp)
        an = np.array(an); anp = np.array(anp); ok = np.isfinite(an).all(1)
        if ok.sum() < 10: skip.append((c, 'completi', int(ok.sum()), len(ok))); continue
        if j == 0: log('spaghetti: membri completi', int(ok.sum()), 'su', len(ok))
        srcp = [k_ for k_, o_ in zip(srcp, ok) if o_]; an = an[ok]; anp = anp[ok]; mean = an.mean(0); sd = an.std(0) + 0.3
        cen0 = sm(idw(c, MV0['t'])); mean_s = sm(mean)
        cmod = {m: sm(idw(c, mods[m]['t'])) for m in (mods or {})}
        wl = {m: np.array(W[m]['t'], float)[per] for m in cmod} if W else {}
        x, y = c
        coast = 1.0 - float(C.LAND[max(0, C.cell(y, x)[0] - 3):C.cell(y, x)[0] + 4, max(0, C.cell(y, x)[1] - 3):C.cell(y, x)[1] + 4].mean())
        basin = float(C.BASIN[C.cell(y, x)]); med_south = (y < 43) and (10 <= x <= 25); iber = (x < 5) and (y < 42)
        imprint = {r_: float(REG_P[r_](x, y)) for r_ in R}; e_imp = sum(p0[i] * imprint[r_] for i, r_ in enumerate(R))
        pfac = np.ones(NDAY); pmv = idw(c, MV['p']) if MV.get('p') is not None else None
        if pmv is not None:
            for k_ in range(len(iv)):
                sel = per == k_; ens = np.nanmean(np.nansum(np.where(np.isfinite(anp[:, sel]), anp[:, sel], 0), 1)); nrm_ = float(np.sum(np.array([nv['p'][d.timetuple().tm_yday - 1] for d in np.array(days)[sel]])))
                if ens > 0.2 and np.isfinite(pmv[sel][0]): pfac[sel] = np.clip((1 + pmv[sel][0] / 100) * nrm_ / ens, 0.3, 3)
        dz = dz850(j)
        out = np.zeros((NSYN, NDAY)); outp = np.full((NSYN, NDAY), np.nan); SM = []
        for s_ in range(NSYN):
            # --- 1-4: source member, correction towards the MV, spread, predictor coefficients
            q = PS[s_]; m = min(len(an) - 1, int(q['um'] * len(an))); bsc = q['bsc']; inf = q['inf']; bj = q['bj']
            dev = an[m] - mean; outp[s_] = anp[m] * pfac; SM.append(srcp[m])
            # --- 8: analogue member instead of a model member
            if ANA is not None and q['ana_u'] < q['ana_thr'] and np.isfinite(ANA[:, j]).all():
                dev = ANA[min(len(ANA) - 1, int(q['ana_i'] * len(ANA))), j] - ANA[:, j].mean(0)
            # --- 5: time shift of the waves
            sh = q['sh']
            if sh > 0: dev = np.r_[np.repeat(dev[0], sh), dev[:-sh]]
            elif sh < 0: dev = np.r_[dev[-sh:], np.repeat(dev[-1], -sh)]
            # --- 9: model weights drawn around the learned ones (Dirichlet)
            centre = mean_s + bsc * (cen0 - mean_s)
            if cmod and wl:
                wr = {m_: np.maximum(wl[m_], 0.0025) * np.exp(0.35 * q['wz'][i_ % 16]) for i_, m_ in enumerate(sorted(cmod))}; tot = sum(wr.values()) + 1e-9
                alt = sum(wr[m_] / tot * cmod[m_] for m_ in cmod); centre = centre + 0.5 * (alt - cen0) * np.clip(lead / 14, 0, 1)
            x_ = centre + inf * dev
            # --- 4: predictors; 13: Icelandic low deepening (NAO+ growing with lead)
            g = np.clip((lead - 10) / 20, 0, 1) * lat_gain(y)
            x_ = x_ + g * float(np.dot(bj, pv)) + q['tr'] * np.clip(lead, 0, 60) * 0.25 * lat_gain(y)
            # --- 6: sudden stratospheric warming
            if q['ssw_u'] < p_ssw:
                on_ = q['ssw_on']; amp = q['ssw_amp'] * lat_gain(y); dur = q['ssw_dur']
                t_ = lead - on_; x_ = x_ - amp * np.clip(t_ / 10, 0, 1) * np.exp(-np.clip(t_ - 10, 0, None) / dur) * (t_ > 0)
            # --- 7: weather regimes (Markov chain), centred so that the MV centre is unchanged on average
            amp_r = q['amp_r']; seq = np.array([imprint[R[r_]] - e_imp for r_ in q['seqr']], float)
            x_ = x_ + amp_r * sm(seq, 5) * np.clip((lead - 7) / 14, 0, 1)
            # --- 10: climate trend vs the 2011–2020 normals (centred on +0.3 °C)
            x_ = x_ + q['drift']
            # --- 11: red noise with memory
            tn = q['tn']; sg = q['sg']; rn = np.zeros(NDAY); ph = math.exp(-1 / tn)   # red noise: 3/4 shared by the member, 1/4 local
            for d_ in range(1, NDAY): rn[d_] = ph * rn[d_ - 1] + sg * math.sqrt(1 - ph * ph) * (0.75 * q['rnz'][d_] + 0.66 * rng.normal())
            x_ = x_ + rn * np.clip(lead / 10, 0, 1)
            # --- 12: local effects: warmer sea on the coasts, cold pool in the Po valley under warm air aloft
            x_ = x_ + coast * rng.uniform(0, 0.4)
            if basin > 0.5: x_ = np.where(x_ > 0, x_ * rng.uniform(0.6, 1.0), x_)
            # --- 14: shorter cut-off lows over the central Mediterranean
            if med_south:
                cf = q['cf']; lowp = sm(np.minimum(x_ - centre, 0), 9); x_ = x_ - (1 - cf) * lowp * np.clip((lead - 5) / 10, 0, 1)
            # --- 15: meridional exchange: cold outbreaks from the east reaching Iberia / North Africa are rarely real
            if iber: x_ = np.where(x_ - centre < -1.0 * sd, centre - 1.0 * sd + (x_ - centre + 1.0 * sd) * q['ib'], x_)
            # --- 16: damping of warmings and coolings over-estimated at medium-long range, soft cap of the tails
            x_ = centre + (x_ - centre) * (1 - q['dmp'] * damp)
            k_ = q['kk']; z_ = (x_ - centre) / sd; x_ = centre + sd * np.where(np.abs(z_) > k_, np.sign(z_) * (k_ + np.log1p(np.maximum(np.abs(z_) - k_, 0))), z_)
            out[s_] = x_
        pre = None; E6 = six((h6 or {}).get('e'), j, 'temperature_850hPa', D0, ND2 + 2) if dz is not None else None
        if E6 is not None:
            a_ = n[None, :] + out - dz[None, :]; b_ = launch(a_, E6, lead); out = out + (b_ - a_); pre = a_[:, :ND2 + 1]
            if j == 0: i0 = max(0, (today - D0).days); log('partenza comune, dispersione a 850 hPa ai giorni 0 3 6 10 14: prima', [round(float(a_[:, i0 + q].std()), 2) for q in (0, 3, 6, 10, 14)], 'ora', [round(float(b_[:, i0 + q].std()), 2) for q in (0, 3, 6, 10, 14)])
        OUTS.append(out / sd[None, :]); rows.append(np.clip(np.round(out * 5) + 128, 0, 255).astype(np.uint8)); used.append([round(c[0], 2), round(c[1], 2)])
        # 850 hPa temperature (°C): 2 m value of each member minus the 2 m - 850 hPa difference; 0 = no data
        t8 = (n[None, :] + out - dz[None, :]) if dz is not None else np.full((NSYN, NDAY), np.nan)
        t8rows.append(np.where(np.isfinite(t8), np.clip(np.round((t8 + 45) * 3), 1, 255), 0).astype(np.uint8))
        q_ = np.full((NSYN, ND2 + 1), np.nan) if pre is None else pre; base.append(np.where(np.isfinite(q_), np.clip(np.round((q_ + 45) * 3), 1, 255), 0).astype(np.uint8))
        prows.append(np.where(np.isfinite(outp), np.clip(np.round(np.maximum(outp, 0) * 2), 0, 254), 255).astype(np.uint8))   # mm/2, 255 = no data
        # --- the two halves of each day, for the next 25 days: the day of the member stays as it is, its two halves come from real members: at 850 hPa the difference of each
        #     half from the line between the days (ECMWF ensemble for 15 days, then GEFS), for the rain the share that fell in each half in the same EC46 member
        a8 = np.where(np.isfinite(t8[:, :ND2 + 1]), t8[:, :ND2 + 1], np.nan); H8 = steps12(a8) if np.isfinite(a8).all() else np.full((NSYN, a8.shape[1], 2), np.nan)
        for k_ in ('g', 'e'):
            A = six((h6 or {}).get(k_), j, 'temperature_850hPa', D0, ND2 + 2)
            if A is None: continue
            h_ = halves(A); dm = h_.mean(-1); dm = np.array([np.where(np.arange(len(r)) < f_, r[f_], r) for r in dm for f_ in [int(np.argmax(np.isfinite(r)))]]); w_ = (h_ - steps12(dm))[:, :H8.shape[1]]
            for s_ in range(NSYN): x_ = w_[(s_ if k_ == 'e' else SM[s_]) % len(w_)]; g_ok = np.isfinite(x_).all(-1); H8[s_][g_ok] = steps12(a8[s_:s_ + 1])[0][g_ok] + x_[g_ok]
        t8h.append(np.where(np.isfinite(H8), np.clip(np.round((H8 + 45) * 3), 1, 255), 0).astype(np.uint8)[:, :ND2].reshape(NSYN, -1))
        HP = np.repeat(outp[:, :ND2, None] / 2, 2, -1); A = six((h6 or {}).get('p'), j, 'precipitation', D0, ND2 + 1)
        if A is not None:
            r_ = halves(A, True)[:, :ND2]; tot = r_.sum(-1)
            for s_ in range(NSYN): q_ = r_[SM[s_] % len(r_)]; g_ok = np.isfinite(tot[SM[s_] % len(r_)]) & (tot[SM[s_] % len(r_)] > .05); HP[s_][g_ok] = outp[s_, :ND2][g_ok, None] * q_[g_ok] / tot[SM[s_] % len(r_)][g_ok, None]
        prh.append(np.where(np.isfinite(HP), np.clip(np.round(np.maximum(HP, 0) * 2), 0, 254), 255).astype(np.uint8).reshape(NSYN, -1))
    if skip: log('spaghetti: punti saltati', len(skip), skip[:3])
    if not rows: return None
    # --- official MV member: the member closest to all the others over ALL the points (weighted medoid, the first 16 days weigh most),
    #     with a brake towards the official path of the previous run so the map does not jump at every update
    O = np.stack(OUTS)                                            # points x members x days, in units of the spread
    om = np.exp(-np.arange(NDAY) / 7.0) * (np.arange(NDAY) < 46)
    Dm = np.einsum('pkd,d->k', (O[:, :, None, :] - O[:, None, :, :]).reshape(O.shape[0], NSYN * NSYN, NDAY) ** 2, om).reshape(NSYN, NSYN) if O.shape[0] * NSYN * NSYN * NDAY < 6e7 else None
    if Dm is None: Dm = np.array([[np.nansum(((O[:, a_] - O[:, b_]) ** 2) * om) for b_ in range(NSYN)] for a_ in range(NSYN)])
    cost = np.nansum(Dm, 1) / NSYN
    try:
        old = (json.load(open(OUT)).get('spag') or {}).get('mainA')
        if old:
            off = (D0 - dt.date.fromisoformat(old['d0'])).days; Pm = {tuple(p_): k_ for k_, p_ in enumerate(old['pts'])}; acc = np.zeros(NSYN); nn_ = 0
            for jp, p_ in enumerate(used):
                k_ = Pm.get(tuple(p_))
                if k_ is None: continue
                prev = np.array(old['a'][k_], float); nd_ = min(NDAY, len(prev) - off)
                if nd_ < 5: continue
                acc += np.nansum((O[jp, :, :nd_] - prev[off:off + nd_][None, :]) ** 2 * om[:nd_], 1); nn_ += 1
            if nn_: cost = cost + 0.5 * acc / nn_; log('membro ufficiale: freno verso la corsa precedente su', nn_, 'punti')
    except Exception as e: log('membro ufficiale: corsa precedente non letta', repr(e)[:80])
    main = int(np.argmin(cost)); log('membro ufficiale MV:', main)
    mainA = {'d0': D0.isoformat(), 'pts': used, 'a': [[round(float(v), 2) for v in O[jp, main]] for jp in range(len(used))]}
    Image.fromarray(np.vstack(rows), 'L').save(os.path.join(GRID, 'mv_spag.png'))
    Image.fromarray(np.vstack(t8rows), 'L').save(os.path.join(GRID, 'mv_spag_t8.png')); Image.fromarray(np.vstack(prows), 'L').save(os.path.join(GRID, 'mv_spag_p.png'))
    Image.fromarray(np.vstack(base), 'L').save(os.path.join(GRID, 'mv_spag_base.png'))
    if h6: [Image.fromarray(np.vstack(a_), 'L').save(os.path.join(GRID, f_)) for a_, f_ in ((t8h, 'mv_spag_t8h.png'), (prh, 'mv_spag_ph.png'))]; log('spaghetti ogni 12 ore:', ND2, 'giorni, dati', sorted(h6))
    log('spaghetti 850 hPa:', sum(int((r_ > 0).any()) for r_ in t8rows), 'punti · pioggia:', sum(int((r_ < 255).any()) for r_ in prows), 'punti')
    return {'base': 'grid/mv_spag_base.png', **({'h12': {'days': ND2, 't8': 'grid/mv_spag_t8h.png', 'pr': 'grid/mv_spag_ph.png'}} if h6 else {}), 'main': main, 'mainA': mainA, 'pts': used, 'n': NSYN, 'days': NDAY, 'scale': 0.2, 'zero': 128, 'file': 'grid/mv_spag.png', 't8': {'file': 'grid/mv_spag_t8.png', 'scale': 1 / 3, 'off': -45}, 'pr': {'file': 'grid/mv_spag_p.png', 'scale': 0.5, 'nodata': 255}, 'pssw': round(p_ssw, 2), 'analogues': 0 if ANA is None else int(len(ANA)), 'ana': list(ANA_INFO) if ANA is not None else [],
            'sources': ['EC46 (51)'] + (['GEM (21)'] if gem is not None else []) + ['SEAS5 (51)'] + [f'{k} ({v[0].shape[1]})' for k, v in ((c3s or {}).get('members') or {}).items()],
            'params': [{'k': k_, 'range': list(r_) if isinstance(r_, tuple) else r_, 'd': d_} for k_, r_, d_ in PERT]}

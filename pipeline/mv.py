"""MV Model (beta) – single-scenario, performance-weighted, bias-corrected blend of ECMWF EC46, NOAA GEFS and ECMWF SEAS5
at reference cities, verified every week against ERA5. Weights and biases are learned from the verification history."""
import os, json, datetime as dt, numpy as np
import fetch as F
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
PTS = {'Torino': (7.69, 45.07), 'Milano': (9.19, 45.46), 'Venezia': (12.33, 45.44), 'Bologna': (11.34, 44.49), 'Firenze': (11.25, 43.77), 'Roma': (12.5, 41.9),
       'Pescara': (14.21, 42.46), 'Napoli': (14.27, 40.85), 'Bari': (16.87, 41.12), 'Potenza': (15.8, 40.64), 'Palermo': (13.36, 38.12), 'Cagliari': (9.11, 39.22)}
NAMES = list(PTS); XY = [PTS[n] for n in NAMES]
PRIOR = {'EC46': {'t': 1.2, 'p': 900.0}, 'GEFS': {'t': 1.6, 'p': 1100.0}, 'SEAS5': {'t': 1.9, 'p': 1300.0}}   # prior MSE (°C², %²)
NWEEKS = 5
def log(*a): print('[mv]', *a, flush=True)

def norms():
    p = os.path.join(HERE, 'static', 'norms_mv.json')
    if os.path.exists(p): return json.load(open(p))
    log('norme 1991–2020 da ERA5 (una tantum)')
    out = {'tmax': [], 'prcp': []}
    for var, key in (('temperature_2m_max', 'tmax'), ('precipitation_sum', 'prcp')):
        res = F.era5(XY, '1991-01-01', '2020-12-31', var)
        for r in res:
            acc = np.zeros(366); n = np.zeros(366)
            for d, x in zip(r['daily']['time'], r['daily'][var]):
                if x is None: continue
                k = dt.date.fromisoformat(d).timetuple().tm_yday - 1; acc[k] += x; n[k] += 1
            m = acc / np.maximum(n, 1); m = np.convolve(np.r_[m[-15:], m, m[:15]], np.ones(31) / 31, 'same')[15:-15]
            out[key].append([round(float(v), 3) for v in m])
    json.dump(out, open(p, 'w')); return out

def ens_daily(res, var):
    """mean over members of each daily variable -> list (per point) of dict date->value"""
    out = []
    for r in res:
        d = r['daily']; keys = [k for k in d if k == var or k.startswith(var + '_member')]
        arr = np.array([[np.nan if v is None else v for v in d[k]] for k in keys], dtype=float)
        out.append({t: float(np.nanmean(arr[:, i])) for i, t in enumerate(d['time']) if np.isfinite(arr[:, i]).any()})
    return out

def weekly(series, nm, week0):
    """weekly anomalies (tmax °C, precip %) for NWEEKS weeks starting at week0, per point"""
    T = np.full((len(NAMES), NWEEKS), np.nan); P = np.full((len(NAMES), NWEEKS), np.nan)
    for j in range(len(NAMES)):
        tx, pr = series['tmax'][j], series['prcp'][j]
        for w in range(NWEEKS):
            days = [week0 + dt.timedelta(days=7 * w + k) for k in range(7)]
            a = [tx[d.isoformat()] - nm['tmax'][j][d.timetuple().tm_yday - 1] for d in days if d.isoformat() in tx]
            b = [pr[d.isoformat()] for d in days if d.isoformat() in pr]
            c = sum(nm['prcp'][j][d.timetuple().tm_yday - 1] for d in days)
            if len(a) >= 5: T[j, w] = np.mean(a)
            if len(b) >= 5: P[j, w] = 100 * (np.sum(b) * 7 / len(b) - c) / max(c, 1.0)
    return T, P

def fetch_models(start, end):
    models = {}
    for name, fn in (('EC46', lambda: F.om_points(F.ENS, XY, {'models': 'ecmwf_ec46', 'daily': 'temperature_2m_max,precipitation_sum', 'forecast_days': 36}, weight=F._w(2, 51, 36))),
                     ('GEFS', lambda: F.om_points(F.ENS, XY, {'models': 'ncep_gefs05', 'daily': 'temperature_2m_max,precipitation_sum', 'forecast_days': 35}, weight=F._w(2, 31, 35))),
                     ('SEAS5', lambda: F.om_points(F.SEAS, XY, {'daily': 'temperature_2m_max,precipitation_sum', 'start_date': start.isoformat(), 'end_date': end.isoformat()}, weight=F._w(2, 51, (end - start).days + 1)))):
        try:
            res = fn(); models[name] = {'tmax': ens_daily(res, 'temperature_2m_max'), 'prcp': ens_daily(res, 'precipitation_sum')}
            log('modello', name, 'ok')
        except Exception as e:
            log('modello', name, 'non disponibile:', str(e)[:200])
    return models

def run(today, D0, labels):
    nm = norms()
    week0 = D0
    models = fetch_models(week0, week0 + dt.timedelta(days=7 * NWEEKS - 1))
    p = os.path.join(ROOT, 'data', 'mv.json')
    old = json.load(open(p)) if os.path.exists(p) else {}
    hist = old.get('history', []); pend = {x['start']: x for x in old.get('pending', [])}
    # ---- verify pending weeks with ERA5
    done = {h['start'] for h in hist}
    for k, x in sorted(pend.items()):
        a = dt.date.fromisoformat(k); b = a + dt.timedelta(days=6)
        if b > today - dt.timedelta(days=5) or k in done: continue
        try:
            obs = {'tmax': [{r: v for r, v in zip(e['daily']['time'], e['daily']['temperature_2m_max']) if v is not None} for e in F.era5(XY, a.isoformat(), b.isoformat(), 'temperature_2m_max')],
                   'prcp': [{r: v for r, v in zip(e['daily']['time'], e['daily']['precipitation_sum']) if v is not None} for e in F.era5(XY, a.isoformat(), b.isoformat(), 'precipitation_sum')]}
            oT, oP = weekly(obs, nm, a)
            h = dict(x, obs_t=[round(float(v), 2) for v in oT[:, 0]], obs_p=[round(float(v), 1) for v in oP[:, 0]])
            hist.append(h); log('verificata la settimana', k)
        except Exception as e:
            log('verifica non disponibile per', k, e)
    hist = hist[-30:]
    # ---- learn bias and skill (per model, per lead week) from history
    def stats(model, var, lead):
        errs = []
        for h in hist:
            f = h.get('fc', {}).get(model, {}).get(var); o = h.get('obs_' + var)
            if f and o and h.get('lead') == lead: errs += [fv - ov for fv, ov in zip(f, o) if fv is not None and ov is not None and np.isfinite(fv) and np.isfinite(ov)]
        n = len(errs); bias = float(np.mean(errs)) * n / (n + 24) if n else 0.0
        mse = (PRIOR[model][var] * 24 + float(np.sum(np.square(np.array(errs) - bias)))) / (24 + n)
        return bias, mse, n
    fc = {}; W = {}
    for m, ser in models.items():
        T, P = weekly(ser, nm, week0); fc[m] = {'t': T, 'p': P}
    mv_t = np.full((len(NAMES), NWEEKS), np.nan); mv_p = np.full((len(NAMES), NWEEKS), np.nan)
    for w in range(NWEEKS):
        for var, out in (('t', mv_t), ('p', mv_p)):
            num = np.zeros(len(NAMES)); den = np.zeros(len(NAMES))
            for m in fc:
                b, mse, n = stats(m, var, w); x = fc[m][var][:, w]
                ok = np.isfinite(x); wgt = 1.0 / mse
                num[ok] += wgt * (x[ok] - b); den[ok] += wgt
                W.setdefault(m, {}).setdefault(var, []).append(round(wgt, 4))
            out[:, w] = np.where(den > 0, num / np.maximum(den, 1e-9), np.nan)
    tot = {var: [sum(W[k][var][w] for k in W) for w in range(NWEEKS)] for var in ('t', 'p')}
    W = {m: {var: [round(W[m][var][w] / tot[var][w], 3) for w in range(NWEEKS)] for var in W[m]} for m in W}
    # ---- new pending forecasts (one per week start, lead 0..4) – keep latest issued before the week starts
    for w in range(NWEEKS):
        st = (week0 + dt.timedelta(days=7 * w)).isoformat()
        if dt.date.fromisoformat(st) <= today - dt.timedelta(days=3) and st in pend: continue
        rec = {'start': st, 'lead': w, 'issued': today.isoformat(),
               'fc': {m: {'t': [None if not np.isfinite(v) else round(float(v), 2) for v in fc[m]['t'][:, w]], 'p': [None if not np.isfinite(v) else round(float(v), 1) for v in fc[m]['p'][:, w]]} for m in fc}}
        rec['fc']['MV'] = {'t': [None if not np.isfinite(v) else round(float(v), 2) for v in mv_t[:, w]], 'p': [None if not np.isfinite(v) else round(float(v), 1) for v in mv_p[:, w]]}
        pend[st] = rec
    done = {h['start'] for h in hist}
    pend = [x for k, x in sorted(pend.items()) if k not in done and dt.date.fromisoformat(k) > today - dt.timedelta(days=45)]
    # ---- scores
    score = {}
    for m in list(PRIOR) + ['MV']:
        et, ep = [], []
        for h in hist:
            f = h.get('fc', {}).get(m)
            if not f: continue
            et += [abs(a - b) for a, b in zip(f['t'], h['obs_t']) if a is not None and b is not None and np.isfinite(b)]
            ep += [abs(a - b) for a, b in zip(f['p'], h['obs_p']) if a is not None and b is not None and np.isfinite(b)]
        score[m] = {'t': round(float(np.mean(et)), 2) if et else None, 'p': round(float(np.mean(ep)), 1) if ep else None, 'n': len(et) // max(len(NAMES), 1)}
    wk = [week0 + dt.timedelta(days=7 * w) for w in range(NWEEKS)]
    MESI = ['', 'gen', 'feb', 'mar', 'apr', 'mag', 'giu', 'lug', 'ago', 'set', 'ott', 'nov', 'dic']
    lab = [f'{d.day} {MESI[d.month]}' for d in wk]
    out = {'updated': today.isoformat(), 'weeks': lab, 'weekStart': [d.isoformat() for d in wk], 'points': {},
           'models': {m: {n: {'t': [None if not np.isfinite(v) else round(float(v), 2) for v in fc[m]['t'][j]], 'p': [None if not np.isfinite(v) else round(float(v), 1) for v in fc[m]['p'][j]]} for j, n in enumerate(NAMES)} for m in fc},
           'weights': W, 'score': score, 'history': hist, 'pending': pend, 'version': 'beta 0.1'}
    for j, n in enumerate(NAMES):
        out['points'][n] = {'lon': XY[j][0], 'lat': XY[j][1], 't': [None if not np.isfinite(v) else round(float(v), 2) for v in mv_t[j]], 'p': [None if not np.isfinite(v) else round(float(v), 1) for v in mv_p[j]]}
    it_t = np.nanmean(mv_t, 0); it_p = np.nanmean(mv_p, 0)
    out['italy'] = {'t': [round(float(v), 2) for v in it_t], 'p': [round(float(v), 1) for v in it_p]}
    json.dump(out, open(p, 'w'), ensure_ascii=False, separators=(',', ':'))
    log('MV Model scritto:', len(fc), 'modelli', 'Italia T', out['italy']['t'])

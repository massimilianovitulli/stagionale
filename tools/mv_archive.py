"""Permanent archive and verification of MV Long Range (weeks 1-6) and MV Season (fortnights up to 3 months).

  python tools/mv_archive.py <archive_dir>

1. save:   every MV issue found in pipeline/static/mv_state.json (all models + MV + MV without predictors, every grid point,
           every period) is copied once to <dir>/issues/<issued>.json. The pipeline state keeps only the last 60 verified
           periods and is reset when the grid changes: this copy is never pruned.
2. obs:    observed anomalies (ERA5) of every finished period are taken from the pipeline cache and kept in <dir>/obs.json;
           a period that ended at least 6 days ago and is still missing is computed here (at most 2 per run, free API limits).
3. verify: <dir>/verif.json with, per parameter (T, rain), lead class and area (Europe, Italy):
           error of MV, of each model and of climatology, skill = 1 - error/error of climatology, % of right sign,
           effect of the predictors (MV against MV0) and a reliability verdict.
"""
import os, sys, json, glob, hashlib, datetime as dt
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(ROOT, 'pipeline'))
ARC = sys.argv[1] if len(sys.argv) > 1 else '/tmp/arc/mv'
STATE = os.path.join(ROOT, 'pipeline', 'static', 'mv_state.json'); NORMS = os.path.join(ROOT, 'pipeline', 'static', 'mv_norms.json')
LCNAME = ['settimana 1', 'settimana 2', 'settimane 3–4', 'settimane 5–6', 'oltre 6 settimane']
LCLASS = lambda d: 0 if d < 7 else 1 if d < 14 else 2 if d < 28 else 3 if d < 42 else 4
MIN_PERIODS = 4                       # periods needed before a verdict
TODAY = dt.date.today()
os.makedirs(os.path.join(ARC, 'issues'), exist_ok=True)
phash = lambda pts: hashlib.md5(json.dumps([[round(a, 2), round(b, 2)] for a, b in pts]).encode()).hexdigest()[:10]
jload = lambda p, d: json.load(open(p)) if os.path.exists(p) else d
def jsave(p, o): json.dump(o, open(p, 'w'), ensure_ascii=False, separators=(',', ':'))

# ---------- 1. save the issues
st = jload(STATE, {}); pts = st.get('points') or []; H = phash(pts) if pts else None
recs = list(st.get('pending', [])) + list(st.get('history', []))
by = {}
for r in recs: by.setdefault(r['issued'], {})[(r['start'], r['end'])] = r
new = 0
for iss, rr in sorted(by.items()):
    fn = os.path.join(ARC, 'issues', iss + '.json')
    old = jload(fn, None)
    keep = {(x['start'], x['end']): x for x in (old or {}).get('recs', [])}
    add = [r for k, r in rr.items() if k not in keep]
    if old and not add: continue
    for r in add: keep[(r['start'], r['end'])] = {k: v for k, v in r.items() if k != 'obs'}
    jsave(fn, {'issued': iss, 'pts': (old or {}).get('pts') or pts, 'ph': (old or {}).get('ph') or H, 'recs': sorted(keep.values(), key=lambda x: x['start'])})
    new += 1
print('emissioni salvate o completate:', new, flush=True)

# ---------- 2. observations
OBS = jload(os.path.join(ARC, 'obs.json'), {})
def put_obs(key, o, ph):
    if key not in OBS and o: OBS[key] = {'ph': ph, 't': o.get('t'), 'p': o.get('p')}
for k, o in (st.get('obs') or {}).items(): put_obs(k, o, H)
for h in st.get('history', []): put_obs(h['start'] + '/' + h['end'], h.get('obs'), H)
ISS = [jload(f, None) for f in sorted(glob.glob(os.path.join(ARC, 'issues', '*.json')))]
ISS = [x for x in ISS if x]
need = {}
for x in ISS:
    for r in x['recs']:
        k = r['start'] + '/' + r['end']
        if k not in OBS and dt.date.fromisoformat(r['end']) <= TODAY - dt.timedelta(days=6): need.setdefault(k, x['pts'])
if need:
    import fetch as F
    nm = jload(NORMS, {})
    def clim(nv, a, b, var):
        v = [nv[var][(a + dt.timedelta(days=k)).timetuple().tm_yday - 1] for k in range((b - a).days + 1)]
        return float(np.mean(v)) if var == 't' else float(np.sum(v))
    for k, P in sorted(need.items())[:2]:
        a, b = (dt.date.fromisoformat(s) for s in k.split('/')); n = (b - a).days + 1
        sel = [i for i, p in enumerate(P) if nm.get(f'{p[0]:.2f},{p[1]:.2f}')]
        try:
            oT = F.era5([P[i] for i in sel], a.isoformat(), b.isoformat(), 'temperature_2m_mean'); oP = F.era5([P[i] for i in sel], a.isoformat(), b.isoformat(), 'precipitation_sum')
        except Exception as e: print('ERA5 non disponibile per', k, e); continue
        t = [None] * len(P); pr = [None] * len(P)
        for i, rt, rp in zip(sel, oT, oP):
            nv = nm[f'{P[i][0]:.2f},{P[i][1]:.2f}']
            tv = [v for v in rt['daily']['temperature_2m_mean'] if v is not None]; pv = [v for v in rp['daily']['precipitation_sum'] if v is not None]
            if len(tv) >= 0.8 * n: t[i] = round(float(np.mean(tv) - clim(nv, a, b, 't')), 2)
            if len(pv) >= 0.8 * n: c = clim(nv, a, b, 'p'); pr[i] = round(float(np.clip(100 * (np.sum(pv) * n / len(pv) - c) / max(c, 3.0), -95, 250)), 1)
        OBS[k] = {'ph': phash(P), 't': t, 'p': pr}; print('osservato calcolato qui:', k, flush=True)
jsave(os.path.join(ARC, 'obs.json'), OBS)

# ---------- 3. verification
THR = {'t': 0.5, 'p': 20.0}           # anomalies smaller than this count as "near normal" for the sign test
def blank(): return {'n': 0, 'per': set(), 'ae': {}, 'hit': [0, 0]}
acc = {}                               # (area, var, lc) -> stats
rows = []                              # Italy, MV, per verified period and issue
for x in ISS:
    P = np.array(x['pts'], float); ita = (P[:, 0] >= 6) & (P[:, 0] <= 19.5) & (P[:, 1] >= 36) & (P[:, 1] <= 47.5)
    for r in x['recs']:
        k = r['start'] + '/' + r['end']; o = OBS.get(k)
        if not o or o.get('ph') != x.get('ph'): continue
        partial = r['start'] < x['issued']             # period already running when issued: not a real forecast
        lc = LCLASS(r['lead'])
        for v in ('t', 'p'):
            ob = np.array([np.nan if z is None else z for z in (o.get(v) or [])], float)
            if ob.size != len(P): continue
            for area, msk in (('eu', np.ones(len(P), bool)), ('it', ita)):
                if partial: continue
                s = acc.setdefault((area, v, lc), blank()); ok0 = msk & np.isfinite(ob)
                if not ok0.any(): continue
                s['per'].add(k); s['n'] += 1
                fcs = dict(r['fc']); fcs['CLIM'] = {v: [0.0] * len(P)}
                for m, f in fcs.items():
                    if v not in f: continue
                    fa = np.array([np.nan if z is None else z for z in f[v]], float); ok = ok0 & np.isfinite(fa)
                    if ok.any(): s['ae'].setdefault(m, []).extend(np.abs(fa[ok] - ob[ok]).tolist())
                    if m == 'MV':
                        big = ok & (np.abs(ob) >= THR[v]); s['hit'][0] += int(np.sum(np.sign(fa[big]) == np.sign(ob[big]))); s['hit'][1] += int(big.sum())
            if v == 't' and ita.any():
                mv = np.array([np.nan if z is None else z for z in r['fc'].get('MV', {}).get('t', [])], float)
                if mv.size == len(P) and np.isfinite(ob[ita]).any():
                    rows.append({'issued': x['issued'], 'start': r['start'], 'end': r['end'], 'lead': r['lead'], 'partial': partial,
                                 'obs': round(float(np.nanmean(ob[ita])), 2), 'mv': round(float(np.nanmean(mv[ita])), 2)})
def verdict(n, sk, hit):
    if n < MIN_PERIODS: return 'in raccolta'
    if sk is not None and sk >= 0.15 and (hit is None or hit >= 0.6): return 'affidabile'
    if sk is not None and sk > 0: return 'indicativo'
    return 'non affidabile'
out = {'updated': TODAY.isoformat(), 'issues': len(ISS), 'first': ISS[0]['issued'] if ISS else None, 'last': ISS[-1]['issued'] if ISS else None,
       'records': sum(len(x['recs']) for x in ISS), 'periods_obs': len(OBS), 'lclass': LCNAME, 'min_periods': MIN_PERIODS, 'table': [], 'italy': rows[-40:]}
ends = sorted({r['end'] for x in ISS for r in x['recs'] if r['start'] >= x['issued'] and r['start'] + '/' + r['end'] not in OBS})
out['next'] = (dt.date.fromisoformat(ends[0]) + dt.timedelta(days=6)).isoformat() if ends else None
for area in ('it', 'eu'):
    for v in ('t', 'p'):
        for lc in range(5):
            s = acc.get((area, v, lc))
            if not s: out['table'].append({'area': area, 'v': v, 'lc': lc, 'n': 0, 'verdict': 'in raccolta'}); continue
            mae = {m: round(float(np.mean(a)), 2 if v == 't' else 1) for m, a in s['ae'].items() if a}
            sk = round(1 - mae['MV'] / mae['CLIM'], 2) if mae.get('MV') is not None and mae.get('CLIM') else None
            hit = round(s['hit'][0] / s['hit'][1], 2) if s['hit'][1] else None
            drift = round(mae['MV0'] - mae['MV'], 2) if v == 't' and 'MV0' in mae and 'MV' in mae else None
            out['table'].append({'area': area, 'v': v, 'lc': lc, 'n': len(s['per']), 'mae': mae, 'skill': sk, 'hit': hit, 'drift': drift, 'verdict': verdict(len(s['per']), sk, hit)})
jsave(os.path.join(ARC, 'verif.json'), out)
print('verifica:', out['issues'], 'emissioni,', out['records'], 'previsioni archiviate,', len(OBS), 'periodi osservati; prossima verifica', out['next'], flush=True)

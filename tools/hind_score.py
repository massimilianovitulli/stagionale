"""Verification of the rebuilt past forecasts (tools/hindcast.py) against the IFS analysis, on the large-scale patterns.

  python tools/hind_score.py <dir with the npz files> <out.json>

For every model (ifs, aifs, gefs), the plain mean of the models available on the same day (MEDIA) and the same models after the
removal of their own systematic error (learned on the other months only: leave-one-month-out, so the gain is honest):
  ACC   anomaly correlation of the pattern (anomalies from ERA5 1991-2020, area mean removed, cos-latitude weights)
  RMSE  root mean square error; BIAS mean error
for z500, z850, t850, t2m, by lead day (1-15) and lead week (1-5), on Euro-Atlantic, Europe and Italy.
Also writes <out>_bias.npz: the mean error maps per model, variable, lead week and month (for the correction of the MV Model)."""
import os, sys, glob, json, datetime as dt
import numpy as np
D = sys.argv[1] if len(sys.argv) > 1 else '/tmp/hind'; OUT = sys.argv[2] if len(sys.argv) > 2 else '/tmp/hind_verif.json'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CP = os.path.join(ROOT, 'pipeline', 'static', 'hind_clim.npz'); VARS = ['z500', 'z850', 't850', 't2m']
LAT = np.arange(25, 72.001, 1.0); LON = np.arange(-40, 45.001, 1.0)
CLIM_SRC = 'ERA5 1991-2020' if os.path.exists(CP) else None
CLIM = np.load(CP)['c'].astype(np.float32) if CLIM_SRC else None                                         # var, month, lat, lon
W0 = np.cos(np.radians(LAT))[:, None] * np.ones((1, len(LON)))
def box(lo0, lo1, la0, la1): return ((LON[None, :] >= lo0) & (LON[None, :] <= lo1) & (LAT[:, None] >= la0) & (LAT[:, None] <= la1))
AREAS = {'eatl': box(-40, 45, 25, 72), 'eu': box(-10, 30, 35, 62), 'it': box(5, 20, 36, 48)}
def clim_at(t):
    """monthly climatology interpolated to the day of year (months centred on the 15th)"""
    m = t.month - 1; d0 = dt.date(t.year, t.month, 15)
    if t.date() >= d0: m2 = (m + 1) % 12; d1 = (dt.date(t.year + (t.month == 12), m2 + 1, 15))
    else: m2 = (m - 1) % 12; d1 = dt.date(t.year - (t.month == 1), m2 + 1, 15)
    w = abs((t.date() - d0).days) / abs((d1 - d0).days); return (1 - w) * CLIM[:4, m] + w * CLIM[:4, m2]

# ---------- truth: analyses at 00 and 12 UTC
TRUTH = {}
G0 = 9.80665
def fix_units(F):
    """F[..., var, lat, lon] with var = z500, z850, t850, t2m: some archives give geopotential instead of height"""
    for k, lim in ((0, 20000), (1, 5000)):
        X = F[..., k, :, :]; m = np.nanmean(X, axis=(-2, -1), keepdims=True); F[..., k, :, :] = np.where(m > lim, X / G0, X)
    return F
for f in sorted(glob.glob(os.path.join(D, 'ana_*.npz'))):
    if os.path.getsize(f) == 0: continue
    z = np.load(f); A = fix_units(z['a'].astype(np.float32))
    for i, d in enumerate(z['days']):
        for h in (0, 1):
            if np.isfinite(A[i, h, 0]).mean() > 0.9: TRUTH[dt.datetime.fromisoformat(str(d)) + dt.timedelta(hours=12 * h)] = A[i, h]
print('analisi:', len(TRUTH), 'istanti', flush=True)
if CLIM is None:   # provisional: monthly means of the analyses themselves (2023-2026), until the ERA5 climatology is ready
    CLIM = np.zeros((5, 12, len(LAT), len(LON)), np.float32)
    for m in range(12):
        X = [a for t, a in TRUTH.items() if t.month == m + 1]
        if X: CLIM[:4, m] = np.nanmean(X, 0)
    CLIM_SRC = 'media delle analisi 2023-2026 (provvisoria)'
print('climatologia:', CLIM_SRC, flush=True)

# ---------- forecasts -> daily-mean pairs (forecast, truth, climatology) per lead day
def load(model):
    out = {}
    for f in sorted(glob.glob(os.path.join(D, f'{model}_*.npz'))):
        if os.path.getsize(f) == 0: continue
        z = np.load(f)
        F = fix_units(z['f'][:, :, :4].astype(np.float32))
        for i, d in enumerate(z['inits']): out[str(d)] = (F[i], list(z['steps']))
    return out
MODELS = ['ifs', 'aifs', 'gefs']; FC = {m: load(m) for m in MODELS}
print({m: len(v) for m, v in FC.items()}, flush=True)
NL = 35
def daily(model, init):
    """lead day L -> (forecast mean of steps 24L-12 and 24L, truth at the same times, climatology), None where missing"""
    F, S = FC[model][init]; t0 = dt.datetime.fromisoformat(init); out = {}
    for L in range(1, NL + 1):
        if 24 * L not in S or 24 * L - 12 not in S: continue
        f = 0.5 * (F[S.index(24 * L - 12)] + F[S.index(24 * L)])
        ta, tb = t0 + dt.timedelta(hours=24 * L - 12), t0 + dt.timedelta(hours=24 * L)
        if not np.isfinite(f[0]).mean() > 0.9: continue
        o = 0.5 * (TRUTH[ta] + TRUTH[tb]) if ta in TRUTH and tb in TRUTH else None
        out[L] = (f, o, clim_at(ta))
    return out
P = {m: {i: daily(m, i) for i in FC[m]} for m in MODELS}

# ---------- leave-one-month-out bias of each model (per variable, lead week, grid point)
def wk(L): return (L - 1) // 7
def bias_maps(m, skip_month=None):
    acc = {}
    for i, dd in P[m].items():
        if skip_month and i[:7] == skip_month: continue
        for L, (f, o, c) in dd.items():
            if o is None: continue
            e = f - o; s = acc.setdefault(wk(L), [0, 0]); s[0] = s[0] + np.nan_to_num(e); s[1] = s[1] + np.isfinite(e)
    return {k: np.where(v[1] >= 3, v[0] / np.maximum(v[1], 1), 0.0) for k, v in acc.items()}
BIAS_CV = {m: {mon: bias_maps(m, mon) for mon in sorted({i[:7] for i in P[m]})} for m in MODELS}

# ---------- scores
def acc_c(fa, oa, msk):
    w = W0[msk]; a = fa[msk]; b = oa[msk]; ok = np.isfinite(a) & np.isfinite(b); w, a, b = w[ok], a[ok], b[ok]
    a = a - np.sum(w * a) / np.sum(w); b = b - np.sum(w * b) / np.sum(w)
    den = np.sqrt(np.sum(w * a * a) * np.sum(w * b * b)); return float(np.sum(w * a * b) / den) if den > 0 else np.nan
def rmse(f, o, msk): w = W0[msk]; e = (f - o)[msk]; ok = np.isfinite(e); return float(np.sqrt(np.sum(w[ok] * e[ok] ** 2) / np.sum(w[ok])))
def bias(f, o, msk): w = W0[msk]; e = (f - o)[msk]; ok = np.isfinite(e); return float(np.sum(w[ok] * e[ok]) / np.sum(w[ok]))
R = {}   # (name, var, area, kind, lead) -> lists
def add(name, kind, lead, f, o, c):
    for k, v in enumerate(VARS):
        for a, msk in AREAS.items():
            s = R.setdefault((name, v, a, kind, lead), {'acc': [], 'rmse': [], 'bias': []})
            s['acc'].append(acc_c(f[k] - c[k], o[k] - c[k], msk)); s['rmse'].append(rmse(f[k], o[k], msk)); s['bias'].append(bias(f[k], o[k], msk))
inits = sorted(set().union(*[set(P[m]) for m in MODELS]))
for i in inits:
    mon = i[:7]; days = {}
    for m in MODELS:
        dd = P[m].get(i)
        if not dd: continue
        B = BIAS_CV[m].get(mon, {})
        for L, (f, o, c) in dd.items():
            if o is None: continue
            add(m, 'd', L, f, o, c); fc = f - B[wk(L)] if wk(L) in B else f
            add(m + '+corr', 'd', L, fc, o, c); days.setdefault(L, []).append((m, f, fc, o, c))
    for L, lst in days.items():
        if len(lst) >= 2 and L <= 15:
            add('MEDIA', 'd', L, np.mean([x[1] for x in lst], 0), lst[0][3], lst[0][4]); add('MEDIA+corr', 'd', L, np.mean([x[2] for x in lst], 0), lst[0][3], lst[0][4])
    # weekly means (all 7 days present)
    for m in MODELS + ['MEDIA']:
        for w in range(5):
            Ls = range(7 * w + 1, 7 * w + 8)
            if m == 'MEDIA': src = [[x for x in days.get(L, []) ] for L in Ls]; ok = all(len(s_) >= 2 for s_ in src) and w < 2
            else: src = [[x for x in days.get(L, []) if x[0] == m] for L in Ls]; ok = all(len(s_) == 1 for s_ in src)
            if not ok: continue
            for corr in (0, 1):
                f = np.mean([np.mean([x[2 if corr else 1] for x in s_], 0) for s_ in src], 0); o = np.mean([s_[0][3] for s_ in src], 0); c = np.mean([s_[0][4] for s_ in src], 0)
                add(m + ('+corr' if corr else ''), 'w', w + 1, f, o, c)
res = []
for (name, v, a, kind, lead), s in sorted(R.items()):
    res.append({'m': name, 'v': v, 'a': a, 'k': kind, 'l': lead, 'n': len(s['acc']), 'acc': round(float(np.nanmean(s['acc'])), 3),
                'rmse': round(float(np.nanmean(s['rmse'])), 2), 'bias': round(float(np.nanmean(s['bias'])), 2)})
json.dump({'updated': dt.date.today().isoformat(), 'clim': CLIM_SRC, 'inits': len(inits), 'first': inits[0] if inits else None, 'last': inits[-1] if inits else None,
           'n': {m: len(P[m]) for m in MODELS}, 'truth': len(TRUTH), 'rows': res}, open(OUT, 'w'), separators=(',', ':'))
# full-sample bias maps for the MV correction
BM = {m: bias_maps(m) for m in MODELS}
np.savez_compressed(OUT.replace('.json', '_bias.npz'), **{f'{m}_w{k + 1}': v.astype(np.float16) for m, d in BM.items() for k, v in d.items()}, vars=np.array(VARS), lat=LAT, lon=LON)
# summary in the log
def pick(m, v, a, k, l): return next((r for r in res if (r['m'], r['v'], r['a'], r['k'], r['l']) == (m, v, a, k, l)), None)
for v in VARS:
    for k, ls in (('d', (1, 3, 5, 7, 10, 15)), ('w', (1, 2, 3, 4, 5))):
        line = []
        for l in ls:
            cells = []
            for m in ('ifs', 'aifs', 'gefs', 'MEDIA', 'MEDIA+corr', 'gefs+corr'):
                r = pick(m, v, 'eu', k, l)
                if r: cells.append(f"{m}={r['acc']:.2f}")
            line.append(f'{k}{l}: ' + ' '.join(cells))
        print(v, 'ACC Europa |', ' | '.join(line), flush=True)
for a in ('eu', 'it'):
    for v in VARS:
        for k, ls in (('d', (1, 3, 5, 7, 10, 15)), ('w', (1, 2, 3, 4, 5))):
            out = []
            for l in ls:
                c = []
                for m in ('ifs', 'aifs', 'gefs', 'MEDIA'):
                    r0, r1 = pick(m, v, a, k, l), pick(m + '+corr', v, a, k, l)
                    if r0: c.append(f"{m} acc {r0['acc']:.2f}/{r1['acc'] if r1 else float('nan'):.2f} rmse {r0['rmse']:.1f}/{r1['rmse'] if r1 else float('nan'):.1f} bias {r0['bias']:+.1f} n{r0['n']}")
                out.append(f'{k}{l}: ' + '; '.join(c))
            print('RIEPILOGO', a, v, ' || '.join(out), flush=True)

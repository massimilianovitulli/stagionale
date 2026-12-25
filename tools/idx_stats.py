"""Statistics on the history of the indices (job N, phase 2): which links between an index and the weather that follows are real enough to get a
weight in the MV Model. Reads the files of tools/idx_hist.py (folder IDX_OUT, default idxhist/) and writes JSON tables and docs/indici-storia.md.
It changes nothing in the forecast: it ends with evidence and a proposal.

  python tools/idx_stats.py run [--out DIR] [--doc FILE]      every analysis on the training winters (the last block of winters is not read)
  python tools/idx_stats.py final [--out DIR]                 ONCE: the surviving links, with their coefficients frozen, on the winters never touched
  python tools/idx_stats.py --test                            invented data with known hidden links, and pure noise

THE RULES (fixed before seeing any data)
  unit        the winter (1 October - 30 June of the following year, 55 pentads). Nothing is ever shuffled inside a winter.
  test        correlation between the index (pentad mean, departure from the mean of that pentad over the winters) and the target `lag` pentads later;
              p-value by permuting whole winters of the index against the target (keeps the memory inside each winter and the seasonal cycle).
  many tests  every index x lag x target x group of months is one test; the number of tests is written in the output. False discovery rate in two
              steps (Benjamini and Bogomolov 2014): first the PAIRS index-target (one Simes p-value per pair over all its lags and months,
              Benjamini-Hochberg across the pairs at 10%), then, inside each pair that passed, Benjamini-Hochberg across its lags and months at
              10% x (pairs passed / pairs tested). A plain single-step control lets through isolated lags and months of pairs with no link.
  out of sample  leave one winter out: the slope comes from the other winters, the error is measured on the one left out. Skill against climatology
              (always zero anomaly) and against damped persistence of the target itself.
  a link enters the proposal only if: FDR q < 0.10, same sign in the two halves of the training winters, error lower than climatology out of sample.
  final block the winters from FINAL_FROM on are not loaded by `run`. `final` reads them once and writes final.json; a second run is refused.
  state-dependent weight of the NAM: fixed weight, weight by state (after a major warming / after a strong vortex / otherwise), weight growing with the
              depth of the descent. The simplest wins unless another one has a lower leave-one-winter-out error by more than one standard error.
"""
import os, sys, json, math, datetime as dt
import numpy as np

OUT = os.environ.get('IDX_OUT', 'idxhist')
NP_W, P0 = 55, 54            # pentads in a winter; the first one is pentad 54 of the year (28 September - 2 October)
ND_W = NP_W * 5
FINAL_FROM = 2016            # winters named by the year of their January: 2016 = winter 2015/16
MAIN_FROM = 1980             # the satellite era; earlier winters only as a separate test
LAGS = list(range(13))       # 0..12 pentads = 0..60 days
GROUPS = {'nov': [11], 'dic': [12], 'gen': [1], 'feb': [2], 'mar': [3], 'nov-mar': [11, 12, 1, 2, 3]}
PMON = np.array([(dt.date(2001, 1, 1) + dt.timedelta(days=5 * ((P0 + p) % 73) + 2)).month for p in range(NP_W)])    # month of each pentad of the winter
def log(*a): print('[stat]', *a, flush=True)

# ------------------------------------------------------------------ data: winter arrays
def load(folder, final=False, early=False):
    """the files of idx_hist -> {'win': winters, 'D': {index: [W, 275] daily}, 'X': {index: [W, 55] pentad means}, 'Y': {target: [W, 55]}, 'G': {grid: [W, 55, n]}, 'ev': events by winter}
       final=False: the winters from FINAL_FROM on are not read at all; early=True: only the winters before MAIN_FROM"""
    Z = np.load(os.path.join(folder, 'daily.npz')); ords = Z['ords']; T = np.load(os.path.join(folder, 'targets.npz'), allow_pickle=False); E = json.load(open(os.path.join(folder, 'events.json')))
    d0 = dt.date.fromordinal(int(ords[0])); d1 = dt.date.fromordinal(int(ords[-1])); wins = []
    if final: wins = [w for w in range(d0.year + 1, d1.year + 1) if w >= FINAL_FROM]
    elif early: wins = [w for w in range(d0.year + 1, d1.year + 1) if w < MAIN_FROM]            # before the satellites: a separate test only
    else: wins = [w for w in range(d0.year + 1, d1.year + 1) if MAIN_FROM <= w < FINAL_FROM]
    pos = {int(o): i for i, o in enumerate(ords)}; start = lambda w: dt.date(w - 1, 9, 28).toordinal()
    def daily(a):
        out = np.full((len(wins), ND_W), np.nan, np.float32)
        for k, w in enumerate(wins):
            for j in range(ND_W):
                i = pos.get(start(w) + j)
                if i is not None: out[k, j] = a[i]
        return out
    D = {k: daily(Z[k]) for k in Z.files if k != 'ords'}
    import warnings
    with warnings.catch_warnings(): warnings.simplefilter('ignore'); X = {k: np.nanmean(v.reshape(len(wins), NP_W, 5), 2) for k, v in D.items()}
    yr = T['year'].astype(int); pe = T['pentad'].astype(int); ix = {(int(y), int(p)): i for i, (y, p) in enumerate(zip(yr, pe))}
    def pent(A):
        out = np.full((len(wins), NP_W) + A.shape[1:], np.nan, np.float32)
        for k, w in enumerate(wins):
            for p in range(NP_W):
                q = P0 + p; i = ix.get((w - 1, q) if q < 73 else (w, q - 73))
                if i is not None: out[k, p] = A[i]
        return out
    Y = {str(n): pent(T['reg'][i]) for i, n in enumerate(T['reg_names'])}; sc = json.loads(str(T['scale'])); G = {}
    for k in T.files:
        if k[:3] in ('nh_', 'eu_') and T[k].ndim == 3:
            A = np.where(T[k] == -32768, np.nan, T[k].astype(np.float32) * sc[k.split('_')[1]]); G[k] = pent(A.reshape(len(A), -1))
    ev = {}
    for kind in ('major', 'minor', 'strong'):
        ev[kind] = []
        for e in E.get(kind, []):
            d = dt.date.fromisoformat(e['date']); w = d.year + (1 if d.month >= 9 else 0)
            if w in wins: ev[kind].append(dict(e, w=wins.index(w), day=d.toordinal() - start(w)))
    return {'win': wins, 'D': D, 'X': X, 'Y': Y, 'G': G, 'ev': ev}

# ------------------------------------------------------------------ 1. memory of an index
def efold(Dw, nboot=400, maxlag=60, seed=0):
    """Dw [W, days] of one index (NaN allowed). Autocorrelation inside the winters and its e-folding time in days, with a 5-95% interval (bootstrap of winters)"""
    A = Dw - np.nanmean(Dw, 0, keepdims=True); ok = np.isfinite(A); A = np.where(ok, A, 0); W = len(A)
    num = np.stack([(A[:, :A.shape[1] - L] * A[:, L:]).sum(1) for L in range(maxlag + 1)], 1); cnt = np.stack([(ok[:, :A.shape[1] - L] & ok[:, L:]).sum(1) for L in range(maxlag + 1)], 1)
    def tau(sel):
        n = num[sel].sum(0); c = np.maximum(cnt[sel].sum(0), 1); r = (n / c) / max(n[0] / c[0], 1e-12); k = np.where(r < 1 / math.e)[0]
        if not len(k): return float(maxlag), r
        k = k[0]; return (float(k - 1 + (r[k - 1] - 1 / math.e) / max(r[k - 1] - r[k], 1e-12)) if k > 0 else 0.0), r
    t, r = tau(np.arange(W)); rng = np.random.default_rng(seed); B = [tau(rng.integers(0, W, W))[0] for _ in range(nboot)]
    return {'days': round(t, 1), 'lo': round(float(np.percentile(B, 5)), 1), 'hi': round(float(np.percentile(B, 95)), 1), 'acf': [round(float(x), 3) for x in r[::5]], 'winters': W}

# ------------------------------------------------------------------ the core test: lagged correlation with permutation of winters
def anom(A):
    """departure from the mean of each pentad over the winters; NaN -> 0 with a mask"""
    with np.errstate(all='ignore'): a = A - np.nanmean(A, 0, keepdims=True)
    ok = np.isfinite(a); return np.where(ok, a, 0).astype(np.float64), ok
def pairs(x, Y, months, lag):
    """x [W, P] index, Y [W, P, n] targets: the pairs (index at p in `months`, target at p+lag) -> (X [W, m], Yl [W, m, n])"""
    p = np.where(np.isin(PMON, months) & (np.arange(NP_W) + lag < NP_W))[0]; return x[:, p], Y[:, p + lag]
def perm_test(X, Yl, nperm=1000, seed=0):
    """X [W, m], Yl [W, m, n], anomalies with zeros where missing. Returns r [n], p [n] (two-sided, whole winters of X permuted against Yl), slope [n]"""
    W = len(X); C = np.einsum('wt,vtn->wvn', X, Yl); sx = (X ** 2).sum(); sy = (Yl ** 2).sum((0, 1)); nrm = np.sqrt(np.maximum(sx * sy, 1e-30))
    obs = np.einsum('wwn->n', C); rng = np.random.default_rng(seed); cnt = np.zeros(C.shape[2]); ar = np.arange(W)
    for _ in range(nperm):
        cnt += np.abs(C[rng.permutation(W), ar].sum(0)) >= np.abs(obs) - 1e-12
    return obs / nrm, (1 + cnt) / (1 + nperm), obs / max(sx, 1e-30)
def bh(p):
    """Benjamini-Hochberg q-values"""
    p = np.asarray(p, float); n = len(p); o = np.argsort(p); q = p[o] * n / (np.arange(n) + 1); q = np.minimum.accumulate(q[::-1])[::-1]; out = np.empty(n); out[o] = np.minimum(q, 1); return out
def lowo(X, y, extra=None):
    """leave one winter out. X [W, m] (or [W, m, k] for several predictors), y [W, m]. Mean squared error per winter of: climatology (0), the regression,
       and, with extra [W, m] (the target's own value at the time of the index), damped persistence alone and persistence + index"""
    X3 = X[..., None] if X.ndim == 2 else X; W = len(y); e0 = (y ** 2).mean(1); e1 = np.zeros(W); ep = np.zeros(W); epx = np.zeros(W)
    def fit(A, b): return np.linalg.lstsq(A.reshape(-1, A.shape[-1]), b.reshape(-1), rcond=None)[0]
    for w in range(W):
        tr = np.arange(W) != w; c = fit(X3[tr], y[tr]); e1[w] = ((y[w] - X3[w] @ c) ** 2).mean()
        if extra is not None:
            Pp = extra[..., None]; c = fit(Pp[tr], y[tr]); ep[w] = ((y[w] - Pp[w] @ c) ** 2).mean(); Q = np.concatenate([Pp, X3], -1); c = fit(Q[tr], y[tr]); epx[w] = ((y[w] - Q[w] @ c) ** 2).mean()
    return e0, e1, (ep if extra is not None else None), (epx if extra is not None else None)

def scan(data, indices, targets, nperm=1000, seed=0):
    """every index x group of months x lag x target: one family. Returns the table of all tests and the survivors of the three rules"""
    W = len(data['win']); half = np.arange(W) < W // 2; rows = []; Yn = [t for t in targets if t in data['Y']]
    Ya, Yok = anom(np.stack([data['Y'][t] for t in Yn], 2))
    for ki, name in enumerate(indices):
        x, xok = anom(data['X'][name])
        for g, months in GROUPS.items():
            for L in LAGS:
                X, Yl = pairs(x, Ya, months, L)
                if X.shape[1] == 0 or (X ** 2).sum() < 1e-12: continue
                r, p, b = perm_test(X, Yl, nperm, seed + 7919 * ki + 31 * L + len(g))
                r1 = np.einsum('wt,wtn->n', X[half], Yl[half]); r2 = np.einsum('wt,wtn->n', X[~half], Yl[~half])
                for j, t in enumerate(Yn): rows.append({'index': name, 'months': g, 'lag': L, 'target': t, 'r': float(r[j]), 'p': float(p[j]), 'slope': float(b[j]), 'same_sign': bool(r1[j] * r2[j] > 0), 'n': int(X.size)})
    fam = {}
    for i, r in enumerate(rows): fam.setdefault((r['index'], r['target']), []).append(i)
    keys = sorted(fam); simes = []
    for k in keys:
        pp = np.sort([rows[i]['p'] for i in fam[k]]); simes.append(float(np.min(pp * len(pp) / (np.arange(len(pp)) + 1))))
    qp = bh(simes); passed = [k for k, q in zip(keys, qp) if q < 0.10]; level = 0.10 * len(passed) / max(len(keys), 1)
    for k, q in zip(keys, qp):
        qi = bh([rows[i]['p'] for i in fam[k]])
        for i, x in zip(fam[k], qi): rows[i]['pair_q'] = float(q); rows[i]['q'] = float(x); rows[i]['fdr_ok'] = bool(q < 0.10 and x < level)
    surv = []
    for r in rows:
        if not (r['fdr_ok'] and r['same_sign']): continue
        x, _ = anom(data['X'][r['index']]); y, _ = anom(data['Y'][r['target']][..., None]); X, Yl = pairs(x, y, GROUPS[r['months']], r['lag']); _, own = pairs(y[..., 0], y, GROUPS[r['months']], r['lag'])
        yy = Yl[..., 0]; pers = pairs(y[..., 0], y, GROUPS[r['months']], 0)[1][..., 0][:, :yy.shape[1]]
        e0, e1, ep, epx = lowo(X, yy, pers); r['skill_clim'] = float(1 - e1.mean() / max(e0.mean(), 1e-30)); r['skill_beyond_persistence'] = float(1 - epx.mean() / max(ep.mean(), 1e-30))
        if r['skill_clim'] > 0:
            rng = np.random.default_rng(seed + 1); bs = []
            for _ in range(300):
                s = rng.integers(0, W, W); bs.append((X[s] * yy[s]).sum() / max((X[s] ** 2).sum(), 1e-30))
            r['slope_lo'], r['slope_hi'] = float(np.percentile(bs, 5)), float(np.percentile(bs, 95)); surv.append(r)
    return rows, surv

# ------------------------------------------------------------------ 2. overlap between indices
def overlap(data, names, months=(11, 12, 1, 2, 3), thr=0.6):
    p = np.where(np.isin(PMON, months))[0]; M = np.stack([anom(data['X'][n])[0][:, p].reshape(-1) for n in names], 1); M = M / np.maximum(M.std(0), 1e-12)
    R = np.corrcoef(M.T); Pm = np.linalg.pinv(R); d = np.sqrt(np.abs(np.diag(Pm))); part = -Pm / np.outer(d, d); np.fill_diagonal(part, 1); vif = np.diag(Pm)
    lab = list(range(len(names)))       # single linkage at |r| >= thr
    for i in range(len(names)):
        for j in range(i):
            if abs(R[i, j]) >= thr:
                a, b = lab[i], lab[j]; lab = [a if x == b else x for x in lab]
    groups = []
    for g in sorted(set(lab)):
        mem = [i for i, x in enumerate(lab) if x == g]; rep = mem[int(np.argmax([np.mean([abs(R[i, j]) for j in mem]) for i in mem]))] if len(mem) > 1 else mem[0]
        groups.append({'members': [names[i] for i in mem], 'representative': names[rep]})
    return {'names': names, 'corr': np.round(R, 2).tolist(), 'partial': np.round(part, 2).tolist(), 'vif': [round(float(v), 1) for v in vif], 'groups': groups, 'threshold': thr}
def chain(data, a, b, c, lag_ab, lag_bc):
    """does a act on c only through b? correlation of a(t) with c(t+lag_ab+lag_bc), and the same once b(t+lag_ab) is taken out of both (pentads)"""
    xa, xb, xc = (anom(data['X'][k])[0] for k in (a, b, c)); n = NP_W - lag_ab - lag_bc; p = np.where(np.isin(PMON[:n], [11, 12, 1, 2, 3]))[0]
    A = xa[:, p].reshape(-1); B = xb[:, p + lag_ab].reshape(-1); C = xc[:, p + lag_ab + lag_bc].reshape(-1); r = lambda u, v: float(np.corrcoef(u, v)[0, 1])
    res = lambda u, v: u - v * (u @ v) / max(v @ v, 1e-30)
    return {'chain': [a, b, c], 'lags_pentads': [lag_ab, lag_bc], 'r_ab': round(r(A, B), 2), 'r_bc': round(r(B, C), 2), 'r_ac': round(r(A, C), 2), 'r_ac_given_b': round(r(res(A, B), res(C, B)), 2)}

# ------------------------------------------------------------------ 3. composites after events
def composite(data, events, targets, nperm=1000, seed=0):
    """mean anomaly of each target 0..12 pentads after the events, with the p-value of the permutation of winters; events: list of (winter index, day in the winter)"""
    W = len(data['win']); ind = np.zeros((W, NP_W));
    for w, day in events:
        if 0 <= day < ND_W: ind[w, day // 5] += 1
    n = int(ind.sum()); Yn = [t for t in targets if t in data['Y']]; Ya, _ = anom(np.stack([data['Y'][t] for t in Yn], 2)); out = {'n': n, 'winters_with_event': int((ind.sum(1) > 0).sum()), 'targets': Yn, 'mean': [], 'p': []}
    if n == 0: return out
    for L in LAGS:
        X = ind[:, :NP_W - L]; Yl = Ya[:, L:]; _, p, _ = perm_test(X, Yl, nperm, seed + L); out['mean'].append((np.einsum('wt,wtn->n', X, Yl) / max(X.sum(), 1)).round(3).tolist()); out['p'].append(p.round(4).tolist())
    return out

# ------------------------------------------------------------------ 4. a weight of the NAM that depends on the state of the stratosphere
def state_arrays(data, key='nam150', days=45):
    """for every pentad: state 0 = none, 1 = within `days` after a major warming, 2 = within `days` after a strong vortex; depth = |mean of the index since the event|"""
    W = len(data['win']); st = np.zeros((W, NP_W), int); dep = np.zeros((W, NP_W)); Dd = data['D'][key]
    for kind, code in (('major', 1), ('strong', 2)):
        for e in data['ev'][kind]:
            w, d0 = e['w'], e['day']
            for p in range(NP_W):
                d = p * 5 + 2
                if 0 <= d - d0 <= days:
                    st[w, p] = code; seg = Dd[w, max(0, d0):d + 1]; dep[w, p] = abs(float(np.nanmean(seg))) if np.isfinite(seg).any() else 0
    return st, dep
def nam_weight(data, target, key='nam150', lags=(3, 4, 5, 6, 7, 8), months=(11, 12, 1, 2, 3)):
    """three ways to weigh the NAM for the mean of the target 15-45 days later; leave-one-winter-out error of each; the choice by the declared rule"""
    x, _ = anom(data['X'][key]); y, _ = anom(data['Y'][target]); st, dep = state_arrays(data, key); L1 = max(lags); p = np.where(np.isin(PMON, months) & (np.arange(NP_W) + L1 < NP_W))[0]
    yy = np.mean([y[:, p + L] for L in lags], 0); X = x[:, p]; S = st[:, p]; Dp = dep[:, p]
    M = {'fisso': X[..., None], 'per stato': np.stack([X * (S == 0), X * (S == 1), X * (S == 2)], -1), 'per profondità': np.stack([X, X * Dp], -1)}
    E = {k: lowo(v, yy)[1] for k, v in M.items()}; e0 = (yy ** 2).mean(1); base = E['fisso']; out = {'target': target, 'index': key, 'n_state': {'nessuno': int((S == 0).sum()), 'dopo riscaldamento': int((S == 1).sum()), 'dopo vortice forte': int((S == 2).sum())}, 'models': {}}
    best = 'fisso'
    for k, e in E.items():
        d = base - e; se = float(d.std(ddof=1) / math.sqrt(len(d))) if k != 'fisso' else 0.0
        out['models'][k] = {'skill_clim': round(float(1 - e.mean() / max(e0.mean(), 1e-30)), 3), 'gain_on_fixed': round(float(d.mean()), 4), 'se': round(se, 4)}
        if k != 'fisso' and d.mean() > se and d.mean() > (base - E[best]).mean(): best = k
    c = {k: np.linalg.lstsq(v.reshape(-1, v.shape[-1]), yy.reshape(-1), rcond=None)[0].round(3).tolist() for k, v in M.items()}; out['coef'] = c; out['chosen'] = best; return out

# ------------------------------------------------------------------ what the models miss (monthly hindcasts)
def miss(idx, obs, hind, nperm=2000, seed=0):
    """idx [years] index at the start, obs and hind [years, leads]: anomalies. Correlation of the index with the observed value, with the hindcast, and with what the hindcast missed"""
    out = []; rng = np.random.default_rng(seed); a = idx - idx.mean()
    for L in range(obs.shape[1]):
        o = obs[:, L] - obs[:, L].mean(); h = hind[:, L] - hind[:, L].mean(); e = o - h; r = lambda u, v: float(u @ v / math.sqrt(max((u @ u) * (v @ v), 1e-30)))
        re = r(a, e); cnt = sum(abs(r(rng.permutation(a), e)) >= abs(re) for _ in range(nperm)); out.append({'lead': L + 1, 'r_obs': round(r(a, o), 2), 'r_model': round(r(a, h), 2), 'r_missed': round(re, 2), 'p_missed': round((1 + cnt) / (1 + nperm), 4), 'years': len(a)})
    return out

# ------------------------------------------------------------------ the whole analysis, the proposal, the document
FAST = ['nao_cpc', 'ao_cpc', 'pna_cpc', 'ea_z500', 'scand_z500', 'eawr_z500', 'pol_z500']
STRAT = ['nam10', 'nam50', 'nam100', 'nam150', 'u60_10_z', 'hf100_40', 'hf100_w1_40', 'hf100_w2_40']
SLOW = ['snow_z', 'snow_oct_z', 'snow_adv28', 'nino34', 'qbo30', 'qbo50']
CENT = [f'c_{b}_{q}_z' for b in ('islanda', 'aleutine', 'azzorre', 'siberia', 'urali', 'genova', 'ionio') for q in ('v', 'lat', 'lon')]
def run(data, out, nperm=1000, doc=None, label='dati reali', targets=None, indices=None):
    os.makedirs(out, exist_ok=True); have = [k for k in (indices or FAST + STRAT + SLOW + CENT) if k in data['X'] and np.isfinite(data['X'][k]).mean() > 0.5]
    tg = targets or sorted(t for t in data['Y'] if t.split('|')[1] in ('t2m', 'pr') and (t.endswith('|cpc') or t.replace('|ncep', '|cpc') not in data['Y']))
    R = {'label': label, 'winters': [int(data['win'][0]), int(data['win'][-1])], 'n_winters': len(data['win']), 'final_block_from': FINAL_FROM, 'events': {k: len(v) for k, v in data['ev'].items()}}
    R['efold'] = {k: efold(data['D'][k]) for k in have if k in data['D'] and not k.startswith(('snow', 'nino', 'qbo', 'c_'))}
    ov = [k for k in have if k in FAST + STRAT]; R['overlap'] = overlap(data, ov) if len(ov) > 1 else None
    R['chains'] = [chain(data, *c) for c in (('hf100_40', 'nam10', 'nam150', 1, 2), ('nam10', 'nam150', 'ao_cpc', 2, 1), ('hf100_40', 'nam150', 'ao_cpc', 3, 1)) if all(k in have for k in c[:3])]
    rows, surv = scan(data, have, tg, nperm); R['family'] = {'tests': len(rows), 'indices': len(have), 'targets': len(tg), 'lags': len(LAGS), 'month_groups': len(GROUPS), 'pairs': len({(r['index'], r['target']) for r in rows}), 'pairs_passed': len({(r['index'], r['target']) for r in rows if r['pair_q'] < 0.10}), 'q_below_0.10': int(sum(r['fdr_ok'] for r in rows)),
                                                           'and_same_sign_in_both_halves': int(sum(r['fdr_ok'] and r['same_sign'] for r in rows)), 'and_better_than_climatology_out_of_sample': len(surv), 'permutations': nperm}
    R['survivors'] = surv; ev = data['ev']; comp = {}
    sets = {'riscaldamenti maggiori': [(e['w'], e['day']) for e in ev['major']], 'maggiori, tipo split': [(e['w'], e['day']) for e in ev['major'] if e.get('type') == 'split'], 'maggiori, tipo displacement': [(e['w'], e['day']) for e in ev['major'] if e.get('type') == 'displacement'],
            'maggiori scesi in troposfera': [(e['w'], e['day']) for e in ev['major'] if e.get('descended')], 'maggiori non scesi': [(e['w'], e['day']) for e in ev['major'] if e.get('descended') is False],
            'vortice forte': [(e['w'], e['day']) for e in ev['strong']], 'riscaldamenti minori': [(e['w'], e['day']) for e in ev['minor']]}
    for cond, key, f in (('El Niño', 'nino34', lambda v: v > 0.5), ('La Niña', 'nino34', lambda v: v < -0.5), ('QBO da est', 'qbo30', lambda v: v < 0), ('QBO da ovest', 'qbo30', lambda v: v > 0)):
        if key in data['X']: sets[f'maggiori con {cond}'] = [(e['w'], e['day']) for e in ev['major'] if f(np.nanmean(data['X'][key][e['w'], 10:30]))]
    for k, L in sets.items(): comp[k] = composite(data, L, tg, nperm)
    R['composites'] = comp; pc = [x for c in comp.values() for row in c['p'] for x in row]; R['composites_family'] = {'tests': len(pc), 'q_below_0.10': int((bh(pc) < 0.10).sum()) if pc else 0}
    R['nam_weight'] = [nam_weight(data, t) for t in tg if 'nam150' in data['X'] and t.split('|')[1] == 't2m']
    # the proposal: for each surviving (index, target), the lags that survive give the delay curve
    prop = {}
    for r in surv:
        k = (r['index'], r['target'], r['months']); prop.setdefault(k, []).append(r)
    R['proposal'] = [{'index': k[0], 'target': k[1], 'months': k[2], 'delay_days': [5 * r['lag'] for r in v], 'coef': [round(r['slope'], 3) for r in v], 'coef_lo': [round(r['slope_lo'], 3) for r in v], 'coef_hi': [round(r['slope_hi'], 3) for r in v],
                      'skill_clim': [round(r['skill_clim'], 3) for r in v], 'skill_beyond_persistence': [round(r['skill_beyond_persistence'], 3) for r in v], 'q': [round(r['q'], 4) for r in v]} for k, v in sorted(prop.items())]
    json.dump(R, open(os.path.join(out, 'idx_stats.json'), 'w'), ensure_ascii=False, indent=1)
    json.dump([{k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()} for r in rows if r['p'] < 0.05], open(os.path.join(out, 'idx_tests_p05.json'), 'w'), ensure_ascii=False)
    if doc: open(doc, 'w', encoding='utf-8').write(document(R))
    return R

def document(R):
    f = R['family']; L = ['# Indici e tempo che segue: cosa dice la storia', '', f"**Origine dei numeri: {R['label']}.** Inverni usati: {R['winters'][0]}–{R['winters'][1]} ({R['n_winters']}). Gli inverni dal {R['final_block_from']} in poi non sono stati letti: servono per la prova finale, che si fa una volta sola.", '',
         f"Eventi nel periodo: {R['events'].get('major', 0)} riscaldamenti stratosferici maggiori, {R['events'].get('minor', 0)} minori, {R['events'].get('strong', 0)} episodi di vortice forte. Con così pochi eventi ogni risultato sugli eventi è incerto: l'unità di misura è l'inverno, non il giorno.", '',
         '## In breve', '', f"- Prove fatte: **{f['tests']}** ({f['indices']} indici × {f['month_groups']} gruppi di mesi × {f['lags']} ritardi × {f['targets']} bersagli).", f"- Coppie indice-bersaglio provate: {f['pairs']}; coppie che passano il controllo sui falsi allarmi (FDR sotto il 10%): {f['pairs_passed']}; ritardi e mesi che passano dentro queste coppie: {f['q_below_0.10']}.", f"- Di questi, con lo stesso segno nelle due metà del periodo: {f['and_same_sign_in_both_halves']}.",
         f"- Di questi, con un errore più basso della climatologia sugli inverni lasciati fuori: **{f['and_better_than_climatology_out_of_sample']}**.", '', '## Quanto dura la memoria di ogni indice', '', '| Indice | Giorni perché il segnale scenda a un terzo | Intervallo 5–95% |', '|---|---|---|']
    for k, e in R['efold'].items(): L.append(f"| {k} | {str(e['days']).replace('.', ',')} | {str(e['lo']).replace('.', ',')} – {str(e['hi']).replace('.', ',')} |")
    L += ['', 'Un indice vale come previsore solo per un tempo dell\'ordine della sua memoria: oltre, il valore di oggi non dice più nulla.', '', '## Indici che dicono la stessa cosa', '']
    if R['overlap']:
        for g in R['overlap']['groups']:
            if len(g['members']) > 1: L.append(f"- {', '.join(g['members'])}: un solo segnale; rappresentante **{g['representative']}**.")
        L.append(''); L.append('Inflazione della varianza (sopra 5 l\'indice è quasi una copia degli altri): ' + ', '.join(f"{n} {str(v).replace('.', ',')}" for n, v in zip(R['overlap']['names'], R['overlap']['vif'])) + '.')
    for c in R['chains']: L.append(f"- Catena {' → '.join(c['chain'])}: correlazione del primo con l'ultimo {str(c['r_ac']).replace('.', ',')}; tolto l'anello di mezzo {str(c['r_ac_given_b']).replace('.', ',')}.")
    L += ['', '## Peso del NAM secondo lo stato della stratosfera', '', '| Bersaglio | Scelta | Fisso | Per stato | Per profondità |', '|---|---|---|---|---|']
    for n in R['nam_weight']: L.append(f"| {n['target']} | **{n['chosen']}** | " + ' | '.join(str(n['models'][k]['skill_clim']).replace('.', ',') for k in ('fisso', 'per stato', 'per profondità')) + ' |')
    L += ['', 'I numeri sono l\'abilità rispetto alla climatologia sugli inverni lasciati fuori (sopra zero = meglio della climatologia). Vince il peso fisso salvo che un altro sia migliore di più di un errore standard.', '', '## Dopo gli eventi', '', '| Gruppo | Eventi | Inverni |', '|---|---|---|']
    for k, c in R['composites'].items(): L.append(f"| {k} | {c['n']} | {c['winters_with_event']} |")
    L += ['', f"Prove sui compositi: {R['composites_family']['tests']}; sotto il 10% di falsi allarmi: {R['composites_family']['q_below_0.10']}.", '', '## Proposta', '']
    if R['proposal']:
        L += ['| Indice | Bersaglio | Mesi | Ritardo (giorni) | Coefficiente (intervallo) | Abilità fuori campione | Oltre la persistenza |', '|---|---|---|---|---|---|---|']
        for p in R['proposal']:
            i = int(np.argmax(p['skill_clim'])); L.append(f"| {p['index']} | {p['target']} | {p['months']} | {p['delay_days'][0]}–{p['delay_days'][-1]} | {p['coef'][i]} ({p['coef_lo'][i]} … {p['coef_hi'][i]}) | {p['skill_clim'][i]} | {p['skill_beyond_persistence'][i]} |".replace('.', ','))
    else: L.append('Nessun legame supera le tre regole: non si propone nessun nuovo previsore.')
    L += ['', '## Risultati negativi', '', f"Su {f['tests']} prove, {f['tests'] - f['and_better_than_climatology_out_of_sample']} non entrano nella proposta. L'elenco di tutte le prove con p sotto 0,05 è in `idx_tests_p05.json`; le altre non mostrano nulla.", '',
          '## Come è stato fatto', '', 'Le regole sono scritte in testa a `tools/idx_stats.py` e sono state fissate prima di vedere i dati: permutazione di inverni interi, controllo dei falsi allarmi su tutte le prove insieme, un inverno lasciato fuori a turno, stesso segno nelle due metà, blocco finale di inverni mai letto.', '']
    return '\n'.join(L)

def final(folder, out):
    f = os.path.join(out, 'final.json')
    if os.path.exists(f): raise SystemExit('la prova finale è già stata fatta: ' + f)
    R = json.load(open(os.path.join(out, 'idx_stats.json'))); tr = load(folder); fi = load(folder, final=True); res = []
    for p in R['proposal']:
        for d, c in zip(p['delay_days'], p['coef']):
            mu_x = np.nanmean(tr['X'][p['index']], 0, keepdims=True); mu_y = np.nanmean(tr['Y'][p['target']], 0, keepdims=True)       # anomalies against the TRAINING mean
            x = np.nan_to_num(fi['X'][p['index']] - mu_x); y = np.nan_to_num(fi['Y'][p['target']] - mu_y)[..., None]; X, Yl = pairs(x, y, GROUPS[p['months']], d // 5); yy = Yl[..., 0]
            res.append({'index': p['index'], 'target': p['target'], 'months': p['months'], 'delay_days': d, 'coef': c, 'skill_clim_final': round(float(1 - ((yy - c * X) ** 2).mean() / max((yy ** 2).mean(), 1e-30)), 3), 'winters': len(fi['win'])})
    json.dump({'opened': dt.datetime.now(dt.timezone.utc).isoformat(), 'winters': fi['win'], 'results': res}, open(f, 'w'), indent=1); log('prova finale scritta', f, len(res), 'legami')

# ------------------------------------------------------------------ invented data with known answers
def synth(seed=1, mode='signal', W=36, snow_flip=True):
    """winter arrays like those of load(). mode 'signal': known links hidden in noise; 'state': the NAM link is strong only after a major warming; 'noise': nothing is linked"""
    rng = np.random.default_rng(seed); n = ND_W + 60
    def ar(tau, sd=1.0, drive=None):
        phi = math.exp(-1 / tau); e = rng.normal(0, sd * math.sqrt(1 - phi ** 2), (W, n)); x = np.zeros((W, n))
        for t in range(1, n): x[:, t] = phi * x[:, t - 1] + e[:, t] + (drive[:, t] if drive is not None else 0)
        return x
    sig = mode != 'noise'; hf = ar(5); c40 = np.cumsum(hf, 1); hf40 = c40.copy(); hf40[:, 40:] = c40[:, 40:] - c40[:, :-40]
    nam10 = ar(30, drive=-0.06 * hf * sig); lagd = lambda a, k: np.concatenate([np.zeros((W, k)), a[:, :-k]], 1)
    nam150 = 0.8 * lagd(nam10, 10) * sig + ar(15, 0.6); ao = 0.7 * lagd(nam150, 5) * sig + ar(6, 0.7); nao = 0.6 * ao * sig + ar(7, 0.8); pna = ar(9); ea = ar(6)
    cut = lambda a: a[:, 60:].astype(np.float32); D = {'hf100_40': cut(hf40), 'nam10': cut(nam10), 'nam150': cut(nam150), 'ao_cpc': cut(ao), 'nao_cpc': cut(nao), 'pna_cpc': cut(pna), 'ea_z500': cut(ea)}
    snow = rng.normal(0, 1, W); D['snow_oct_z'] = np.repeat(snow[:, None], ND_W, 1).astype(np.float32)
    X = {k: v.reshape(W, NP_W, 5).mean(2) for k, v in D.items()}; ev = {'major': [], 'minor': [], 'strong': []}
    for w in range(W):
        for kind, f in (('major', lambda v: v < -1.6), ('strong', lambda v: v > 1.6)):
            d = np.where(f(D['nam10'][w, 40:180]))[0]
            if len(d): ev[kind].append({'w': w, 'day': int(d[0]) + 40, 'type': 'split' if w % 2 else 'displacement', 'descended': bool(abs(D['nam150'][w, d[0] + 40:d[0] + 85].mean()) > 0.5)})
    st = np.zeros((W, NP_W), int)
    for e in ev['major']:
        for p in range(NP_W):
            if 0 <= p * 5 + 2 - e['day'] <= 45: st[e['w'], p] = 1
    noise = lambda sd=1.0: ar(4, sd)[:, 60:].reshape(W, NP_W, 5).mean(2); Y = {}
    y = noise(0.5)                      # Scandinavia: colder 10-30 days after a negative NAM150 (lags 2..6 pentads, fading)
    if sig:
        for L, c in zip(range(2, 7), (0.9, 0.8, 0.6, 0.45, 0.3)):
            k = (1.4 * (st == 1) + 0.15 * (st != 1)) if mode == 'state' else 1.0; y[:, L:] += c * (k * X['nam150'])[:, :NP_W - L]
    Y['scandinavia|t2m|cpc'] = y
    y = noise(0.5)                      # Iberia: follows the NAO of the same pentad and of the one before, nothing later
    if sig: y += -0.7 * X['nao_cpc']; y[:, 1:] += -0.3 * X['nao_cpc'][:, :-1]
    Y['iberia|t2m|cpc'] = y
    y = noise(0.5)                      # Balkans in January: the October snow acts with one sign in the first half of the winters and the opposite in the second: must be refused
    if sig: y[:, 19:26] += (np.where((np.arange(W) < W // 2) | (not snow_flip), 1.0, -1.0) * snow)[:, None] * 0.9
    Y['balcani|t2m|cpc'] = y; Y['italia_sud|pr|cpc'] = noise(0.5); Y['francia|t2m|cpc'] = noise(0.5); Y['turchia|pr|cpc'] = noise(0.5)
    return {'win': list(range(1980, 1980 + W)), 'D': D, 'X': {k: v.astype(np.float32) for k, v in X.items()}, 'Y': {k: v.astype(np.float32) for k, v in Y.items()}, 'G': {}, 'ev': ev}

def test():
    import tempfile, shutil
    res = []
    def chk(c, m): res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + m)
    tmp = tempfile.mkdtemp(); IDX = ['nao_cpc', 'ao_cpc', 'pna_cpc', 'ea_z500', 'nam10', 'nam150', 'hf100_40', 'snow_oct_z']
    # --- memory: red noise of known e-folding time
    rng = np.random.default_rng(5)
    for tau in (5.0, 12.0, 25.0):
        phi = math.exp(-1 / tau); x = np.zeros((36, ND_W)); e = rng.normal(0, 1, x.shape)
        for t in range(1, ND_W): x[:, t] = phi * x[:, t - 1] + e[:, t]
        r = efold(x[:, 40:]); chk(r['lo'] <= tau <= r['hi'] and abs(r['days'] - tau) / tau < 0.3, f"memory of {tau:g} days found: {r['days']} ({r['lo']}–{r['hi']})")
    # --- false discovery rate on pure noise, and the test itself: p-values of independent red series must be uniform
    p = np.array([0.001, 0.008, 0.039, 0.041, 0.042, 0.06, 0.074, 0.205, 0.212, 0.216]); chk(np.allclose(bh(p)[:3], [0.01, 0.04, 0.084]), 'Benjamini-Hochberg on a textbook list')
    N = synth(11, 'noise'); t0 = __import__('time').time(); R0 = run(N, os.path.join(tmp, 'noise'), nperm=400, indices=IDX)
    f = R0['family']; chk(f['and_better_than_climatology_out_of_sample'] == 0, f"pure noise: {f['tests']} tests, pairs passed {f['pairs_passed']} of {f['pairs']}, proposed: {f['and_better_than_climatology_out_of_sample']}")
    rows, _ = scan(N, IDX, sorted(N['Y']), 400, 1); pv = np.array([r['p'] for r in rows]); chk(abs((pv < 0.05).mean() - 0.05) < 0.02 and abs((pv < 0.5).mean() - 0.5) < 0.06, f'pure noise: share of tests with p<0.05 is {(pv < 0.05).mean():.3f}, with p<0.5 is {(pv < 0.5).mean():.3f} (the test is honest with red series)')
    # --- hidden links
    S = synth(1, 'signal'); R = run(S, os.path.join(tmp, 'sig'), nperm=1000, indices=IDX, doc=os.path.join(tmp, 'doc.md'), label='DATI INVENTATI per la prova del metodo'); P = {(p['index'], p['target'].split('|')[0]): p for p in R['proposal'] if p['months'] == 'nov-mar'}
    chk(('nam150', 'scandinavia') in P and min(P[('nam150', 'scandinavia')]['coef']) > 0, 'the NAM150 → Scandinavia link is found, with the right sign')
    big = synth(99, 'signal', W=500); slope = lambda i, t, L: float((lambda X, Yl: (X * Yl[..., 0]).sum() / (X ** 2).sum())(*pairs(anom(big['X'][i])[0], anom(big['Y'][t][..., None])[0], GROUPS['nov-mar'], L)))
    if ('nam150', 'scandinavia') in P:
        q = P[('nam150', 'scandinavia')]; d = q['delay_days']; ok = all(lo - 0.15 <= slope('nam150', 'scandinavia|t2m|cpc', dd // 5) <= hi + 0.15 for dd, lo, hi in zip(d, q['coef_lo'], q['coef_hi']) if dd in (10, 15, 20, 25))
        chk({10, 15, 20, 25} <= set(d) and ok, f"its delay curve covers days 10-25 (found {d[0]}–{d[-1]}); coefficient at 15 days {q['coef'][d.index(15)]} against {slope('nam150', 'scandinavia|t2m|cpc', 3):.2f} measured on 500 invented winters")
    q = P.get(('nao_cpc', 'iberia')); chk(q is not None and q['delay_days'][0] == 0 and q['coef'][0] < 0 and int(np.argmax(q['skill_clim'])) == 0 and abs(q['coef'][0]) > 1.5 * abs(q['coef'][-1]), f"the fast NAO → Iberia link is found, strongest at delay 0 and fading: delays {q and q['delay_days']}, coefficients {q and q['coef']}")
    pr = {(p['index'], p['target'].split('|')[0]) for p in R['proposal']}; chk(('snow_oct_z', 'balcani') not in pr, 'a snow link that changes sign between the two halves is refused')
    S2 = synth(1, 'signal', snow_flip=False); R2 = run(S2, os.path.join(tmp, 'sig2'), nperm=1000, indices=IDX); chk(any(p['index'] == 'snow_oct_z' and p['target'].startswith('balcani') and 'gen' in p['months'] for p in R2['proposal']), 'the same snow link with one sign in both halves is accepted (January)')
    TRUE = {('nam150', 'scandinavia'), ('nam10', 'scandinavia'), ('ao_cpc', 'scandinavia'), ('nao_cpc', 'scandinavia'), ('hf100_40', 'scandinavia'), ('nao_cpc', 'iberia'), ('ao_cpc', 'iberia'), ('nam150', 'iberia'), ('nam10', 'iberia'), ('hf100_40', 'iberia')}
    fp = sorted(pr - TRUE); chk(len(fp) <= 1, f"pairs proposed with no link behind them: {fp} out of {R['family']['pairs']} pairs and {R['family']['tests']} tests")
    ch = {tuple(c['chain']): c for c in R['chains']}; c = ch[('hf100_40', 'nam150', 'ao_cpc')]; chk(abs(c['r_ac']) > 0.1 and abs(c['r_ac_given_b']) < abs(c['r_ac']) * 0.5, f"chain heat flux → NAM150 → AO: correlation {c['r_ac']}, without the middle link {c['r_ac_given_b']}")
    g = [x for x in R['overlap']['groups'] if 'ao_cpc' in x['members']][0]; chk('nam150' in g['members'] and 'pna_cpc' not in g['members'], f"overlap: AO grouped with {g['members']}, representative {g['representative']}; PNA apart")
    chk(max(R['overlap']['vif']) > 2 and R['overlap']['vif'][R['overlap']['names'].index('pna_cpc')] < 1.3, 'variance inflation: high for the overlapping indices, about 1 for an independent one')
    # --- the weight of the NAM
    w1 = nam_weight(S, 'scandinavia|t2m|cpc'); chk(w1['chosen'] == 'fisso', f"same link in every state: fixed weight chosen ({ {k: v['skill_clim'] for k, v in w1['models'].items()} })")
    w2 = nam_weight(synth(1, 'state'), 'scandinavia|t2m|cpc'); chk(w2['chosen'] == 'per stato' and w2['coef']['per stato'][1] > 2 * abs(w2['coef']['per stato'][0]), f"link strong only after a major warming: weight by state chosen, coefficients {w2['coef']['per stato']}")
    # --- composites
    cp = R['composites']['riscaldamenti maggiori']; j = cp['targets'].index('scandinavia|t2m|cpc'); k = cp['targets'].index('francia|t2m|cpc')
    chk(cp['n'] >= 10 and cp['mean'][4][j] < -0.3 and cp['p'][4][j] < 0.05 and min(row[k] for row in cp['p']) > 0.004, f"after {cp['n']} major warmings Scandinavia is colder 20 days later ({cp['mean'][4][j]}, p {cp['p'][4][j]}); France shows nothing")
    # --- what the models miss
    rng = np.random.default_rng(2); idx = rng.normal(0, 1, 24); obs = np.stack([0.8 * idx + rng.normal(0, 0.5, 24), rng.normal(0, 1, 24)], 1); hind = np.stack([0.8 * idx + rng.normal(0, 0.3, 24), rng.normal(0, 1, 24)], 1); m1 = miss(idx, obs, hind)
    hind2 = np.stack([0.1 * idx + rng.normal(0, 0.3, 24), rng.normal(0, 1, 24)], 1); m2 = miss(idx, obs, hind2)
    chk(m1[0]['p_missed'] > 0.05 and m2[0]['p_missed'] < 0.01 and m2[1]['p_missed'] > 0.05, f"models: a signal the model already has is not counted again (p {m1[0]['p_missed']}); one it lacks is found (r {m2[0]['r_missed']}, p {m2[0]['p_missed']})")
    # --- the final block is never read by run(): files written by idx_hist on invented years, the last winters poisoned
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import idx_hist as IH
    fo = os.path.join(tmp, 'files'); os.makedirs(fo); old = IH.OUT; IH.OUT = fo; global FINAL_FROM, MAIN_FROM; ff, mf = FINAL_FROM, MAIN_FROM; FINAL_FROM = 2008; MAIN_FROM = 1999
    for y in range(1998, 2010):
        Fd, days, u = IH.synth_year(y, np.random.default_rng(y), ssw=[(20, 35, -8.0)] if y in (2003, 2009) else None); np.savez_compressed(os.path.join(fo, f'ncep_{y}.npz'), **IH.reduce_year(Fd, days))
    IH.stage_derive(base=(1998, 2007)); IH.OUT = old; A = load(fo); B = load(fo, final=True)
    chk(A['win'] == list(range(1999, 2008)) and B['win'] == [2008, 2009], f"winters read by run: {A['win'][0]}–{A['win'][-1]}; kept for the final test: {B['win']}")
    w = A['win'].index(2003); e = A['ev']['major']; chk(len(e) == 1 and e[0]['w'] == w and A['D']['nam10'][w, e[0]['day'] + 3] < -2 and (dt.date(2002, 9, 28) + dt.timedelta(days=e[0]['day'])).isoformat() == '2003-01-21', 'files -> winter arrays: the warming of 21 January 2003 is in its winter, on its day')
    chk(A['X']['nam10'].shape == (9, NP_W) and A['Y']['scandinavia|t2m|ncep'].shape == (9, NP_W) and np.isfinite(A['Y']['scandinavia|t2m|ncep']).mean() > 0.95 and len(B['ev']['major']) == 1, 'shapes of the winter arrays; the event of 2009 is only in the final block')
    so = os.path.join(tmp, 'st'); os.makedirs(so); json.dump({'proposal': [{'index': 'nam10', 'target': 'scandinavia|t2m|ncep', 'months': 'nov-mar', 'delay_days': [10], 'coef': [0.0]}]}, open(os.path.join(so, 'idx_stats.json'), 'w'))
    final(fo, so); F = json.load(open(os.path.join(so, 'final.json'))); again = False
    try: final(fo, so)
    except SystemExit: again = True
    chk(F['winters'] == [2008, 2009] and len(F['results']) == 1 and F['results'][0]['skill_clim_final'] == 0.0 and again, 'the final test runs on the kept winters only, writes its file, and refuses to run a second time')
    MAIN_FROM = 2003; E2 = load(fo, early=True); MAIN_FROM = 1999; chk(E2['win'] == [1999, 2000, 2001, 2002], 'the early winters can be read apart')
    FINAL_FROM, MAIN_FROM = ff, mf; txt = open(os.path.join(tmp, 'doc.md'), encoding='utf-8').read(); chk('DATI INVENTATI' in txt and '## Proposta' in txt and 'nam150' in txt, f'the Italian document is written ({len(txt)} characters) and says where its numbers come from')
    shutil.rmtree(tmp); print(f"RESULT {sum(res)}/{len(res)} passed · seconds {__import__('time').time() - t0:.0f}"); return all(res)

if __name__ == '__main__':
    a = sys.argv[1:]; opt = lambda k, d: a[a.index(k) + 1] if k in a else d
    if not a or a[0] in ('-h', '--help'): print(__doc__)
    elif a[0] == '--test': sys.exit(0 if test() else 1)
    elif a[0] == 'run':
        o = opt('--out', os.path.join(OUT, 'stats')); R = run(load(OUT), o, doc=opt('--doc', os.path.join(o, 'indici-storia.md'))); log(json.dumps(R['family']))
    elif a[0] == 'final': final(OUT, opt('--out', os.path.join(OUT, 'stats')))
    else: raise SystemExit('comando sconosciuto: ' + a[0])

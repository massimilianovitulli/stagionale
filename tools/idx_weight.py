"""The single Arctic signal of the MV Model: one number made of NAO, AO, 10 hPa wind and 100 hPa NAM, with a weight for every place and lead.

  python tools/idx_weight.py fit   <idx_hist folder> pipeline/static/mv_artico.json     fit on winters 1980-2015, honest score inside them
  python tools/idx_weight.py final <idx_hist folder> pipeline/static/mv_artico.json     ONE look at the winters from 2016 on, recipe frozen
  python tools/idx_weight.py test

Weights: ridge at every point of a 2.5 degree grid, the shrinkage chosen on winters left out (where nothing is found the weight goes to zero), then smoothed
in space. Temperature in degC per unit of the signal; precipitation in % of the normal per unit. Starts from November to March."""
import os, sys, json
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import idx_stats as S, idx_multi as M
NAMES = ['nao_cpc', 'ao_cpc', 'u60_10', 'nam100']; WIN = [(15, (2, 3)), (27, (4, 5, 6)), (42, (7, 8, 9))]; LAT = np.arange(25, 72.51, 2.5); LON = np.arange(-25, 45.01, 2.5)
OLD = {'nao_cpc': 0.25, 'ao_cpc': 0.2, 'u60_10': 0.03, 'nam100': 0.25, 'qbo30': 0.01, 'nino34': -0.05, 'snow_z': -0.1}
def smooth(B, ok):
    """3x3 mean over the valid cells. B [k, cells]"""
    F = np.where(ok, B, 0).reshape(-1, len(LAT), len(LON)); O = np.broadcast_to(ok.reshape(-1, len(LAT), len(LON)), F.shape).astype(float); p = lambda a: np.pad(a, ((0, 0), (1, 1), (1, 1))); n = d = 0
    for i, wi in ((0, 1), (1, 2), (2, 1)):
        for j, wj in ((0, 1), (1, 2), (2, 1)): s = (slice(None), slice(i, i + len(LAT)), slice(j, j + len(LON))); n = n + wi * wj * p(F)[s]; d = d + wi * wj * p(O)[s]
    return np.where(ok, (n / np.maximum(d, 1e-9)).reshape(B.shape), 0.0)
def cells(d, folder):
    """temperature anomaly (NCEP, degC) and precipitation anomaly (CPC gauges averaged on the cells, % of the normal of the pentad) [W, P, cells]"""
    t = d['G']['eu_t2m']; T = np.load(os.path.join(folder, 'targets.npz')); la, lo = T['cp_lat'], T['cp_lon']; A = d['G']['cpc_pr'] if 'cpc_pr' in d['G'] else None; sc = json.loads(str(T['scale']))['pr']; W = len(d['win'])
    if A is None:
        raw = np.where(T['cpc_pr'] == -32768, np.nan, T['cpc_pr'].astype(np.float32) * sc); ix = {(int(y), int(p)): i for i, (y, p) in enumerate(zip(T['year'], T['pentad']))}; A = np.full((W, S.NP_W) + raw.shape[1:], np.nan, np.float32)
        for k, w in enumerate(d['win']):
            for p in range(S.NP_W):
                q = S.P0 + p; i = ix.get((w - 1, q) if q < 73 else (w, q - 73)); A[k, p] = raw[i] if i is not None else np.nan
    # normals by pentad from the yearly files (1991-2015: training years only)
    C = [np.load(os.path.join(folder, f'cpc_{y}.npz'))['pr'] for y in range(1991, 2016)]; C = np.nanmean([np.where(c == -32768, np.nan, c.astype(np.float32) * sc) for c in C], 0)
    from numpy.lib.stride_tricks import sliding_window_view as sw
    C = np.nanmean(sw(np.concatenate([C[-3:], C, C[:3]]), 7, 0), -1); C = np.stack([C[(S.P0 + p) % 73] for p in range(S.NP_W)])
    out = np.full((W, S.NP_W, len(LAT) * len(LON)), np.nan, np.float32); nor = np.full((S.NP_W, len(LAT) * len(LON)), np.nan, np.float32)
    for i, a in enumerate(LAT):
        for j, o in enumerate(LON):
            s = (slice(None), slice(None)) + (np.ix_(np.abs(la - a) <= 1.25, np.abs(lo - o) <= 1.25) if 0 else ()); mi, mj = np.abs(la - a) <= 1.3, np.abs(lo - o) <= 1.3
            if not (mi.any() and mj.any()): continue
            c = C[:, mi][:, :, mj]; x = A[:, :, mi][:, :, :, mj]
            if np.isfinite(c).mean() < .3: continue
            nor[:, i * len(LON) + j] = np.nanmean(c, (1, 2)); out[:, :, i * len(LON) + j] = np.nanmean(x, (2, 3))
    return t, out, nor
def norms(d, tr):
    """mean and spread of the four indices by calendar month on the training winters; weights of the common component"""
    mu, sd = {}, {}
    for n in NAMES:
        x = d['X'][n][tr]; mu[n] = {m: float(np.nanmean(x[:, S.PMON == m])) for m in M.MONTHS}; sd[n] = {m: float(np.nanstd(x[:, S.PMON == m])) for m in M.MONTHS}
    Z = np.stack([zed(d['X'][n], mu[n], sd[n]) for n in NAMES], 2); p = np.isin(S.PMON, M.MONTHS); z = np.nan_to_num(Z[tr][:, p]).reshape(-1, 4); w, V = np.linalg.eigh(z.T @ z); v = V[:, -1] * np.sign(V[-1, -1]); s = z @ v; v = v / s.std()
    return mu, sd, v, float(w[-1] / w.sum())
def zed(x, mu, sd): return np.stack([(x[:, p] - mu[int(S.PMON[p])]) / sd[int(S.PMON[p])] if int(S.PMON[p]) in mu else np.full(len(x), np.nan) for p in range(S.NP_W)], 1)
def signal(d, mu, sd, v): return np.nan_to_num(np.stack([zed(d['X'][n], mu[n], sd[n]) for n in NAMES], 2)) @ v
def recipe(d, T, tr):
    """everything learned on the winters `tr`: signal definition and weights by window"""
    mu, sd, v, share = norms(d, tr); s = signal(d, mu, sd, v); B = []
    for _, lags in WIN:
        p = np.where(np.isin(S.PMON, M.MONTHS) & (np.arange(S.NP_W) + max(lags) < S.NP_W))[0]; y = np.nanmean([T[:, p + L] for L in lags], 0)[tr]; m = np.nanmean(y, 0); ok = np.isfinite(y).mean((0, 1)) > .6; y = np.nan_to_num(y - m); sc = np.maximum(y.std((0, 1)), 1e-9)
        B.append(smooth(M.fit(s[tr][:, p][..., None], y / sc) * sc, ok)[0])
    return {'mu': mu, 'sd': sd, 'v': v, 'share': share, 'B': np.array(B)}
def errors(d, T, R, base, tr, old=False):
    """squared error per winter and cell, by window: climatology (training mean), the signal, and the weights used until today"""
    s = signal(d, R['mu'], R['sd'], R['v']); out = []
    for k, (day, lags) in enumerate(WIN):
        p = np.where(np.isin(S.PMON, M.MONTHS) & (np.arange(S.NP_W) + max(lags) < S.NP_W))[0]; Y = np.nanmean([T[:, p + L] for L in lags], 0); m = np.nanmean(np.nanmean([base[:, p + L] for L in lags], 0)[tr], 0); Y = Y - m; f = s[:, p][..., None] * R['B'][k]; e = [np.nanmean(Y ** 2, 1), np.nanmean((Y - f) ** 2, 1)]
        if old:
            q = 0
            for n, c in OLD.items():
                a = d['X'][n][:, p]; ref = old['ref'][n][p] if n in ('u60_10', 'nam100', 'snow_z') else 4.0 if n == 'qbo30' else 0.0; q = q + c * np.nan_to_num(a - ref)
            g = np.clip((day - 10) / 20, 0, 1) * np.clip((np.repeat(LAT, len(LON)) - 35) / 25, .3, 1); e.append(np.nanmean((Y - q[..., None] * g) ** 2, 1))
        out.append(e)
    return out
def table(E, W0=None):
    """skill by area and window, with the share of resampled winters in which it stays above zero"""
    la, lo = np.repeat(LAT, len(LON)), np.tile(LON, len(LAT)); A = {'Europa': (35, 70, -10, 40), **{k: b for k, b in M.REG.items()}}; rng = np.random.default_rng(0); out = {}
    for k, (day, _) in enumerate(WIN):
        for a, b in A.items():
            pad = 1.25 if a != 'Europa' else 0; c = (la >= b[0] - pad) & (la <= b[1] + pad) & (lo >= b[2] - pad) & (lo <= b[3] + pad); w = np.cos(np.radians(la[c])); x = [np.nansum(np.where(np.isfinite(E[k][0][:, c]), e[:, c], 0) * w, 1) for e in E[k]]; i = rng.integers(0, len(x[0]), (2000, len(x[0]))); r = {}
            for n, e in zip(('nuovo', 'oggi'), x[1:]): r[n] = round(float(1 - e.sum() / x[0].sum()), 3); r[n + '_sicuro'] = round(float((e[i].sum(1) < x[0][i].sum(1)).mean()), 2)
            if len(x) > 2: r['nuovo_meglio_di_oggi'] = round(float((x[1][i].sum(1) < x[2][i].sum(1)).mean()), 2)
            out[f'{day}|{a}'] = r
    return out
def run_fit(folder, out):
    d = S.load(folder); t, pr, nor = cells(d, folder); W = len(d['win']); al = np.ones(W, bool); res = {}; pc = pr / np.maximum(nor, 0.3) * 100; ref = {n: np.nanmean(d['X'][n], 0) for n in OLD}
    for n, T in (('t', t), ('p', pc)):
        E = [[[], [], []] if n == 't' else [[], []] for _ in WIN]
        for w in range(W):
            tr = np.arange(W) != w; R = recipe(d, T, tr); one = {**d, 'X': {k: v[w:w + 1] for k, v in d['X'].items()}, 'win': d['win'][w:w + 1]}
            for k, e in enumerate(errors(one, T[w:w + 1], R, T, tr, {'ref': ref} if n == 't' else False)):
                for q, x in enumerate(e): E[k][q].append(x[0])
        res[n] = table([[np.array(x) for x in e] for e in E])
    Rt, Rp = recipe(d, t, al), recipe(d, pc, al)
    json.dump({'winters': [int(d['win'][0]), int(d['win'][-1])], 'names': NAMES, 'mu': Rt['mu'], 'sd': Rt['sd'], 'v': np.round(Rt['v'], 4).tolist(), 'share': round(Rt['share'], 2), 'days': [w[0] for w in WIN], 'lat': LAT.tolist(), 'lon': LON.tolist(),
               't': np.round(Rt['B'], 3).tolist(), 'p': np.round(Rp['B'], 2).tolist(), 'inside': res}, open(out, 'w'), separators=(',', ':')); return res
def run_final(folder, f):
    J = json.load(open(f))
    if 'final' in J: raise SystemExit('la prova finale è già stata fatta')
    d, h = S.load(folder, final=True), S.load(folder); fix = lambda D: {int(k): v for k, v in D.items()}; R = {'mu': {n: fix(J['mu'][n]) for n in NAMES}, 'sd': {n: fix(J['sd'][n]) for n in NAMES}, 'v': np.array(J['v'])}; res = {}; ref = {n: np.nanmean(h['X'][n], 0) for n in OLD}
    (t, pr, nor), (t0, p0, _) = cells(d, folder), cells(h, folder); al = np.ones(len(h['win']), bool)
    for n, T, B in (('t', t, t0), ('p', pr / np.maximum(nor, .3) * 100, p0 / np.maximum(nor, .3) * 100)): R['B'] = np.array(J[n]); res[n] = table(errors(d, T, R, B, al, {'ref': ref} if n == 't' else False))
    J['final'] = {'winters': [int(x) for x in d['win']], 'skill': res}; json.dump(J, open(f, 'w'), separators=(',', ':')); return res
def show(res):
    for n, r in res.items():
        print('==', {'t': 'temperatura', 'p': 'pioggia'}[n])
        for k, v in r.items(): print(f'{k:22s}', v)
if __name__ == '__main__':
    import warnings; warnings.simplefilter('ignore'); a = sys.argv[1:]
    if a[0] == 'fit': show(run_fit(a[1], a[2]))
    elif a[0] == 'final': show(run_final(a[1], a[2]))

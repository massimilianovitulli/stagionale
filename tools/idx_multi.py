"""Second part of the historical study: all the signals together, without counting the same one twice.

  python tools/idx_multi.py <folder of idx_hist> <out.json>      python tools/idx_multi.py test

For every area and lead window it compares, always on winters NOT used to find the weights (one winter out at a time; the strength of the
shrinkage is chosen inside the other winters):
  pers      what the area is doing now, damped
  oggi      the fixed weights the MV Model uses today, the same everywhere, on NAO + AO + vortex + NAM + QBO + El Nino + snow (temperature only)
  unico     ONE stratosphere-Arctic signal (first component of the eight look-alikes), weight by area
  gruppi    that one signal + the other families, weight by area
  tutti     every signal by itself (no grouping), weight by area
  gruppi+p  gruppi + what the area is doing now
The winters from 2016 on are never read here (idx_stats.load). Nothing here enters the forecast."""
import os, sys, json
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import idx_stats as S
from idx_hist import REG
WIN = {'10-20 giorni': (2, 3), '20-35 giorni': (4, 5, 6), '35-50 giorni': (7, 8, 9)}
ARCTIC = ['nao_cpc', 'ao_cpc', 'pol_z500', 'nam10', 'nam50', 'nam100', 'nam150', 'u60_10_z']      # one signal seen eight times
LAMS = [30, 100, 300, 1000, 3000, 10000, 100000]
MONTHS = (11, 12, 1, 2, 3)
# new signals read from the maps: (variable, lat0, lat1, lon0, lon1, pentads averaged up to now). Sea and ice through the air temperature above them
MAPS = {'blocco_groenlandia': ('z500', 60, 80, 280, 340, 1), 'blocco_scandinavia': ('z500', 55, 70, 10, 40, 1), 'blocco_urali': ('z500', 50, 70, 40, 80, 1), 'dorsale_atlantica': ('z500', 45, 60, 325, 350, 1),
        'saccatura_mediterraneo': ('z500', 35, 45, 5, 25, 1), 'alta_siberia': ('slp', 40, 60, 80, 120, 2), 'freddo_siberia': ('t2m', 50, 65, 60, 120, 6), 'barents_kara': ('t2m', 70, 80, 30, 70, 6),
        'atlantico_subpolare': ('t2m', 50, 60, 310, 335, 6), 'atlantico_medio': ('t2m', 35, 45, 290, 320, 6), 'atlantico_tropicale': ('t2m', 20, 25, 300, 340, 6), 'mediterraneo': ('t2m', 35, 40, 15, 25, 6),
        'pacifico_nord': ('t2m', 35, 45, 160, 200, 6), 'pacifico_est': ('t2m', 30, 55, 225, 240, 6), 'aleutine': ('slp', 40, 60, 160, 220, 2)}
FAM = {'oceani lenti': ['nino34', 'qbo30', 'qbo50', 'solar', 'qbo_sole'], 'MJO': ['mjo_c', 'mjo_s'], 'neve': ['snow_z', 'snow_oct_z', 'snow_adv28'], 'onde verso la stratosfera': ['hf100_40', 'hf100_w1_40', 'hf100_w2_40'],
       'schemi di pressione': ['pna_cpc', 'ea_z500', 'scand_z500', 'eawr_z500'], 'blocchi': ['blocco_groenlandia', 'blocco_scandinavia', 'blocco_urali', 'dorsale_atlantica', 'saccatura_mediterraneo', 'alta_siberia', 'aleutine'],
       'mare e ghiaccio': ['barents_kara', 'atlantico_subpolare', 'atlantico_medio', 'atlantico_tropicale', 'mediterraneo', 'pacifico_nord', 'pacifico_est'], 'getto': ['getto_forza', 'getto_lat'], 'freddo in Siberia': ['freddo_siberia'], 'minimi': ['c_genova_v_z', 'c_ionio_v_z', 'c_islanda_v_z', 'c_islanda_lat_z', 'c_azzorre_v_z', 'c_azzorre_lat_z']}

def trail(x, n):
    """mean of the last n pentads (this one included)"""
    if n == 1: return x
    c = np.stack([np.concatenate([np.full((len(x), k), np.nan), x[:, :x.shape[1] - k]], 1) for k in range(n)]); ok = np.isfinite(c); return np.where(ok.any(0), np.where(ok, c, 0).sum(0) / np.maximum(ok.sum(0), 1), np.nan)
def signals(d, lat, lon):
    X = dict(d['X']); W = len(d['win'])
    def box(v, a0, a1, o0, o1):
        A = d['G']['nh_' + v].reshape(W, S.NP_W, len(lat), len(lon)); w = (np.cos(np.radians(lat))[:, None] * np.ones(len(lon))) * ((lat >= a0) & (lat <= a1))[:, None] * ((lon >= o0) & (lon <= o1))[None]
        ok = np.isfinite(A); s = (ok * w).sum((2, 3)); return np.where(s > 0, (np.where(ok, A, 0) * w).sum((2, 3)) / np.maximum(s, 1e-9), np.nan)
    if 'nh_z500' in d['G']:
        for n, (v, a0, a1, o0, o1, k) in MAPS.items(): X[n] = trail(box(v, a0, a1, o0, o1), k)
        z = lambda a0, a1: box('z500', a0, a1, 290, 359.9)
        X['getto_forza'] = z(30, 40) - z(55, 65); X['getto_lat'] = z(40, 50) - 0.5 * (z(25, 35) + z(60, 70))       # high in the middle of the Atlantic = jet pushed north
    if 'mjo_phase' in X:       # phase and amplitude -> two components, read day by day (the mean of a phase number means nothing)
        ph, am = d['D']['mjo_phase'], d['D']['mjo_amp']; an = (ph - 0.5) * np.pi / 4
        for n, f in (('mjo_c', np.cos), ('mjo_s', np.sin)): a = np.where(np.isfinite(ph), np.minimum(am, 4) * f(an), np.nan).reshape(W, S.NP_W, 5); ok = np.isfinite(a); X[n] = np.where(ok.any(2), np.where(ok, a, 0).sum(2) / np.maximum(ok.sum(2), 1), np.nan)
    if 'solar' in X and 'qbo50' in X: st = lambda a: (a - np.nanmean(a)) / np.nanstd(a); X['qbo_sole'] = st(X['solar']) * st(X['qbo50'])
    return X

def prep(A, tr):
    """departure from the mean of each pentad over the training winters, divided by their spread; missing = 0. A [W, m, k]"""
    with np.errstate(all='ignore'):
        import warnings
        with warnings.catch_warnings(): warnings.simplefilter('ignore'); mu = np.nanmean(A[tr], 0); B = A - mu; sd = np.nanstd(B[tr], (0, 1))
    return np.where(np.isfinite(B), B, 0) / np.maximum(np.where(np.isfinite(sd), sd, 1), 1e-9), sd
def ridge(X, Y, lam): k = X.shape[-1]; x = X.reshape(-1, k); return np.linalg.solve(x.T @ x + lam * np.eye(k), x.T @ Y.reshape(len(x), -1))
def pick(X, Y, blocks=6):
    """the shrinkage that errs least on blocks of winters left out, one value for each target. Its last value is nearly 'say nothing'"""
    W = len(X); E = np.zeros((len(LAMS), Y.shape[-1])); b = np.arange(W) % blocks
    for g in range(blocks):
        tr = b != g; k = X.shape[-1]; x = X[tr].reshape(-1, k); C = x.T @ x; D = x.T @ Y[tr].reshape(len(x), -1)
        for i, l in enumerate(LAMS): E[i] += ((Y[~tr] - X[~tr] @ np.linalg.solve(C + l * np.eye(k), D)) ** 2).sum((0, 1))
    return E.argmin(0)
def fit(X, Y):
    i = pick(X, Y); B = np.zeros((X.shape[-1], Y.shape[-1]))
    for l in set(i.tolist()): B[:, i == l] = ridge(X, Y[..., i == l], LAMS[l])
    return B
def one(X, tr, names):
    """first component of the look-alikes on the training winters, sign as the NAM"""
    x = X[tr].reshape(-1, X.shape[-1]); w, V = np.linalg.eigh(x.T @ x); v = V[:, -1]; v = v * np.sign(v[names.index('nam100')] if 'nam100' in names else v.sum()); s = X @ v; return (s / max(s[tr].std(), 1e-9))[..., None], float(w[-1] / w.sum())

TODAY = {'nao_cpc': 0.25, 'ao_cpc': 0.2, 'u60_10_a': 0.03, 'nam100': 0.25, 'qbo30': 0.01, 'nino34': -0.05, 'snow_z': -0.1}       # pipeline/mv.py, PRED
def analyse(d, X, label='dati reali', nboot=1000):
    W = len(d['win']); fam = {k: [n for n in v if n in X and np.isfinite(X[n]).mean() > 0.5] for k, v in FAM.items()}; fam = {k: v for k, v in fam.items() if v}; A = [n for n in ARCTIC if n in X]; rest = [n for v in fam.values() for n in v]
    tg = sorted(t for t in d['Y'] if (t.split('|')[1] in ('t2m', 'pr') and t.endswith('|cpc')) or (t.split('|')[1] in ('slp', 'z500') and t.startswith('italia'))); R = {'label': label, 'winters': [int(d['win'][0]), int(d['win'][-1])], 'arctic': A, 'families': fam, 'targets': tg, 'win': {}}
    Y0 = np.stack([d['Y'][t] for t in tg], 2)
    for wn, lags in WIN.items():
        L1 = max(lags); p = np.where(np.isin(S.PMON, MONTHS) & (np.arange(S.NP_W) + L1 < S.NP_W))[0]; Y = np.mean([Y0[:, p + L] for L in lags], 0); own = np.nanmean([Y0[:, p - k] for k in (0, 1)], 0)
        XA, XR = np.stack([X[n][:, p] for n in A], 2), np.stack([X[n][:, p] for n in rest], 2); mods = ['oggi', 'unico', 'gruppi', 'tutti', 'pers', 'gruppi+p'] + ['solo ' + k for k in fam]
        e0 = np.zeros((W, len(tg))); E = {m: np.full((W, len(tg)), np.nan) for m in mods}; co = {m: [] for m in ('unico', 'gruppi')}; share = []
        for w in range(W):
            tr = np.arange(W) != w; y, _ = prep(Y, tr); sdy = np.nanstd((Y - np.nanmean(Y[tr], 0))[tr], (0, 1)); xa, _ = prep(XA, tr); xr, _ = prep(XR, tr); u, sh = one(xa, tr, A); share.append(sh); pr, _ = prep(own, tr); e0[w] = (y[w] ** 2).mean(0); er = lambda q: ((y[w] - q) ** 2).mean(0)
            for m, x in (('unico', u), ('gruppi', np.concatenate([u, xr], 2)), ('tutti', np.concatenate([xa, xr], 2))):
                B = fit(x[tr], y[tr]); E[m][w] = er(x[w] @ B)
                if m in co: co[m].append(B)
            for k, v in fam.items(): x = xr[..., [rest.index(n) for n in v]]; E['solo ' + k][w] = er(x[w] @ fit(x[tr], y[tr]))
            for j in range(len(tg)):
                b = float((pr[tr][..., j] * y[tr][..., j]).mean()); E['pers'][w, j] = ((y[w][:, j] - b * pr[w][:, j]) ** 2).mean(); x = np.concatenate([u, xr, pr[..., j:j + 1]], 2); E['gruppi+p'][w, j] = ((y[w][:, j] - (x[w] @ fit(x[tr], y[tr][..., j:j + 1]))[:, 0]) ** 2).mean()
            q = np.zeros(len(p))
            for n, c in TODAY.items():
                a = X['u60_10'] if n == 'u60_10_a' else X.get(n)
                if a is None: continue
                a = a[:, p]; ref = np.nanmean(a[tr], 0) if n in ('u60_10_a', 'snow_z', 'nam100', 'qbo30') else 0; q = q + c * np.nan_to_num(a[w] - ref)
            g = np.clip((np.mean(lags) * 5 - 10) / 20, 0, 1)
            for j, t in enumerate(tg):
                if '|t2m|' in t: b = REG[t.split('|')[0]]; E['oggi'][w, j] = ((y[w][:, j] - g * float(np.clip(((b[0] + b[1]) / 2 - 35) / 25, 0.3, 1)) * q / sdy[j]) ** 2).mean()     # lead_gain x lat_gain, as in mv.py
        rng = np.random.default_rng(0); bi = rng.integers(0, W, (nboot, W)); out = {}
        for m in mods:
            sk = 1 - E[m].sum(0) / e0.sum(0); bs = 1 - E[m][bi].sum(1) / e0[bi].sum(1); out[m] = {'skill': np.round(sk, 3).tolist(), 'lo': np.round(np.percentile(bs, 5, 0), 3).tolist(), 'hi': np.round(np.percentile(bs, 95, 0), 3).tolist(), 'wins': np.round((bs > 0).mean(0), 3).tolist()}
        nm = ['segnale artico'] + rest; cf = {t: sorted([[nm[i], round(float(np.mean([B[i, j] for B in co['gruppi']])), 3)] for i in range(len(nm))], key=lambda q: -abs(q[1]))[:6] for j, t in enumerate(tg)}
        R['win'][wn] = {'skill': out, 'weights': cf, 'unico': {t: round(float(np.mean([B[0, j] for B in co['unico']])), 3) for j, t in enumerate(tg)}, 'share': round(float(np.mean(share)), 2)}; S.log(wn, 'fatto')
    return R

def test():
    ok = [0, 0]
    def chk(c, n): ok[0] += bool(c); ok[1] += 1; print('ok ' if c else 'NO ', n)
    rng = np.random.default_rng(3); W, P = 36, S.NP_W
    def ar(n, r): a = np.zeros((n, P)); a[:, 0] = rng.normal(size=n); [a.__setitem__((slice(None), i), r * a[:, i - 1] + np.sqrt(1 - r * r) * rng.normal(size=n)) for i in range(1, P)]; return a
    core = ar(W, .85); X = {n: core + .3 * rng.normal(size=(W, P)) for n in ARCTIC}; X.update(snow_z=ar(W, .95), pna_cpc=ar(W, .5), nino34=np.repeat(rng.normal(size=(W, 1)), P, 1), u60_10=30 + 10 * core)
    lagd = np.roll(core, 4, 1); lagd[:, :4] = 0; Y = {'scandinavia|t2m|cpc': .6 * lagd + ar(W, .3) * .8, 'italia_sud|t2m|cpc': ar(W, .4), 'italia_sud|pr|cpc': .5 * np.roll(X['snow_z'], 4, 1) + .9 * ar(W, .2)}
    d = {'win': list(range(1980, 1980 + W)), 'D': {}, 'X': X, 'Y': Y, 'G': {}, 'ev': {}}; R = analyse(d, signals(d, np.zeros(0), np.zeros(0)), 'finti', 200); q = R['win']['20-35 giorni']; s = lambda m, t: q['skill'][m]['skill'][R['targets'].index(t)]
    chk(s('unico', 'scandinavia|t2m|cpc') > .05, 'planted signal found'); chk(s('unico', 'italia_sud|t2m|cpc') < .02 and s('gruppi', 'italia_sud|t2m|cpc') < .02, 'nothing where there is nothing'); chk(s('gruppi', 'italia_sud|t2m|cpc') > -.05, 'and little harm: the shrinkage says nothing')
    chk(s('gruppi', 'italia_sud|pr|cpc') > .05 and q['weights']['italia_sud|pr|cpc'][0][0] == 'snow_z', 'snow found by its name'); chk(q['share'] > .8, 'eight look-alikes are one signal'); chk(s('unico', 'scandinavia|t2m|cpc') >= s('oggi', 'scandinavia|t2m|cpc'), 'weight by area at least as good as the fixed one')
    chk(np.allclose(trail(np.array([[1., 2, 3, 4]]), 2), [[1, 1.5, 2.5, 3.5]]), 'trailing mean'); print(ok[0], 'su', ok[1]); return ok[0] == ok[1]
if __name__ == '__main__':
    if sys.argv[1:] == ['test']: sys.exit(0 if test() else 1)
    f, o = sys.argv[1:3]; d = S.load(f); T = np.load(os.path.join(f, 'targets.npz')); R = analyse(d, signals(d, T['nh_lat'], T['nh_lon'])); json.dump(R, open(o, 'w'), ensure_ascii=False)

"""How much each ensemble counts in the MV consensus at every range (NOAA GEFS, ECMWF ENS, ECMWF AIFS ENS), learnt from their own errors.
Once a week: the archive of the runs (releases archivio-YYYYMM, tools/synop_mv.py archive_step) is read, the mean 500 hPa height of each ensemble is compared with what happened over Europe and the
Mediterranean (the +24 h forecast of the run of the day before the date, mean of the three: at 5-10 days its error is a small part), and the weights that would have given the smallest error are found.
With few days the answer is chance: the weights are held near one third each, and set free little by little (N0 = 25 independent days). Nothing is used before MIN days.
   python tools/sysw.py DIR_WITH_RUNS data/sysw.json        python tools/sysw.py test"""
import sys, os, glob, json, datetime as dt
import numpy as np
SYS = ('gefs', 'ens', 'aifs'); LEAD = (72, 96, 120, 144, 168, 192, 216, 240); N0, MIN = 25.0, 20
def solve(C, n):
    """weights >= 0, sum 1, smallest w'Cw plus a pull to one third that fades with the number of independent days"""
    g = np.arange(0, 1.0001, .02); best = (1e99, None); k = np.trace(C) / 3 * N0 / max(n, 1e-6)
    for a in g:
        for b in g[g <= 1 - a + 1e-9]:
            w = np.array([a, b, 1 - a - b]); v = w @ C @ w + k * ((w - 1 / 3) ** 2).sum()
            if v < best[0] - 1e-12: best = (v, w)
    return best[1]
def read(d, f):
    try: z = np.load(os.path.join(d, f'f{f:03d}.npz'))
    except Exception: return None
    if any('z500_%s_mean' % s not in z.files for s in SYS): return None
    A = np.stack([z['z500_%s_mean' % s] for s in SYS]).astype(np.float32); A[A == -32768] = np.nan; la, lo = z['lat1'], z['lon1']; q = (la >= 34) & (la <= 66), (lo >= -12) & (lo <= 40); return A[:, q[0]][:, :, q[1]] / 10, la[q[0]]
def learn(root):
    D = {dt.datetime.strptime(os.path.basename(p), '%Y%m%d%H'): p for p in glob.glob(os.path.join(root, '20????????')) if os.path.isdir(p)}; o = {}
    truth = lambda t: (lambda r: r and r[0].mean(0))(read(D[t - dt.timedelta(days=1)], 24)) if t - dt.timedelta(days=1) in D else None
    for f in LEAD:
        S, days = [], []
        for t, p in sorted(D.items()):
            v = t + dt.timedelta(hours=f); r = read(p, f); T = truth(v) if r else None
            if T is None: continue
            E = r[0] - T; cw = np.cos(np.radians(r[1]))[:, None] * np.isfinite(E).all(0); cw = cw / cw.sum(); E = np.nan_to_num(E); S.append(np.einsum('iyx,jyx,yx->ij', E, E, cw)); days.append(t)
        if not S: continue
        C = np.mean(S, 0); n = len(S) / max(1, f / 72)      # neighbouring days are alike, the more so the longer the range
        w = solve(C, n); e = lambda x: float(np.sqrt(x @ C @ x)); o[f] = {'n': len(S), 'w': {s: round(float(x), 2) for s, x in zip(SYS, w)}, 'rmse': {s: round(float(np.sqrt(C[i, i])) * 10, 1) for i, s in enumerate(SYS)}, 'eq': round(e(np.full(3, 1 / 3)) * 10, 1), 'mix': round(e(w) * 10, 1), 'use': len(S) >= MIN}
    return {'made': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%MZ'), 'runs': len(D), 'lead': o}
def weights(path, f):
    """for the consensus: the weights of the three at f hours, one third each until there is enough evidence (and before +72 h)"""
    eq = {s: 1 / 3 for s in SYS}
    try: L = {int(k): v for k, v in json.load(open(path))['lead'].items() if v.get('use')}
    except Exception: return eq
    if not L or f < 72: return eq
    K = sorted(L); a = max([k for k in K if k <= f] or [K[0]]); b = min([k for k in K if k >= f] or [K[-1]]); u = 0 if a == b else (f - a) / (b - a); return {s: (1 - u) * L[a]['w'][s] + u * L[b]['w'][s] for s in SYS}
def test():
    ok = []; c = lambda t, x: (ok.append(bool(x)), print('ok ' if x else 'NO ', t))
    C = np.diag([4., 1., 1.]); w = solve(C, 1e6); c(f'much evidence: the best share {w}', abs(w[0] - 1 / 9) < .03); w = solve(C, 1); c(f'one day: almost equal {w}', abs(w - 1 / 3).max() < .04)
    import tempfile; R = tempfile.mkdtemp(); rng = np.random.default_rng(0); la, lo = np.arange(20, 73.), np.arange(-80, 46.); t0 = dt.datetime(2026, 1, 1); q = lambda x: np.round(x * 10).astype(np.int16)
    for i in range(60):
        d = os.path.join(R, (t0 + dt.timedelta(days=i)).strftime('%Y%m%d%H')); os.makedirs(d); g = lambda s: 550 + rng.normal(0, s) + rng.normal(0, s, (53, 126))
        for f in (24, 72, 240): np.savez(os.path.join(d, f'f{f:03d}.npz'), lat1=la, lon1=lo, z500_gefs_mean=q(g(.1 if f < 50 else 9)), z500_ens_mean=q(g(.1 if f < 50 else 4)), z500_aifs_mean=q(g(.1 if f < 50 else 4)))
    J = learn(R); L = J['lead'][72]; c(f'the worse system counts less {L}', L['w']['gefs'] < .25 and L['use'] and L['mix'] < L['eq'])
    p = os.path.join(R, 's.json'); json.dump(J, open(p, 'w')); w = weights(p, 150); c(f'between two ranges {w}', abs(sum(w.values()) - 1) < 1e-6 and w['gefs'] < .3); c('no file, or a short range: one third', weights('/none', 200)['ens'] == 1 / 3 == weights(p, 24)['ens']); print(sum(ok), 'su', len(ok)); return all(ok)
if __name__ == '__main__':
    if sys.argv[1:] == ['test']: sys.exit(0 if test() else 1)
    J = learn(sys.argv[1]); json.dump(J, open(sys.argv[2], 'w'), indent=1); print(json.dumps(J['lead'], indent=1))

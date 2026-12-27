"""Paired verification of the method behind the MV Model on the past forecasts (tools/hindcast.py, tools/hind_msl.py): the same dates for everybody.

  python tools/hind_pair.py <dir with the npz files> <out.json>

ec    ECMWF, single run            mix   mean of the systems available (IFS, AIFS, GEFS; at least two), each one without its systematic error learned on the OTHER months
ens   mean of the ECMWF ensemble   ensc  the same without its systematic error, learned the same way
Daily means (12 and 24 UTC) against the ECMWF analysis: t2m, t850 (°C), msl (hPa); areas it, eu, eatl. RMSE per run, averaged; 90 % interval by drawing months again."""
import sys, os, glob, json, datetime as dt
import numpy as np
D, OUT = sys.argv[1], sys.argv[2]; LAT = np.arange(25, 72.001, 1.); LON = np.arange(-40, 45.001, 1.); W = np.cos(np.radians(LAT))[:, None] * np.ones((1, len(LON)))
bx = lambda a, b, c, d: (LON[None] >= a) & (LON[None] <= b) & (LAT[:, None] >= c) & (LAT[:, None] <= d); AREA = {'it': bx(5, 20, 36, 48), 'eu': bx(-10, 30, 35, 62), 'eatl': bx(-40, 45, 25, 72)}; V = ['t2m', 't850', 'msl']; SRC = ['ifs', 'aifs', 'gefs', 'ens']; LD = (1, 3, 5, 7, 10)
ld = lambda p: {os.path.basename(f)[-10:-4]: np.load(f) for f in sorted(glob.glob(f'{D}/{p}_2*.npz')) if os.path.getsize(f)}
T = {}
for k, z in ld('ana').items():
    for i, d in enumerate(z['days']):
        for h in (0, 1): T.setdefault(dt.datetime.fromisoformat(str(d)) + dt.timedelta(hours=12 * h), {}).update(t2m=z['a'][i, h, 3].astype(np.float32), t850=z['a'][i, h, 2].astype(np.float32))
for k, z in ld('msl_ana').items():
    for i, d in enumerate(z['days']):
        for h in (0, 1): T.setdefault(dt.datetime.fromisoformat(str(d)) + dt.timedelta(hours=12 * h), {}).update(msl=z['a'][i, h].astype(np.float32))
FC = {}   # (source, var, init, lead) -> daily mean
def put(s, v, z, get):
    S = [int(x) for x in z['steps']]
    for i, d in enumerate(z['inits']):
        for L in LD:
            if 24 * L in S and 24 * L - 12 in S:
                f = (get(i, S.index(24 * L)).astype(np.float32) + get(i, S.index(24 * L - 12)).astype(np.float32)) / 2
                if np.isfinite(f).mean() > .95: FC[(s, v, str(d), L)] = f
for s in ('ifs', 'aifs', 'gefs'):
    for z in ld(s).values(): F = z['f']; put(s, 't2m', z, lambda i, j: F[i, j, 3]); put(s, 't850', z, lambda i, j: F[i, j, 2])
    for z in ld('msl_' + s).values(): F = z['f']; put(s, 'msl', z, lambda i, j: F[i, j, 0])
for z in ld('msl_ens').values(): F = z['f']; put('ens', 'msl', z, lambda i, j: F[i, j, 0]); put('ens', 't850', z, lambda i, j: F[i, j, 1])
def truth(v, d, L):
    t = dt.datetime.fromisoformat(d); a, b = (T.get(t + dt.timedelta(hours=h), {}).get(v) for h in (24 * L - 12, 24 * L))
    return None if a is None or b is None or not (np.isfinite(a).mean() > .95 and np.isfinite(b).mean() > .95) else (a + b) / 2
def rm(e, m): w = W[m]; q = e[m]; ok = np.isfinite(q); return float(np.sqrt((w[ok] * q[ok] ** 2).sum() / w[ok].sum()))
rng = np.random.default_rng(1); R = {}
for v in V:
    for L in LD:
        ds = sorted({k[2] for k in FC if k[1] == v and k[3] == L}); O = {d: truth(v, d, L) for d in ds}; ds = [d for d in ds if O[d] is not None]; E = {s: {d: FC[(s, v, d, L)] - O[d] for d in ds if (s, v, d, L) in FC} for s in SRC}; C = {}
        # the systematic error for the season: the other months within 45 days of the calendar, else all the others
        for s in SRC:
            M = {}
            for d, e in E[s].items(): q = M.setdefault(d[:7], [0, 0]); q[0] = q[0] + np.nan_to_num(e); q[1] += 1
            tot = [sum(q[0] for q in M.values()), sum(q[1] for q in M.values())] if M else None; C[s] = {d: e - (tot[0] - M[d[:7]][0]) / max(1, tot[1] - M[d[:7]][1]) for d, e in E[s].items()} if M else {}
        for need, tag in ((['ifs'], 'a'), (['ifs', 'ens'], 'b')):
            G = [d for d in ds if all(d in E[s] for s in need) and sum(d in C[s] for s in ('ifs', 'aifs', 'gefs')) >= 2]
            if len(G) < 20: continue
            for a, m in AREA.items():
                X = {'ec': [rm(E['ifs'][d], m) for d in G], 'mix': [rm(np.mean([C[s][d] for s in ('ifs', 'aifs', 'gefs') if d in C[s]], 0), m) for d in G]}
                if tag == 'b': X['ens'] = [rm(E['ens'][d], m) for d in G]; X['ensc'] = [rm(C['ens'][d], m) for d in G]
                mo = np.array([d[:7] for d in G]); U = sorted(set(mo)); o = {'n': len(G), 'months': len(U), **{k: round(float(np.mean(x)), 3) for k, x in X.items()}}
                for ref in ('ec', 'ens', 'ensc'):
                    if ref not in X: continue
                    d_ = {u: (np.array(X['mix'])[mo == u].sum(), np.array(X[ref])[mo == u].sum()) for u in U}; B = []
                    for _ in range(1000): c = rng.choice(len(U), len(U)); s_ = np.sum([d_[U[i]] for i in c], 0); B.append(100 * (s_[0] / s_[1] - 1))
                    o['vs_' + ref] = [round(100 * (np.mean(X['mix']) / np.mean(X[ref]) - 1), 1), round(float(np.percentile(B, 5)), 1), round(float(np.percentile(B, 95)), 1)]
                R[f'{v}|{a}|{L}|{tag}'] = o
json.dump(R, open(OUT, 'w'), indent=0)
for k, o in R.items(): print(k, o)

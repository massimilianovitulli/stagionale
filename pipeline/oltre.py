"""After the 15th day, only as probabilities (free section, apart from the MV Model): weeks 3-5 from the members of EC46 already downloaded for the daily build, no call more.
For each week: how many members have each weather regime (classes of pipeline/static/regimi.npz, read at the 28 points of the members) beside how often it is there in that month,
and the probability of a week warmer / colder, wetter / drier than two years out of three.  data/oltre15.json"""
import os, json, datetime as dt, numpy as np
from math import erf
HERE = os.path.dirname(os.path.abspath(__file__)); PH = np.vectorize(lambda x: .5 * (1 + erf(x / 2 ** .5)))
def bil(G, la, lo, y, x):
    """value of the grid G (rows la, columns lo, both increasing) at the points"""
    i = np.clip(np.searchsorted(la, y) - 1, 0, len(la) - 2); j = np.clip(np.searchsorted(lo, x) - 1, 0, len(lo) - 2); a = np.clip((y - la[i]) / (la[i + 1] - la[i]), 0, 1); b = np.clip((x - lo[j]) / (lo[j + 1] - lo[j]), 0, 1)
    return (1 - a) * (1 - b) * G[..., i, j] + (1 - a) * b * G[..., i, j + 1] + a * (1 - b) * G[..., i + 1, j] + a * b * G[..., i + 1, j + 1]
def members(src, var, D):
    """[members, days, points]"""
    o = []
    for p in src:
        d = p['daily']; ix = {t: i for i, t in enumerate(d['time'])}; K = sorted(k for k in d if k == var or k.startswith(var + '_member')); o.append([[d[k][ix[t]] if t in ix and d[k][ix[t]] is not None else np.nan for t in D] for k in K])
    return np.array(o, float).transpose(1, 2, 0)
def run(today, m46, wk, DENSE, CLUS, out):
    R = np.load(os.path.join(HERE, 'static', 'regimi.npz')); cx, cy = map(np.array, zip(*CLUS)); cx, cy = cx[:28].astype(float), cy[:28].astype(float); W = np.sqrt(np.cos(np.radians(cy))); la, lo = R['ela'], R['elo']; o = []
    from scipy.interpolate import griddata
    dx, dy = map(np.array, zip(*DENSE)); XX, YY = np.meshgrid(lo, la); times = [dt.date.fromisoformat(t) for t in wk[0]['weekly']['time']]
    def field(var, a, b):
        """anomaly of the mean of the members on the grid of the regimes, for the days a..b (the weeks of the source are weighted by the days in common)"""
        w = np.array([max(0, (min(b, t + dt.timedelta(days=6)) - max(a, t)).days + 1) for t in times], float)
        if w.sum() < 4: return None
        V = np.array([[np.nan if x is None else x for x in p['weekly'][var]] for p in wk], float); v = np.nansum(np.where(np.isnan(V), 0, V) * w, 1) / np.maximum((~np.isnan(V) * w).sum(1), 1e-6); ok = (~np.isnan(V) * w).sum(1) > 0
        return griddata((dx[ok], dy[ok]), v[ok], (XX, YY), 'linear', fill_value=np.nan)
    for n in range(3):
        a = today + dt.timedelta(days=15 + 7 * n); b = a + dt.timedelta(days=6); D = [(a + dt.timedelta(days=i)).isoformat() for i in range(7)]; mid = a + dt.timedelta(days=3); m = mid.month - 1; g = 'w' if mid.month in (10, 11, 12, 1, 2, 3) else 's'
        P = members(m46, 'pressure_msl_mean', D)[:, :, :28]
        if np.isnan(P).all(1).any() or len(P) < 20: continue
        A = np.nanmean(P, 1) - bil(R['pc'][min(72, (mid.timetuple().tm_yday - 1) // 5)], R['pla'], R['plo'], cy, cx); C = R[g + '_c28']; r = (A * W) @ (C * W).T / (np.linalg.norm(A * W, axis=1)[:, None] * np.linalg.norm(C * W, axis=1)[None]); L = r.argmax(1); L[r.max(1) < .3] = 4
        q = {'a': a.isoformat(), 'b': b.isoformat(), 'g': g, 'm': m + 1, 'n': len(L), 'r': [round(float((L == k).mean()), 3) for k in range(5)], 'f': [round(float(x), 3) for x in R[g + '_f7'][m]]}
        # temperature: usual spread of a weekly mean; the members around their mean are nearly as wide as that, and how much is measured at their points
        T = np.nanmean(members(m46, 'temperature_2m_mean', D)[:, :, :28], 1); s0 = bil(R['ts7'][m], la, lo, cy, cx); ra = float(np.clip(np.median(T.std(0) / s0), .75, 1.05)); mt = field('temperature_2m_anomaly', a, b); S = R['ts7'][m]
        if mt is not None: hi, lw = 1 - PH((.4307 * S - mt) / (S * ra)), PH((-.4307 * S - mt) / (S * ra)); q['t'] = [np.where(np.isnan(z), -1, np.round(np.nan_to_num(z) * 100)).astype(int).ravel().tolist() for z in (hi, lw)]; q['sp'] = round(ra, 2)
        mp = field('precipitation_anomaly', a, b)      # rain: square root of the mean of the week, which is nearly normal
        if mp is not None:
            c = np.maximum(R['rc'][m], .05); e = np.sqrt(np.clip(1 + mp / 7 / c, .1, 3)); M, S = R['rm7'][m], np.maximum(R['rs7'][m], .05); x = M * (e - 1); hi, lw = 1 - PH((.4307 * S - x) / S), PH((-.4307 * S - x) / S); q['p'] = [np.where(np.isnan(z), -1, np.round(np.nan_to_num(z) * 100)).astype(int).ravel().tolist() for z in (hi, lw)]
        o.append(q)
    if not o: return None
    d = {'run': today.isoformat(), 'g': {'la0': float(la[0]), 'lo0': float(lo[0]), 'd': 1.5, 'ny': len(la), 'nx': len(lo)}, 'w': o}; json.dump(d, open(out, 'w'), separators=(',', ':')); return d
def composites(out):
    """what each regime usually brings: pressure, temperature (tenths of a degree) and rain (% of difference), for the drawings; data/regimi.json, made once"""
    R = np.load(os.path.join(HERE, 'static', 'regimi.npz')); I = lambda v, k: np.round(v * k).astype(int).ravel().tolist(); g = lambda la, lo: {'la0': float(la[0]), 'lo0': float(lo[0]), 'd': 1.5, 'ny': len(la), 'nx': len(lo)}
    json.dump({'gp': g(R['pla'], R['plo']), 'g': g(R['ela'], R['elo']), **{s: [{'p': I(R[s + '_p'][k], 10), 't': I(R[s + '_t'][k], 10), 'r': I(R[s + '_r'][k], 1)} for k in range(5)] for s in 'ws'}}, open(out, 'w'), separators=(',', ':'))
def test():
    import math; rng = np.random.default_rng(1); today = dt.date(2026, 12, 27); CL = [(x, y) for y in range(35, 66, 10) for x in range(-20, 41, 10)] + [(12.5, 41.9)]; DE = [(x, y) for y in np.arange(33, 72.1, 2.5) for x in np.arange(-25, 45.1, 2.5)]; R = np.load(os.path.join(HERE, 'static', 'regimi.npz'))
    D = [(today + dt.timedelta(days=i)).isoformat() for i in range(36)]; m46 = []; k0 = rng.choice(4, 51, p=[.6, .1, .1, .2])
    for i, (x, y) in enumerate(CL):
        d = {'time': D}; pc = float(bil(R['pc'][3], R['pla'], R['plo'], np.array([y * 1.]), np.array([x * 1.]))[0]); s = float(bil(R['ts7'][0], R['ela'], R['elo'], np.array([y * 1.]), np.array([x * 1.]))[0])
        for q in range(51): n = '' if not q else f'_member{q:02d}'; d['pressure_msl_mean' + n] = [pc + (R['w_c28'][k0[q]][i] if i < 28 else 0) + rng.normal(0, 1.5)] * 36; d['temperature_2m_mean' + n] = [rng.normal(5, s)] * 36
        m46.append({'daily': d})
    wk = [{'weekly': {'time': [(today + dt.timedelta(days=7 * i)).isoformat() for i in range(6)], 'temperature_2m_anomaly': [1.] * 6, 'precipitation_anomaly': [0.] * 6}} for _ in DE]
    d = run(today, m46, wk, DE, CL, '/tmp/oltre15.json'); w = d['w'][0]; ok = [len(d['w']) == 3, abs(w['r'][0] - (k0 == 0).mean()) < .08, abs(sum(w['r']) - 1) < .01, np.median([v for v in w['t'][0] if v >= 0]) > 36, np.median([v for v in w['p'][0] if v >= 0]) in (33, 34)]; print(ok, w['r'], w['f'], w['a'], w['b'], w.get('sp'), os.path.getsize('/tmp/oltre15.json') // 1024, 'kB'); return all(ok)
if __name__ == '__main__': composites(os.path.join(HERE, '..', 'data', 'regimi.json')); assert test()

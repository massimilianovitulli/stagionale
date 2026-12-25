"""Does the Arctic signal explain what the MODELS get wrong? GEFS past forecasts (2023-2026, weeks 2-5) against the analysis, 2 m temperature, starts Nov-Mar.

  python tools/idx_added.py <idx_hist folder> <hindcast folder> pipeline/static/mv_artico.json

alpha = how much of the weight is still missing in the model: 1 = all of it, 0 = the model already knows. Interval by resampling whole months."""
import os, sys, glob, json, datetime as dt
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import idx_weight as Q
def main(folder, hind, f):
    import warnings; warnings.simplefilter('ignore')
    J = json.load(open(f)); Z = np.load(os.path.join(folder, 'daily.npz')); O = {int(o): i for i, o in enumerate(Z['ords'])}; la = np.arange(25, 72.001, 1.0); lo = np.arange(-40, 45.001, 1.0); T = {}
    C = np.load(os.path.join(os.path.dirname(os.path.abspath(f)), 'hind_clim.npz'))['c'].astype(np.float32)[3]          # var, month
    fixT = lambda A: np.where(np.nanmean(A, (-2, -1), keepdims=True) > 150, A - 273.15, A)
    for p in sorted(glob.glob(os.path.join(hind, 'ana_*.npz'))):
        z = np.load(p); G = z['a'][:, :, 3]
        for i, d in enumerate(z['days']): a = G[i].astype(np.float32); T[dt.date.fromisoformat(str(d)[:10])] = np.mean(fixT(a), 0) if np.isfinite(a).mean() > .99 else None
    def grid(F): return np.stack([F[np.abs(la - a) <= 1.25][:, np.abs(lo - o) <= 1.25].mean() for a in Q.LAT for o in Q.LON])
    ini, rows = [], []
    for p in sorted(glob.glob(os.path.join(hind, 'gefs_*.npz'))):
        if int(p[-6:-4]) not in (11, 12, 1, 2, 3): continue
        z = np.load(p); st = z['steps'].tolist(); G = fixT(z['f'][:, :, 3].astype(np.float32))          # read once: every access to z unpacks the whole file
        for i, d in enumerate(z['inits']):
            d0 = dt.date.fromisoformat(str(d)[:10]); idx = [O.get(d0.toordinal() - k) for k in range(1, 6)]
            if None in idx: continue
            x = [np.nanmean(Z[n][idx]) for n in J['names']]; m = str(d0.month); s = float(sum(v * (a - J['mu'][n][m]) / J['sd'][n][m] for v, a, n in zip(J['v'], x, J['names'])))
            old = 0.25 * x[0] + 0.2 * x[1] + 0.03 * (x[2] - J['mu']['u60_10'][m]) + 0.25 * x[3] + .01 * np.nan_to_num(np.nanmean(Z['qbo30'][idx]) - 4) - .05 * np.nan_to_num(np.nanmean(Z['nino34'][idx])) - .1 * np.nan_to_num(np.nanmean(Z['snow_z'][idx]))
            r = []
            for a, b in ((11, 20), (21, 34)):
                D = [k for k in range(a, b + 1) if k * 24 in st and T.get(d0 + dt.timedelta(days=k)) is not None and np.isfinite(G[i, st.index(k * 24)]).mean() > .99]
                if len(D) < .7 * (b - a + 1): r.append(None); continue
                F = np.mean([(G[i, st.index(k * 24)] + G[i, st.index(k * 24 - 12)]) / 2 for k in D], 0); r.append((grid(F), grid(np.mean([T[d0 + dt.timedelta(days=k)] for k in D], 0)), grid(np.mean([C[(d0 + dt.timedelta(days=k)).month - 1] for k in D], 0))))
            ini.append((d0, s, old)); rows.append(r)
    print('partenze', len(ini), ini[0][0], ini[-1][0], 'segnale medio', round(np.mean([x[1] for x in ini]), 2)); w = np.cos(np.radians(np.repeat(Q.LAT, len(Q.LON)))); LA, LO = np.repeat(Q.LAT, len(Q.LON)), np.tile(Q.LON, len(Q.LAT)); lg = np.clip((LA - 35) / 25, .3, 1); res = {}
    for k, name in enumerate(('11-20', '21-34')):
        I = [i for i, r in enumerate(rows) if r[k] is not None]; F, Y, Cc = (np.array([rows[i][k][q] for i in I]) for q in range(3)); mo = np.array([ini[i][0].year * 12 + ini[i][0].month for i in I]); cal = np.array([ini[i][0].month for i in I]); win = np.array([ini[i][0].year + (ini[i][0].month > 7) for i in I]); e = Y - F
        for v in set(win): m = win == v; e[m] -= np.array((Y - F)[~m].mean(0))                                             # systematic error learned on the other winters
        s = np.array([ini[i][1] for i in I])[:, None]; B = np.array(J['t'])[k]; new = s * B; old = np.array([ini[i][2] for i in I])[:, None] * lg * [.275, .875][k]
        ob = Y - Cc; ob = ob - np.array([ob[win != v].mean(0) for v in win])
        for area, c in (('Europa', (LA >= 35) & (LA <= 70) & (LO >= -10) & (LO <= 40)), ('Italia', (LA >= 36) & (LA <= 47.5) & (LO >= 7) & (LO <= 19)), ('Nord Europa', (LA >= 54) & (LO >= 0) & (LO <= 40))):
            W = w * c; um = sorted(set(mo)); sm = lambda A: np.array([(A[mo == u] * W).sum() for u in um]); en, nn, e0, e1, e2, on = sm(e * new), sm(new * new), sm(e ** 2), sm((e - new) ** 2), sm((e - old) ** 2), sm(ob * new); rng = np.random.default_rng(0); b = rng.integers(0, len(um), (2000, len(um)))
            al = en[b].sum(1) / nn[b].sum(1); r = {'mesi': len(um), 'alpha': round(float(en.sum() / nn.sum()), 2), 'intervallo': [round(float(x), 2) for x in np.percentile(al, [5, 95])], 'peso contro il clima': round(float(on.sum() / nn.sum()), 2), 'guadagno nuovo %': round(float(100 * (1 - e1.sum() / e0.sum())), 2), 'guadagno pesi di oggi %': round(float(100 * (1 - e2.sum() / e0.sum())), 2), 'nuovo meglio di oggi': round(float((e1[b].sum(1) < e2[b].sum(1)).mean()), 2)}; res[f'{name}|{area}'] = r; print(name, area, r)
    J['added'] = res; json.dump(J, open(f, 'w'), separators=(',', ':'))
if __name__ == '__main__': main(*sys.argv[1:4])

"""Second update of the day for the MV spaghetti. The morning build (pipeline/build.py) starts the members from the ECMWF ensemble of the evening before; around midday the 00 UTC run
is out, and the job of the MV maps (tools/synop_mv.py) has already read its members: here the first days of the curves start again from them, with the same rule (launch() in pipeline/mv.py)
and no new download. After the last day of the new run (10 days) the correction of each member fades in 4 days. Rain and the long range stay those of the morning.
Usage, from the root of the repository: python tools/mv_due.py /tmp/ens850.npz"""
import os, sys, json, time, datetime as dt
import numpy as np
from PIL import Image
sys.path.insert(0, 'pipeline')
def update(J, Z, grid='.'):
    """J: data/mv.json, Z: the file of the members. Returns the pictures to write {name: array} and the note for J['spag'], or a string that says why there is nothing to do"""
    import mv
    S = J['spag']; run = str(Z['run']); day = dt.date.fromisoformat(run[:10])
    if run[11:13] != '00': return 'corsa delle 12: la usa il calcolo della mattina'
    if J['updated'] != day.isoformat(): return f'gli spaghetti sono del {J["updated"]}, la corsa del {day}: niente da fare'
    if not S.get('base') or not S.get('h12'): return 'manca la base della mattina'
    if (S.get('due') or {}).get('run') == run: return 'già fatto'
    im = lambda f: np.asarray(Image.open(os.path.join(grid, f)).convert('L')).astype(float); n = S['n']; ND = S['h12']['days']; D0 = dt.date.fromisoformat(J['d0']); i0 = (day - D0).days
    base, t8, t8h, sp = im(S['base']), im(S['t8']['file']), im(S['h12']['t8']), im(S['file']); T, steps = Z['t'], [int(f) for f in Z['steps']]; out8, outh, outs = t8.copy(), t8h.copy(), sp.copy(); done = 0; sd = []
    pos = {(round(float(p[0]), 2), round(float(p[1]), 2)): k for k, p in enumerate(Z['pts'])}; lead = np.arange(ND + 1) - i0
    dec = lambda a: np.where(a > 0, a / 3 - 45, np.nan); enc = lambda a: np.clip(np.round((a + 45) * 3), 1, 255)
    for j, p in enumerate(S['pts']):
        k = pos.get((round(p[0], 2), round(p[1], 2))); s = slice(j * n, (j + 1) * n)
        if k is None: continue
        A = np.full((T.shape[1], ND + 2, 4), np.nan)
        for q, f in enumerate(steps):
            d, h = divmod(i0 * 24 + f, 24)
            if d < ND + 2: A[:, d, h // 6] = T[q, :, k]
        A[:, i0, 0] = A[:, i0, 1]                                     # the start of the run: its first value is six hours later
        A = A[np.isfinite(A[:, i0:i0 + 5]).all((1, 2))]; a, old = dec(base[s, :ND + 1]), dec(t8[s, :ND + 1])
        if len(A) < 20 or not np.isfinite(a).all() or not np.isfinite(old).all(): continue
        h_ = mv.halves(A); full = np.isfinite(h_).all((0, 2)); last = i0 + int(np.argmin(np.r_[full[i0:], False])) - 1        # last day that every member covers
        if last < i0 + 5: continue
        A[:, last + 1:] = np.nan; A[:, last + 1, 0] = np.nan; e = h_.mean(-1); e[:, last + 1:] = np.nan; e[:, :i0] = e[:, i0:i0 + 1]
        new = mv.launch(a, None, lead, e=e)
        new[:, :i0] = old[:, :i0]; w = np.clip(1 - (np.arange(last + 1, ND + 1) - last) / 5, 0, 1); new[:, last + 1:] = old[:, last + 1:] + (new[:, last] - old[:, last])[:, None] * w
        dif = new - old; H = dec(t8h[s]).reshape(n, ND, 2) + dif[:, :ND, None]; L = mv.steps12(new); wv = (h_[:, :ND + 1] - mv.steps12(np.where(np.isfinite(e), e, 0)[:, :ND + 1]))
        for d in range(i0, min(last, ND)): H[:, d] = L[:, d] + wv[np.arange(n) % len(wv), d]           # the two halves of the day come from the same member (the last day needs the one after)
        out8[s, :ND + 1] = enc(new); outh[s] = np.where(t8h[s] > 0, enc(np.nan_to_num(H.reshape(n, -1))), 0); outs[s, :ND + 1] = np.clip(np.round(sp[s, :ND + 1] + dif / S['scale']), 0, 255); done += 1; sd.append((old[:, i0].std(), new[:, i0].std(), old[:, i0 + 5].std(), new[:, i0 + 5].std(), abs(dif[:, i0:i0 + 5]).mean()))
    if done < len(S['pts']) * .8: return f'solo {done} punti su {len(S["pts"])}: lascio quelli della mattina'
    print('dispersione al giorno 0 e 5, prima e ora:', [round(float(x), 2) for x in np.mean(sd, 0)][:4], '· cambio medio nei primi 5 giorni', round(float(np.mean(sd, 0)[4]), 2), '°C')
    return {S['t8']['file']: out8, S['h12']['t8']: outh, S['file']: outs}, {'run': run, 'at': int(time.time())}
if __name__ == '__main__':
    J = json.load(open('data/mv.json')); R = update(J, np.load(sys.argv[1]))
    if isinstance(R, str): print('secondo aggiornamento degli spaghetti:', R); sys.exit(0)
    for f, a in R[0].items(): Image.fromarray(a.astype(np.uint8), 'L').save(f)
    J['spag']['due'] = R[1]; json.dump(J, open('data/mv.json', 'w'), ensure_ascii=False, separators=(',', ':')); print('secondo aggiornamento degli spaghetti: fatto, corsa', R[1]['run'])

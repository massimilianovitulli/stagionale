"""Drawing of the second part of the archive: see tools/storico2.py"""
import os, sys, json, time, gzip
import numpy as np
from PIL import Image, ImageDraw
import fcw, storico as S
from storico import log, FG
from storico2 import raster, pts, at
RAW = 'https://raw.githubusercontent.com/massimilianovitulli/stagionale/storico/'
V6 = 'pstgnd'      # the variables of the files of the points
def lands(clim):
    from scipy import ndimage
    P0 = sum(clim); im = Image.new('L', (3600, 1801)); dr = ImageDraw.Draw(im)
    for R in json.load(open(os.path.join(S.HERE, '..', 'data', 'geo', 'land50.json'))):
        if len(R) > 2: dr.polygon([((x + 180) * 10, (90 - y) * 10) for x, y in R], fill=1)
    l0 = np.isfinite(P0) & (np.array(im) > 0) & (np.nan_to_num(P0) > .3); D, IX = ndimage.distance_transform_edt(~l0, return_indices=True); return D <= 3, IX
def disegna(d, out, y):
    os.makedirs(out, exist_ok=True); fcw.OUT = out; ld = lambda pre: [np.load(f'{d}/{f}') for f in sorted(os.listdir(d)) if (f == pre + '.npz' if pre[-1].isdigit() else f.startswith(pre) and f[len(pre)].isdigit())]
    C = ld('c'); N = sum(int(c['n']) for c in C); assert N == 30; clim = [sum(c[f'p{m:02d}'] * int(c['n']) for c in C) / N for m in range(1, 13)]; land, IX = lands(clim); fill = lambda v: v[IX[0], IX[1]].astype(np.float32)
    TC = ld('tc'); n = sum(int(c['n']) for c in TC); assert n == 30; tcl = [sum(c[f't{m:02d}'] * int(c['n']) for c in TC) / n for m in range(1, 13)]
    tl = fcw.tiles(); GR = []
    for b, st in FG:
        r = (90 - (b[3] - (np.arange(round((b[3] - b[1]) / st)) + .5) * st)) * 10; c = ((b[0] + (np.arange(round((b[2] - b[0]) / st)) + .5) * st) + 180) * 10; GR.append((np.floor(r).astype(int), (r % 1).astype(np.float32)[:, None], np.floor(c).astype(int), (c % 1).astype(np.float32)[None]))
    def up(A, k): r, fr, c, fc = GR[k]; r1 = np.minimum(r + 1, 1800); c0, c1 = c % 3600, (c + 1) % 3600; t = A[r][:, c0] * (1 - fc) + A[r][:, c1] * fc; u = A[r1][:, c0] * (1 - fc) + A[r1][:, c1] * fc; return t * (1 - fr) + u * fr
    LW = [up(land.astype(np.float32), k) > .3 for k in (0, 1)]; has, hh = {}, {}; cu = {}
    def cube(l, m, W, E): cu[f'w{l}{m:02d}'] = W; cu[f'e{l}{m:02d}'] = E
    def coarse(a, k): q = fcw.coarse(k.astype(np.float32)); return np.where(q > .3, fcw.coarse(np.where(k, a, 0)) / np.maximum(q, .01), np.nan)
    e4 = lambda x, k: (lambda z, n: np.where(n > 4, z / np.maximum(n, 1), np.nan))(np.where(k, np.nan_to_num(x), 0).reshape(x.shape[0] // 4, 4, x.shape[1] // 4, 4).sum((1, 3)), k.reshape(k.shape[0] // 4, 4, k.shape[1] // 4, 4).sum((1, 3)))
    code = lambda v, f: np.where(np.isfinite(v), np.clip(np.round(f(np.nan_to_num(v))), 1, 254), 0)
    def hi(l, n, F, f, m=None):
        """a layer on the fine grids: the world at 0.05 degrees and Europe at 0.025"""
        K = [LW[k] & np.isfinite(F[k]) for k in (0, 1)]; w5 = np.zeros((3602, 7200), np.float32); k5 = np.zeros((3602, 7200), bool); w5[100:3000] = np.where(K[0], F[0], 0); k5[100:3000] = K[0]; kk = k5.reshape(1801, 2, 3600, 2).sum((1, 3)); a = w5.reshape(1801, 2, 3600, 2).sum((1, 3)) / np.maximum(kk, 1); W = coarse(a, kk > 0); fcw.pack('w' + l + n, code(W, f)); P = np.where(k5, code(w5, f), 0).astype(np.uint8)
        for i, q in enumerate(tl):
            r0, c0 = round((90 - q['g'][2]) * 20), round((q['g'][0] + 180) * 20); fcw.pack(f'h{l}{n}_{i}', P[np.clip(np.arange(r0, r0 + 2 * q['h']), 0, 3601)][:, np.arange(c0, c0 + 2 * q['w']) % 7200])
        fcw.pack(f'h{l}{n}_{len(tl)}', np.where(K[1], code(np.where(K[1], F[1], 0), f), 0)); has.setdefault(n, []).append(l)
        if m: cube(l, m, W, e4(F[1], K[1]))
    def lo(l, n, A, f, m=None):
        """a layer without detail inside: 0.1 degrees"""
        k = land & np.isfinite(A); W = coarse(np.nan_to_num(A), k); fcw.pack('w' + l + n, code(W, f)); P = np.where(k, code(A, f), 0).astype(np.uint8)
        for i, q in enumerate(tl):
            r0, c0 = round((90 - q['g'][2]) * 10), round((q['g'][0] + 180) * 10); fcw.pack(f'h{l}{n}_{i}', P[np.clip(np.arange(r0, r0 + q['h']), 0, 1800)][:, np.arange(c0, c0 + q['w']) % 3600])
        has.setdefault(n, []).append(l)
        if m: b = FG[1][0]; r0, c0 = round((90 - b[3]) * 10), round((b[0] + 180) * 10); Z = np.where(k, A, np.nan); cube(l, m, W, Z[r0:r0 + 380, c0:c0 + 570])
    ft = lambda v: (v + 59.75) * 2; fa = lambda v: 128 + 12 * v; fm = lambda v: 1 + 8 * v; fy = lambda v: 1 + v * 253 / 366; fd = lambda v: 1 + v * 253 / 300
    # temperature
    T = tcl if y == '0000' else [ld('t' + y)[0][f't{m:02d}'] if f't{m:02d}' in ld('t' + y)[0].files else None for m in range(1, 13)]; ms = [m for m in range(1, 13) if T[m - 1] is not None]; tot = [0., 0.]; an = 0.
    if not ms: log(y, 'ancora nessun mese'); return
    for m in ms:
        F = []
        for k in (0, 1): dt = raster('dt', m, k); f = up(fill(T[m - 1]), k) + np.nan_to_num(dt); F.append(f); tot[k] = tot[k] + f
        hi('t', f'{y}{m:02d}', F, ft, m)
        if y != '0000': a = fill(T[m - 1] - tcl[m - 1]); an = an + a; lo('a', f'{y}{m:02d}', a, fa)
        log(y, 'temperatura', m)
    hi('t', y + '00', [q / len(ms) for q in tot], ft)
    if y != '0000': lo('a', y + '00', an / len(ms), fa)
    # days
    G = ld('gc') if y == '0000' else ld('g' + y); nn = sum(int(g['n']) for g in G) if G else 0; assert y != '0000' or nn == 30
    la1, lo1 = np.meshgrid(90 - np.arange(1801) * .1, -180 + np.arange(3600) * .1, indexing='ij'); P5 = pts(la1.ravel(), lo1.ravel())
    if G:
        S6 = {l: [0., 0.] for l in 'gn'}; Sd = 0.; md = [m for m in range(1, 13) if all(f'g{m:02d}_0' in g.files for g in G)]
        if y != '0000' and md:      # the days of rain of CPC, corrected where they have nothing to do with the rain that fell (storico2.sana)
            import storico2; ma, D_, Dc, R_, Rc = storico2.anno(d, int(y)); D_, _, w_ = storico2.sana(D_, Dc, R_, Rc); import calendar; D_ = [np.minimum(x_, calendar.monthrange(int(y), m_)[1]) for m_, x_ in zip(ma, D_)]; DS = dict(zip(ma, D_));      # never more days than the month has log(y, 'giorni di pioggia corretti su', f'{(w_[land] > .5).mean():.1%}', 'delle terre')
        else: DS = {}
        for m in md:
            for l in 'gn':
                F = [sum(g[f'{l}{m:02d}_{k}'].astype(np.float32) for g in G) / 2 / nn for k in (0, 1)]; hi(l, f'{y}{m:02d}', F, fm, m)
                for k in (0, 1): S6[l][k] = S6[l][k] + F[k]
            D = DS[m].astype(np.float32) if m in DS else at(sum(g[f'd{m:02d}'] for g in G) / nn, P5).reshape(1801, 3600).astype(np.float32); Sd = Sd + D; lo('d', f'{y}{m:02d}', D, fm, m); log(y, 'giorni', m)
        if md: [hi(l, y + '00', S6[l], fy) for l in 'gn']; lo('d', y + '00', Sd, fy)
    # drought
    if y != '0000':
        Y = {q: ld('y' + q)[0] for q in (str(int(y) - 1), y)}; R = lambda j: (lambda q, m: Y[q][f'p{m:02d}'] if f'p{m:02d}' in Y[q].files else None)(str(int(y) - 1) if j < 1 else y, j + 12 if j < 1 else j)
        for m in range(1, 13):
            if R(m) is None: break
            for l, w in (('3', 3), ('6', 6), ('q', 12)):
                X = [R(j) for j in range(m - w + 1, m + 1)]; c = sum(clim[(j - 1) % 12] for j in range(m - w + 1, m + 1)); q = np.where(c > 8 * w, sum(X) / np.maximum(c, 1) * 100, np.nan); lo(l, f'{y}{m:02d}', np.where(land, fill(q), np.nan), fd)
        log(y, 'siccità')
    # rain and snow of the points: from the maps already published, so that the two numbers agree
    import urllib.request, io
    def img(n):
        for k in range(5):
            try: return np.array(Image.open(io.BytesIO(urllib.request.urlopen(RAW + n + '.webp', timeout=120).read())).convert('L')).astype(np.float32)
            except Exception as e: err = e; time.sleep(5 * (k + 1))
        raise err
    for k in range(150):      # the maps of the rain made before the corrections of 28 Dec 2026 (v 1 and 2) are not good: wait for the new ones
        J = json.load(urllib.request.urlopen(RAW + 'index.json?t=%d' % time.time(), timeout=60))
        if J['v'] > 2: break
        log('aspetto lo storico nuovo'); time.sleep(120)
    assert J['v'] > 2; dec = lambda c, top: np.where(c > 0, np.expm1((c - 1) / 253 * np.log1p(top)), np.nan)
    for m in range(1, 13):
        for l, top in (('p', 10000), ('s', 3000)):
            if l in J['has'].get(f'{y}{m:02d}', []): e = dec(img(f'h{l}{y}{m:02d}_10'), top); cube(l, m, dec(img(f'w{l}{y}{m:02d}'), top), e4(np.nan_to_num(e), np.isfinite(e)))
    np.savez_compressed(f'{out}/cubo_{y}.npz', **{k: np.where(np.isfinite(v), np.clip(np.round(v * 10 if k[1] in 'tgnd' else v), -9999, 30000), -32768).astype(np.int16) for k, v in cu.items()}); json.dump(has, open(f'{out}/has_{y}.json', 'w')); log(y, 'MB', round(sum(os.path.getsize(f'{out}/{f}') for f in os.listdir(out)) / 1e6))
CT = 15
def unisci(d, out):
    """points: squares of 15 x 15 cells; int16 little endian, low bytes first and then the high ones: [slot][variable][month][row][column]; slots = the years, then the mean. p mm, s cm, the others in tenths; -32768 = nothing"""
    Z = {f[5:9]: np.load(f'{d}/{f}') for f in sorted(os.listdir(d)) if f.startswith('cubo_')}; Y = sorted(q for q in Z if q != '0000'); has = {}; os.makedirs(out + '/p', exist_ok=True); n = b = 0; T = {}
    for f in os.listdir(d):
        if f.startswith('has_'): has.update(json.load(open(f'{d}/{f}')))
    for g, (H, W) in (('w', (601, 1200)), ('e', (380, 570))):
        A = np.full((len(Y) + 1, 6, 12, -(-H // CT) * CT, -(-W // CT) * CT), -32768, np.int16); T[g] = []
        for i, q in enumerate(Y + ['0000']):
            for j, l in enumerate(V6):
                for m in range(12):
                    k = f'{g}{l}{m + 1:02d}'
                    if k in Z[q].files: A[i, j, m, :H, :W] = Z[q][k]
        for r in range(A.shape[3] // CT):
            for c in range(A.shape[4] // CT):
                a = A[:, :, :, r * CT:(r + 1) * CT, c * CT:(c + 1) * CT]
                if (a[-1, 0] == -32768).all(): continue
                u = a.astype('<i2').tobytes(); z = gzip.compress(u[::2] + u[1::2], 9, mtime=0); open(f'{out}/p/{g}{r}_{c}.bin', 'wb').write(z); n += 1; b += len(z); T[g].append(r * 100 + c)
    log('punti', n, 'file', round(b / 1e6), 'MB'); tl = fcw.tiles(); q = FG[1][0]; H5 = [{'g': t['g'], 'w': 2 * t['w'], 'h': 2 * t['h']} for t in tl] + [{'g': [q[0], q[2] - q[0], q[3], q[3] - q[1]], 'w': 2280, 'h': 1520, 'o': 2}]
    json.dump({'v': 1, 'made': int(time.time() * 1000), 'years': Y, 'base': '1991-2020', 'h': H5, 'hq': tl, 'lo': 'ad36q', 'has': {k: ''.join(v) for k, v in has.items()}, 'p': {'n': CT, 'v': V6, 't': T, 'w': [-180.15, 90.15, .3], 'e': [q[0], q[3], .1]}}, open(f'{out}/index.json', 'w'), separators=(',', ':'))

"""The facts behind the headlines of the Home: for each area of the world (data/geo/aree.png: regions of the larger countries, whole countries elsewhere) and each day, the rain, snow, gusts and temperatures that are out of the ordinary; the waves for the seas of Europe.

  python tools/notizie.py <folder of the fcw branch>      reads index.json and the pictures, writes news.json there
  python tools/notizie.py test

news.json: { made, run, days: ['2026-12-28', ...], e: [[kind, area, day, level 1-4, value, lon, lat, share of the area %], ...], q: {area: [rain of the week, strongest gust]} }
kinds: r rain mm in 24 h, s fresh snow cm in 24 h, g gusts km/h, c / w colder / warmer than the mean of 1991-2020 (degrees), o waves m (area = key of SEA). The words are written by the app (notizie.js), in the language of the reader."""
import os, sys, json, time, datetime as dt
import numpy as np
from PIL import Image
D = os.path.dirname(os.path.abspath(__file__)); H, W = 1801, 3600; LIM = {'r': (20, 40, 70, 120), 's': (4, 10, 22, 40), 'g': (65, 80, 100, 125), 't': (5, 7.5, 10, 13), 'o': (3, 4.5, 6.5, 9)}
SEA = {'ligure': (7.6, 42.6, 10.2, 44.4), 'tirreno': (9.8, 38.2, 15.8, 42.4), 'adrN': (12.2, 43.2, 15.4, 45.7), 'adrS': (14.2, 40, 19.4, 43.2), 'ionio': (16, 35.6, 20.8, 40), 'sardegna': (5, 38, 8.4, 41.4), 'sicilia': (10.6, 34.8, 15.4, 37.6), 'leone': (3, 41.4, 7.6, 43.6), 'baleari': (-.4, 37.6, 4.8, 41.4), 'alboran': (-5.4, 35, -1, 37), 'egeo': (22.6, 35.2, 27.4, 40.8), 'biscaglia': (-9, 43.4, -1.2, 47.6), 'manica': (-5.4, 48.4, 1.6, 51), 'nord': (-2, 51.2, 8.8, 60), 'baltico': (12, 54, 24, 60), 'irlanda': (-14, 50, -5.6, 58), 'portogallo': (-13, 36.6, -8.6, 43.6), 'norvegia': (0, 61, 14, 70), 'neroM': (27.6, 41, 41.6, 46.4)}
lvl = lambda v, L: sum(v >= x for x in L)
class Src:
    def __init__(s, d): s.d = d; s.I = json.load(open(f'{d}/index.json'))
    def __call__(s, l, n, ch=0):
        """a layer on the grid of 0.1 degrees, north first, from the pieces when they exist; None if missing"""
        I = s.I; im = lambda f: np.asarray(Image.open(f'{s.d}/{f}.webp').convert('RGB'))[..., ch]
        if l not in I['has'].get(n, []): return None
        if l in I['hh'].get(n, '') and all(os.path.exists(f'{s.d}/h{l}{n}_{i}.webp') for i in range(len(I['h']))):
            o = np.zeros((H, W), np.uint8)
            for i, T in enumerate(I['h']):
                a = im(f'h{l}{n}_{i}'); x0, y0 = round((T['g'][0] + 180.05) * 10), round((90.05 - T['g'][2]) * 10); ys, xs = np.arange(a.shape[0]) + y0, np.arange(a.shape[1]) + x0; k = (ys >= 0) & (ys < H); o[np.ix_(ys[k], xs % W)] = a[k]
            return o.astype(np.float32)
        try: a = Image.fromarray(im(f'w{l}{n}'))
        except Exception: return None
        return np.asarray(a.resize((W, H), Image.BILINEAR, box=(.5, .5, a.width - .5, a.height - .5)), np.float32)
ex = lambda c, top: np.where(c > 0, np.expm1((c - 1) / 253 * np.log1p(top)), 0)
class Areas:
    """statistics of each area: the cells in order of area, so that one pass gives them all"""
    def __init__(s, ids, n):
        f = ids.ravel(); s.o = np.nonzero(f)[0]; s.o = s.o[np.argsort(f[s.o], kind='stable')]; k = f[s.o]; s.id, s.a = np.unique(k, return_index=True); s.b = np.r_[s.a[1:], len(k)]; s.n = n
    def each(s, v):
        q = v.ravel()[s.o]
        for i, a, b in zip(s.id, s.a, s.b): yield int(i), q[a:b], s.o[a:b]
def main(d):
    t0 = time.time(); S = Src(d); I = S.I; G = np.asarray(Image.open(f'{D}/../data/geo/aree.png').convert('RGB')).astype(np.int32); ids = G[..., 0] + 256 * G[..., 1]; L = json.load(open(f'{D}/../data/geo/aree.json')); A = Areas(ids, len(L)); T = I['t10']; P = lambda n: dt.datetime.strptime(n, '%Y%m%d%H'); nm = lambda t: f'{t:%Y%m%d%H}'
    first = P(T[0]).date(); days = [first + dt.timedelta(days=k) for k in range(11)]; E, wk, gmx = [], {}, {}; ll = lambda c: (round(-180 + .1 * (c % W), 1), round(90 - .1 * (c // W), 1))
    def add(k, i, j, l, v, c, sh): lo, la = ll(int(c)); E.append([k, i, j, int(l), v, lo, la, int(round(sh * 100))])
    # the day of an area ends at its own midnight, to the nearest picture of 24 hours: 00 UTC for Europe, Africa and Asia up to India, 12 UTC (of the day before for the east) elsewhere
    east = {i + 1 for i, x in enumerate(L) if x[2] > 95}; west = {i + 1 for i, x in enumerate(L) if x[2] < -45}; end = lambda i, day: dt.datetime.combine(day, dt.time()) + dt.timedelta(hours=12 if i in east else 36 if i in west else 24)
    for j, day in enumerate(days):
        for off in (12, 24, 36):
            n = nm(dt.datetime.combine(day, dt.time()) + dt.timedelta(hours=off)); mine = lambda i: off == (12 if i in east else 36 if i in west else 24)
            if n not in T: continue
            six = [nm(P(n) - dt.timedelta(hours=h)) for h in (18, 12, 6, 0)]; day24 = lambda k: None if S(k, six[-1]) is None else sum(ex(x, 150) for m in six if (x := S(k, m)) is not None); r, s = day24('R'), day24('N')      # 24 hours: four totals of 6; on the first day the hours already gone are not there any more
            if r is not None:
                for i, v, c in A.each(r):
                    if not mine(i): continue
                    if j < 7: wk[i] = wk.get(i, 0) + float(v.mean())
                    if len(v) < 5: continue
                    p = float(np.percentile(v, 96)); l = lvl(p, LIM['r'])
                    if l: add('r', i, j, l, round(float(v.max())), c[v.argmax()], (v >= LIM['r'][0]).mean())
            if s is not None:
                for i, v, c in A.each(s):
                    if not mine(i) or len(v) < 5: continue
                    p, sh = float(np.percentile(v, 92)), float((v >= 2).mean()); l = lvl(p, LIM['s'])
                    if l: add('s', i, j, min(4, l + (sh > .6)), round(float(v.max())), c[v.argmax()], sh)
            g = [x for h in (18, 12, 6, 0) if (x := S('g', nm(P(n) - dt.timedelta(hours=h)))) is not None]
            if g:
                for i, v, c in A.each(np.max(g, 0)):
                    if not mine(i) or len(v) < 5: continue
                    if j < 7: gmx[i] = max(gmx.get(i, 0), float(np.percentile(v, 90)))
                    l = lvl(float(np.percentile(v, 88)), LIM['g'])
                    if l: add('g', i, j, l, round(float(v.max())), c[v.argmax()], (v >= LIM['g'][0]).mean())
        n = nm(dt.datetime.combine(day, dt.time(12))); a = S('a', n)
        if a is not None:
            for i, v, c in A.each((a - 127.5) / 4):
                m = float(v.mean()); l = lvl(abs(m), LIM['t'])
                if l: k = v.argmin() if m < 0 else v.argmax(); add('c' if m < 0 else 'w', i, j, l, round(abs(m)), c[k], 1)
        o = [x for h in (6, 12, 18, 24) if (x := S('o', nm(dt.datetime.combine(day, dt.time()) + dt.timedelta(hours=h)))) is not None]
        if o:
            o = np.max(o, 0) / 15; o = np.where(ids > 0, 0, o)
            for k, (x0, y0, x1, y1) in SEA.items():
                ys, xs = slice(round((90 - y1) * 10), round((90 - y0) * 10) + 1), slice(round((x0 + 180) * 10), round((x1 + 180) * 10) + 1); v = o[ys, xs]; w = v[v > .05]
                if w.size < 20: continue
                l = lvl(float(np.percentile(w, 92)), LIM['o'])
                if l: y, x = np.unravel_index(v.argmax(), v.shape); add('o', k, j, l, round(float(v.max()), 1), (ys.start + y) * W + xs.start + x, (w >= LIM['o'][0]).mean())
    out = {'made': int(time.time() * 1000), 'run': I['run'], 'days': [str(x) for x in days], 'e': E, 'q': {i: [round(wk[i]), round(gmx.get(i, 0))] for i in wk}}
    json.dump(out, open(f'{d}/news.json', 'w'), separators=(',', ':')); print('notizie', len(E), 'fatti', os.path.getsize(f'{d}/news.json') // 1024, 'kB', round(time.time() - t0), 's')
def test():
    ids = np.zeros((H, W), int); ids[450:460, 1900:1910] = 3; ids[500:510, 1900:1905] = 1; v = np.zeros((H, W)); v[455, 1905] = 9; v[505, 1902] = 4; A = Areas(ids, 3); R = {i: (x.max(), c[x.argmax()]) for i, x, c in A.each(v)}
    ok = R == {1: (4, 505 * W + 1902), 3: (9, 455 * W + 1905)} and lvl(41, LIM['r']) == 2 and abs(ex(np.array([254.]), 400)[0] - 400) < 1; print('ok' if ok else 'NO'); return ok
if __name__ == '__main__': sys.exit(0 if test() else 1) if sys.argv[1] == 'test' else main(sys.argv[1])

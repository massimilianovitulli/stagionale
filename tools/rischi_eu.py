"""Daily weather of Europe at 0.1 degrees for the map of the risks by municipality (branch 'rischi'), next 15 days, from the run of ECMWF already published on the branch 'fcw' (same licence, CC BY 4.0; fog: Met Office, CC BY-SA 4.0).
r<yyyymmdd>a.webp = highest felt temperature over lowest temperature ((°C + 60) x 2)      r<yyyymmdd>b.webp = rain mm x 2, fresh snow cm x 4, hours of fog x 10 (255 not known), still air 0-3, one over the other      z.webp = height of the ground in the model / 16
The app turns them into levels with the thresholds of the Italian daily file (tools/risk_daily.py). python tools/rischi_eu.py OUT"""
import os, sys, io, json, time, datetime as dt, concurrent.futures as cf, urllib.request, numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import fcw
OUT = sys.argv[1]; RAW = f'https://raw.githubusercontent.com/{os.environ.get("GITHUB_REPOSITORY", "massimilianovitulli/stagionale")}/fcw/'; W0, N0, NX, NY = -25., 72., 700, 390; J0, I0 = int((W0 + 180) * 10), int((90 - N0) * 10)
def log(*a): print('[rischi]', *a, flush=True)
def pic(f):
    for k in range(4):
        try: return np.array(Image.open(io.BytesIO(urllib.request.urlopen(RAW + f, timeout=60).read())).convert('RGB'))
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
        except Exception: pass
        time.sleep(3 + 5 * k)
cut = lambda a: a[I0:I0 + NY, J0:J0 + NX]
I = json.loads(urllib.request.urlopen(RAW + 'index.json?t=%d' % time.time(), timeout=60).read()); run = dt.datetime.strptime(I['run'], '%Y%m%d%H').replace(tzinfo=dt.timezone.utc); old = {}
try: old = json.load(open(f'{OUT}/index.json'))
except Exception: pass
if old.get('run') == I['run'] and not os.environ.get('RIFAI'): log('corsa già fatta'); sys.exit(0)
os.makedirs(OUT, exist_ok=True); [os.remove(f'{OUT}/{f}') for f in os.listdir(OUT) if f[0] in 'rz']
G = I['h'][2]; r0, c0 = round((G['g'][2] - .05 - N0) * 10), round((W0 - G['g'][0] - .05) * 10); log('corsa', run, 'pezzo', G, r0, c0)
def pub(l, n):
    """one published layer on the box: codes; None if it is not there"""
    a = pic(f'h{l}{n}_2.webp') if l in I['hh'].get(n, '') else None
    if a is not None:
        a = a[..., 0]; h = G['h']
        if l == 'v': a = np.concatenate([a[:h], a[h:]], 1); return a[r0:r0 + NY, c0:c0 + NX].astype(np.float32), a[r0:r0 + NY, G['w'] + c0:G['w'] + c0 + NX].astype(np.float32)
        return a[r0:r0 + NY, c0:c0 + NX].astype(np.float32)
    if l not in I['has'].get(n, []): return None
    a = pic(f'w{l}{n}.webp')
    if a is None: return None
    a = a[..., 0]; yy = np.clip(np.round((90 - N0 + np.arange(NY) * .1) / .3).astype(int), 0, 600); xx = np.round((W0 + 180 + np.arange(NX) * .1) / .3).astype(int) % 1200
    if l == 'v': return a[:601][yy][:, xx].astype(np.float32), a[601:][yy][:, xx].astype(np.float32)
    return a[yy][:, xx].astype(np.float32)
now = dt.datetime.now(dt.timezone.utc); d0 = now.replace(hour=0, minute=0, second=0, microsecond=0); T = {n: dt.datetime.strptime(n, '%Y%m%d%H').replace(tzinfo=dt.timezone.utc) for n, L in I['has'].items() if 'h' in L}; last = 360 if max(T.values()) - run > dt.timedelta(hours=250) else 240
def ext(h):
    X = fcw.index(run, h); have = {x['param'] for x in X}; o = []
    for a in ('mx2t', 'mn2t'):
        k = next((a + s for s in ('3', '6', '') if a + s in have), None); o.append(None if k is None else cut(fcw.field(run, h, X, k)) - 273.15)
    return o + [None if (v := fcw.field(run, h, X, '2t')) is None else cut(v) - 273.15]
days, calm = [], np.zeros((NY, NX), int); z = fcw.field(run, 0, fcw.index(run, 0), 'z')
if z is not None: Image.fromarray(np.clip(np.round(cut(z) / 9.80665 / 16), 0, 255).astype(np.uint8)).save(f'{OUT}/z.webp', lossless=True)
def tot(h, k):
    if h <= 0: return np.zeros((NY, NX), np.float32)
    v = fcw.field(run, h, fcw.index(run, h), k); return None if v is None else cut(v) * 1000
A0 = None
for q in range(16):
    a, b = d0 + dt.timedelta(days=q), d0 + dt.timedelta(days=q + 1); ha, hb = [int((x - run).total_seconds() // 3600) for x in (a, b)]
    if hb > last: break
    H = [h for h in range(max(ha, 0) + 3, hb + 1, 3) if h <= 144 or h % 6 == 0]
    with cf.ThreadPoolExecutor(5) as ex: E = list(ex.map(ext, H)); P = list(ex.map(lambda s: tot(*s), [(max(ha, 0), 'tp'), (max(ha, 0), 'sf'), (hb, 'tp'), (hb, 'sf')]))
    if any(x is None for x in P) or not E: log('manca', a); continue
    tx = np.max([e[0] if e[0] is not None else e[2] for e in E if e[2] is not None], 0); tn = np.min([e[1] if e[1] is not None else e[2] for e in E if e[2] is not None], 0); pr, sf = np.clip(P[2] - P[0], 0, None), np.clip(P[3] - P[1], 0, None); sn = fcw.fresh(np.minimum(sf, pr), np.minimum(np.mean([e[2] for e in E if e[2] is not None], 0), 0)); sn[sn < .1] = 0
    N = sorted(n for n, t in T.items() if a <= t < b); hm = tx.copy(); wm = np.zeros((NY, NX), np.float32); fg = np.zeros((NY, NX), np.float32); kf = 0
    with cf.ThreadPoolExecutor(8) as ex: L = dict(zip([(l, n) for n in N for l in 'hvf'], ex.map(lambda s: pub(*s), [(l, n) for n in N for l in 'hvf'])))
    for i, n in enumerate(N):
        st = ((T[N[i + 1]] if i + 1 < len(N) else b) - T[n]).total_seconds() / 3600; h, v, f = L['h', n], L['v', n], L['f', n]
        if h is not None: hm = np.maximum(hm, h / 2 - 80)
        if v is not None: wm = np.maximum(wm, np.hypot(v[0] - 128, v[1] - 128) / 2 * 3.6)
        if f is not None: fg += (f > 203) * st; kf += st
    calm = np.where((wm < 12) & (pr < 1), calm + 1, 0); sm = np.select([calm >= 5, calm >= 3, calm >= 2], [3, 2, 1], 0); fo = np.full((NY, NX), 255.) if kf < 12 else np.clip(fg * (24 / kf if q else 1) * 10 * (pr < 5), 0, 240); q2 = lambda v: np.where(v < 10, np.round(v), np.where(v < 50, np.round(v / 2) * 2, np.round(v / 5) * 5))
    enc = lambda v: np.clip(np.round(v), 0, 255).astype(np.uint8); d = f'{a:%Y%m%d}'; Image.fromarray(np.concatenate([enc((hm + 60) * 2), enc((tn + 60) * 2)])).save(f'{OUT}/r{d}a.webp', quality=95, method=5); Image.fromarray(np.concatenate([enc(q2(np.minimum(pr, 127)) * 2), enc(np.round(np.minimum(sn, 63) * 2) * 2), enc(np.round(fo / 10) * 10 if kf >= 12 else fo), enc(sm)])).save(f'{OUT}/r{d}b.webp', lossless=True, method=5)
    days.append(d); m = lambda la, lo: (int(round((N0 - la) * 10)), int(round((lo - W0) * 10))); log(d, len(H), 'momenti', {k: (round(float(tx[m(*c)]), 1), round(float(tn[m(*c)]), 1), round(float(pr[m(*c)]), 1), round(float(sn[m(*c)]), 1), float(fo[m(*c)]), int(sm[m(*c)])) for k, c in dict(Milano=(45.46, 9.19), Matera=(40.67, 16.6), Parigi=(48.85, 2.35), Monaco=(48.14, 11.58), Tromso=(69.65, 18.96)).items()})
if len(days) < 8: log('troppo poco', len(days)); sys.exit(1)
json.dump({'v': 1, 'made': int(time.time() * 1000), 'run': I['run'], 'days': days, 'g': [W0, N0, .1, NX, NY]}, open(f'{OUT}/index.json', 'w'), separators=(',', ':')); open(f'{OUT}/../rischi_new', 'w').write('1'); log('fatto', len(days), 'giorni', sum(os.path.getsize(f'{OUT}/{f}') for f in os.listdir(OUT)) // 1000, 'kB')

"""Today against yesterday: how much higher or lower the highest (x) and the lowest (n) temperature of a day are than those of the day before. The whole world at 0.1 degrees, from ECMWF IFS (open data, CC BY 4.0), the same
model for both days, so that the error of a model is not taken for a change of the weather. Yesterday = the first hours of the runs of yesterday; today and tomorrow = the last run.
The day is the day of the place: its hours move with the longitude, in steps of three. Branch 'ieri', no history: <date>_<x|n>_<piece>.webp, grey, (difference in °C) x 10 + 128; 45 pieces of 40 x 30 degrees from 180 W and 90 N, each with 2 points more on every side.
The map is ieri.js.   python tools/ieri.py OUT"""
import os, sys, json, time, datetime as dt, concurrent.futures as cf
import numpy as np
from PIL import Image
from scipy import ndimage
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import fcw as W
UTC = dt.timezone.utc; H = dt.timedelta(hours=1); OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
def log(*a): print('[ieri]', *a, flush=True)
NM = {'x': ('mx2t3', 'mx2t6', 'mx2t'), 'n': ('mn2t3', 'mn2t6', 'mn2t')}
now = dt.datetime.now(UTC); last = now.replace(hour=now.hour // 12 * 12, minute=0, second=0, microsecond=0)
def there(r):
    for k in range(4 if now - r > 9 * H else 1):          # a run older than 9 hours exists: an empty answer is only a busy server
        if W.index(r, 60): return True
        time.sleep(20)
    return False
while not there(last): last -= 12 * H; assert now - last < 48 * H, 'nessuna corsa'
old = json.load(open(f'{OUT}/index.json')) if os.path.exists(f'{OUT}/index.json') else {}; RUN = f'{last:%Y%m%d%H}'; D0 = now.replace(hour=0, minute=0, second=0, microsecond=0); log('corsa', RUN)
if old.get('run', '') >= RUN and old.get('d0') == f'{D0:%Y-%m-%d}' and not os.environ.get('RIFAI'): log('gia fatta'); sys.exit()
days = [D0 + k * 24 * H for k in (-1, 0, 1)]; lon = -180 + np.arange(3600) * .1; off = (np.round(lon / 45) * 3).astype(int)      # hours of the local time, in steps of three
MX = {d: np.full((1801, 3600), -999., np.float32) for d in days}; MN = {d: np.full((1801, 3600), 999., np.float32) for d in days}; CNT = {d: np.zeros(3600, int) for d in days}; IX = {}
def src(v):
    r = last
    if v - 3 * H < last: a = v - 3 * H; r = a.replace(hour=a.hour // 12 * 12)
    return r, int((v - r) / H)
def one(v):
    r, h = src(v); I = W.index(r, h); ps = {x['param'] for x in I}; o = []
    for k in 'xn':
        p = next((q for q in NM[k] if q in ps), '2t'); o.append(W.field(r, h, I, p))
    return v, o, p
V = sorted({d + k * 3 * H for d in days for k in range(-3, 13)}); log(len(V), 'passi')
with cf.ThreadPoolExecutor(4) as ex:
    for v, o, p in ex.map(one, V):
        if o[0] is None or o[1] is None: log('manca', v); continue
        if v == V[0]: log('campo', p)
        for d in days:
            loc = np.array([((v - d) / H)]) + off; c = (loc > 0) & (loc <= 24)
            if c.any(): MX[d][:, c] = np.maximum(MX[d][:, c], o[0][:, c]); MN[d][:, c] = np.minimum(MN[d][:, c], o[1][:, c]); CNT[d][c] += 1
assert all(c.min() >= 7 for c in CNT.values()), {str(d): int(c.min()) for d, c in CNT.items()}
keep = {f'{D0 + k * 24 * H:%Y-%m-%d}' for k in (-1, 0, 1)}
for f in os.listdir(OUT):
    if f.endswith('.webp') and f[:10] not in keep: os.remove(f'{OUT}/{f}')
S = {}
for a, b in zip(days[:-1], days[1:]):
    for k, M in (('x', MX), ('n', MN)):
        D = ndimage.gaussian_filter(M[b] - M[a], 1.4, mode=('nearest', 'wrap')); S[f'{b:%d}{k}'] = [round(float(q), 1) for q in np.percentile(D, (1, 50, 99))]
        for la, lo, nm in ((41.9, 12.5, 'Roma'), (45.5, 9.2, 'Milano'), (40.7, 16.6, 'Matera')): i, j = round((90 - la) * 10), round((lo + 180) * 10); log(f'{b:%d}', k, nm, round(float(M[a][i, j]) - 273.15, 1), '->', round(float(M[b][i, j]) - 273.15, 1))
        C = np.clip(np.round(D * 10) + 128, 1, 254).astype(np.uint8); P = np.concatenate([C[:1], C[:1], C], 0); P = np.concatenate([P[:, -2:], P, P[:, :2]], 1)
        for r in range(5):
            for c in range(9): Image.fromarray(P[r * 300:r * 300 + 304, c * 400:c * 400 + 404]).save(f'{OUT}/{b:%Y-%m-%d}_{k}_{r * 9 + c}.webp', lossless=True, quality=70, method=4)
json.dump({'v': 1, 'run': RUN, 'd0': f'{D0:%Y-%m-%d}', 'days': sorted({f[:10] for f in os.listdir(OUT) if f.endswith('.webp')}), 'k': 10, 'made': f'{now:%Y-%m-%dT%H:%MZ}'}, open(f'{OUT}/index.json', 'w')); open('/tmp/ieri_new', 'w').write('1'); log(S, sum(os.path.getsize(f'{OUT}/{f}') for f in os.listdir(OUT)) // 1024, 'KB')

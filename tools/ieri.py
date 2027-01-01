"""Now against yesterday: how much higher or lower the temperature is than at the same hour of the day before. The whole world at 0.1 degrees, every three hours, from ECMWF IFS (open data, CC BY 4.0), the same
model for both days, so that the error of a model is not taken for a change of the weather. Hours already gone = the first hours of the run nearest to them; the others = the last run.
Branch 'ieri', no history: t<YYYYMMDDHH of the hour, UTC>_<piece>.webp, grey, (difference in °C) x 10 + 128; 45 pieces of 40 x 30 degrees from 180 W and 90 N, each with 2 points more on every side; ora.json = the hours that are there.
The map is ieri.js: it takes the two hours around the moment and blends them.   python tools/ieri.py OUT"""
import os, re, sys, json, time, datetime as dt, concurrent.futures as cf
import numpy as np
from PIL import Image
from scipy import ndimage
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import fcw as W
UTC = dt.timezone.utc; H = dt.timedelta(hours=1); OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
def log(*a): print('[ieri]', *a, flush=True)
now = dt.datetime.now(UTC); last = now.replace(hour=now.hour // 12 * 12, minute=0, second=0, microsecond=0)
def there(r):
    for k in range(4 if now - r > 9 * H else 1):          # a run older than 9 hours exists: an empty answer is only a busy server
        if W.index(r, 60): return True
        time.sleep(20)
    return False
while not there(last): last -= 12 * H; assert now - last < 48 * H, 'nessuna corsa'
old = json.load(open(f'{OUT}/ora.json')) if os.path.exists(f'{OUT}/ora.json') else {}; RUN = f'{last:%Y%m%d%H}'; log('corsa', RUN)
if old.get('run', '') >= RUN and not os.environ.get('RIFAI'): log('gia fatta'); sys.exit()
t0 = now.replace(hour=now.hour // 3 * 3, minute=0, second=0, microsecond=0); V = [t0 + k * 3 * H for k in range(14)]      # from now to 39 hours ahead: until the next run, and the same for tomorrow
def src(v):
    r = last
    if v - 3 * H < last: a = v - 3 * H; r = a.replace(hour=a.hour // 12 * 12)
    return r, int((v - r) / H)
def one(v): r, h = src(v); return v, W.field(r, h, W.index(r, h), '2t')
with cf.ThreadPoolExecutor(4) as ex: T = dict(ex.map(one, sorted({v - k * H for v in V for k in (0, 24)})))
done = []
for v in V:
    a, b = T[v - 24 * H], T[v]
    if a is None or b is None: log('manca', v); continue
    D = ndimage.gaussian_filter(b - a, 1.2, mode=('nearest', 'wrap')); log(f'{v:%d %H}', [round(float(q), 1) for q in np.percentile(D, (1, 50, 99))], *(f'{nm} {float(a[i, j]) - 273.15:.1f} -> {float(b[i, j]) - 273.15:.1f}' for nm, i, j in (('Roma', 481, 1925), ('Milano', 445, 1892), ('Matera', 493, 1966))))
    C = np.clip(np.round(D * 10) + 128, 1, 254).astype(np.uint8); P = np.concatenate([C[:1], C[:1], C], 0); P = np.concatenate([P[:, -2:], P, P[:, :2]], 1)
    for r in range(5):
        for c in range(9): Image.fromarray(P[r * 300:r * 300 + 304, c * 400:c * 400 + 404]).save(f'{OUT}/t{v:%Y%m%d%H}_{r * 9 + c}.webp', lossless=True, quality=70, method=4)
    done.append(f'{v:%Y%m%d%H}')
assert len(done) >= 12 and done[0] == f'{t0:%Y%m%d%H}', done
for f in os.listdir(OUT):
    if re.match(r't\d{10}_', f) and f[1:11] not in done or re.match(r'\d{4}-', f) and f[:10] < f'{now:%Y-%m-%d}': os.remove(f'{OUT}/{f}')
json.dump({'v': 2, 'run': RUN, 't': done, 'k': 10, 'made': f'{now:%Y-%m-%dT%H:%MZ}'}, open(f'{OUT}/ora.json', 'w')); open('/tmp/ieri_new', 'w').write('1'); log(len(done), 'ore', sum(os.path.getsize(f'{OUT}/{f}') for f in os.listdir(OUT)) // 1024, 'KB')

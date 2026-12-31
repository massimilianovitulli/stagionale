"""10 m wind for the Deep Dive maps whose own data have none (tornado, dust, calima, sand, medicane): the moving streaks over them. Branch 'premw', one file per map.
GFS at 0.5 degrees (NOAA, public domain, open archive on AWS), only the bytes of U and V at 10 m. Nothing is asked to Open-Meteo.
Times and areas are read from data/premium.json: the step k of a file here is the step k of the map.   python tools/premw.py OUTDIR"""
import os, sys, json, datetime as dt
from zoneinfo import ZoneInfo
from concurrent.futures import ThreadPoolExecutor
import numpy as np, eccodes as E
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from nam_alto import get, B
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True); R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); D = json.load(open(f'{R}/data/premium.json')); UTC = dt.timezone.utc
KEYS = {'tornado': 1, 'tornado_n': 1, 'dust': 1, 'calima': 1, 'sabbia': 2, 'medicane': 2, 'tornado_us': 1}      # thinning of the half-degree grid
url = lambda r, h: f'{B}gfs.{r:%Y%m%d}/{r:%H}/atmos/gfs.t{r:%H}z.pgrb2.0p50.f{h:03d}'
now = dt.datetime.now(UTC); run = now.replace(minute=0, second=0, microsecond=0); run -= dt.timedelta(hours=run.hour % 6)
while get(url(run, 96) + '.idx') is None: run -= dt.timedelta(hours=6); assert (now - run).days < 3, 'nessuna corsa GFS'
print('corsa', run, flush=True); MEM = {}
def field(t):
    """U, V in m/s (361 x 720, from 90 N, from 0 E) at the time t, a multiple of three hours"""
    r = run if t >= run else t.replace(hour=t.hour - t.hour % 6); u = url(r, int((t - r).total_seconds() // 3600)); ix = get(u + '.idx')
    if not ix: return None
    L = [x.split(':') for x in ix.decode().split('\n') if x]; o = []
    for v in ('UGRD', 'VGRD'):
        i = next(k for k, q in enumerate(L) if q[3] == v and q[4] == '10 m above ground'); raw = get(u, {'Range': f'bytes={L[i][1]}-{int(L[i + 1][1]) - 1}'}); g = E.codes_new_from_message(raw); a = E.codes_get_values(g).reshape(E.codes_get(g, 'Nj'), E.codes_get(g, 'Ni')); E.codes_release(g); o.append(a)
    assert o[0].shape == (361, 720) and np.abs(o[0]).max() < 90; return o
def when(k):
    z = ZoneInfo('America/Chicago' if k == 'tornado_us' and US_LOCAL else 'Europe/Rome'); T = [dt.datetime.fromisoformat(x).replace(tzinfo=z).astimezone(UTC) + dt.timedelta(hours=1) for x in D['maps'][k].get('times', D['times'])]      # the middle of the three hours
    return [dt.datetime.fromtimestamp(round(t.timestamp() / 10800) * 10800, UTC) for t in T]
US_LOCAL = "'America/Chicago', US_TOR" in open(f'{R}/pipeline/premium.py').read(); W = {k: when(k) for k in KEYS if k in D['maps']}; A = sorted({t for T in W.values() for t in T})
with ThreadPoolExecutor(8) as ex: MEM = {t: f for t, f in zip(A, ex.map(field, A)) if f}
print(len(MEM), 'di', len(A), 'orari', flush=True); assert len(MEM) >= .9 * len(A)
for k, T in W.items():
    b, n = D['maps'][k]['box'], KEYS[k]; st = .5 * n; x0 = np.floor(b['x0'] / st) * st - st; y1 = np.ceil(b['y1'] / st) * st + st; nx = int(np.ceil((b['x0'] + b['nx'] * b['step'] - x0) / st)) + 2; ny = int(np.ceil((y1 - b['y1'] + b['ny'] * b['step']) / st)) + 2
    I, J = (np.round((90 - (y1 - np.arange(ny) * st)) / .5)).astype(int), (np.round((x0 + np.arange(nx) * st) / .5).astype(int)) % 720; g = lambda q: [np.round(MEM[t][q][np.ix_(I, J)].ravel() * 2).astype(int).tolist() if t in MEM else None for t in T]
    json.dump({'v': 1, 'run': f'{run:%Y-%m-%dT%HZ}', 'first': D['maps'][k].get('times', D['times'])[0], 'box': dict(x0=float(x0), y1=float(y1), nx=nx, ny=ny, step=st), 'k': .5, 'u': g(0), 'v': g(1)}, open(f'{OUT}/{k}.json', 'w'), separators=(',', ':')); print(k, nx, ny, os.path.getsize(f'{OUT}/{k}.json') // 1024, 'KB', flush=True)

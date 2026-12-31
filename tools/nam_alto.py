"""The annular mode (NAM) from the ground to the top of the stratosphere (1 hPa, about 48 km), 60 days back and 16 ahead, for the chart of the page Tendenze > Indici. Branch 'nam', file nam.json.
NAM = -(height of the polar cap 65-90 N, minus the ERA5 1991-2020 mean of the season) / (1.6 x standard deviation of the monthly means), as in pipeline/nam.py, which stops at 10 hPa and at 30 days.
Heights: GFS of 00 UTC at 1 degree (NOAA, public domain, open archive on AWS), only the bytes of the field wanted. The days already done are kept.
  python tools/nam_alto.py clim pipeline/static/nam_clim_alto.json      once: ERA5 monthly means at 1-7 hPa (Copernicus)
  python tools/nam_alto.py run OUTDIR"""
import os, sys, json, time, datetime as dt, urllib.request
from concurrent.futures import ThreadPoolExecutor
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ST = os.path.join(HERE, '..', 'pipeline', 'static'); UP = [7, 5, 3, 2, 1]; LEV = [1000, 925, 850, 700, 500, 300, 250, 200, 150, 100, 70, 50, 30, 20, 10] + UP
log = lambda *a: print('[nam alto]', *a, flush=True); B = 'https://noaa-gfs-bdp-pds.s3.amazonaws.com/'
def get(u, h=None):
    for k in range(4):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Foreclime/1.0', **(h or {})}), timeout=60).read()
        except urllib.error.HTTPError as e:
            if e.code in (403, 404): return None
        except Exception: pass
        time.sleep(2 + 3 * k)
    return None
def clim(out):
    import cdsapi, eccodes as E
    c = cdsapi.Client(url='https://cds.climate.copernicus.eu/api', key=os.environ['CDSAPI_KEY'], quiet=True); V = {}
    q = {'product_type': ['monthly_averaged_reanalysis'], 'variable': ['geopotential'], 'pressure_level': [str(l) for l in UP + [10]], 'year': [str(y) for y in range(1991, 2021)], 'month': [f'{m:02d}' for m in range(1, 13)], 'time': ['00:00'], 'area': [90, -180, 65, 180], 'grid': ['2.5', '2.5'], 'data_format': 'grib', 'download_format': 'unarchived'}
    for k in range(30):      # the queue of the account may be full of our other downloads
        try: c.retrieve('reanalysis-era5-pressure-levels-monthly-means', q, '/tmp/zu.grib'); break
        except Exception as e:
            log('attendo', k, str(e)[-160:].replace('\n', ' ')); time.sleep(60)
    else: raise SystemExit('climatologia non scaricata')
    with open('/tmp/zu.grib', 'rb') as f:
        while True:
            g = E.codes_grib_new_from_file(f)
            if g is None: break
            v, la = E.codes_get_values(g), E.codes_get_array(g, 'latitudes'); w = np.cos(np.radians(la)); d = E.codes_get(g, 'dataDate'); V[E.codes_get(g, 'level'), d // 10000, d // 100 % 100] = float((v * w).sum() / w.sum() / 9.80665); E.codes_release(g)
    old = json.load(open(f'{ST}/nam_clim.json')); o = {'levels': UP, 'mean': {}, 'std': {}}
    for l in UP + [10]:
        A = np.array([[V[l, y, m] for m in range(1, 13)] for y in range(1991, 2021)]); mu, sd = A.mean(0), A.std(0, ddof=1)
        if l == 10: log('prova a 10 hPa: scarto dalla media già in uso', np.round(mu - np.array(old['mean']['10']), 1).tolist(), 'rapporto std', np.round(sd / np.array(old['std']['10']), 2).tolist())
        else: o['mean'][str(l)], o['std'][str(l)] = np.round(mu, 1).tolist(), np.round(sd, 1).tolist()
    json.dump(o, open(out, 'w'), separators=(',', ':')); log({l: (o['mean'][str(l)][0], o['std'][str(l)][0]) for l in UP})
def caps(run, h):
    """{level: mean height of the polar cap} of one step, None if the file is not there"""
    import eccodes as E
    u = f'{B}gfs.{run:%Y%m%d}/{run:%H}/atmos/gfs.t{run:%H}z.pgrb2.1p00.f{h:03d}'; ix = get(u + '.idx')
    if not ix: return None
    L = [x.split(':') for x in ix.decode().split('\n') if x]; o = {}
    for i, q in enumerate(L):
        if q[3] != 'HGT' or not q[4].endswith(' mb'): continue
        l = float(q[4][:-3])
        if l not in LEV: continue
        e = int(L[i + 1][1]) - 1 if i + 1 < len(L) else ''; raw = get(u, {'Range': f'bytes={q[1]}-{e}'})
        if not raw: return None
        g = E.codes_new_from_message(raw); v, la = E.codes_get_values(g), E.codes_get_array(g, 'latitudes'); E.codes_release(g); k = la >= 65; w = np.cos(np.radians(la[k])); o[int(l)] = float((v[k] * w).sum() / w.sum())
    return o if len(o) == len(LEV) else None
def run(out):
    os.makedirs(out, exist_ok=True); p = f'{out}/caps.json'; K = json.load(open(p)) if os.path.exists(p) else {}; now = dt.datetime.now(dt.timezone.utc); r = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if caps(r, 384) is None: r -= dt.timedelta(days=1)
    past = [r - dt.timedelta(days=k) for k in range(60, -1, -1)]; miss = [d for d in past if f'{d:%Y-%m-%d}' not in K]
    with ThreadPoolExecutor(8) as ex:
        for d, c in zip(miss, ex.map(lambda d: caps(d, 0), miss)):
            if c: K[f'{d:%Y-%m-%d}'] = {str(l): round(v, 1) for l, v in c.items()}
        F = list(ex.map(lambda h: caps(r, h), range(24, 385, 24)))
    K = {d: K[d] for d in sorted(K)[-75:]}; json.dump(K, open(p, 'w'), separators=(',', ':')); C = [json.load(open(f'{ST}/{f}.json')) for f in ('nam_clim', 'nam_clim_alto') if os.path.exists(f'{ST}/{f}.json')]; LV = [l for l in LEV if any(str(l) in c['mean'] for c in C)];   # without the means above 10 hPa the chart stops there mids = [15 + 30.4 * m for m in range(12)]; X = [mids[-1] - 365] + mids + [mids[0] + 365]
    D = [(d, K.get(f'{d:%Y-%m-%d}')) for d in past] + [(r + dt.timedelta(days=i + 1), {str(l): v for l, v in c.items()} if c else None) for i, c in enumerate(F)]; nam = []
    for l in LV:
        c = next(q for q in C if str(l) in q['mean']); at = lambda k, n: np.interp(n, X, [c[k][str(l)][-1]] + c[k][str(l)] + [c[k][str(l)][0]])
        nam.append([None if v is None else round(-(v[str(l)] - at('mean', n)) / max(1.6 * at('std', n), 1), 2) for d, v in D for n in (d.timetuple().tm_yday,)])
    json.dump({'v': 2, 'updated': f'{r:%Y-%m-%d}', 'made': int(time.time()), 'days': [f'{d:%Y-%m-%d}' for d, _ in D], 'today': 60, 'levels': LV, 'nam': nam, 'credits': 'NAM: altezza della calotta polare da GFS (NOAA), standardizzata con ERA5 1991–2020 (Copernicus)'}, open(f'{out}/nam.json', 'w'), separators=(',', ':'))
    log(r, 'giorni passati', sum(v is not None for _, v in D[:61]), 'previsti', sum(v is not None for _, v in D[61:]), {l: nam[LV.index(l)][60] for l in (1000, 100, 10)}, 'tra 15 giorni', {l: nam[LV.index(l)][-1] for l in (100, 10)})
if __name__ == '__main__': clim(sys.argv[2]) if sys.argv[1] == 'clim' else run(sys.argv[2])

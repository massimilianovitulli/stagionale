"""Season Weatherz – data download (Open-Meteo for ECMWF EC46/SEAS5, NOAA CPC indices, ERA5 archive). Cached in pipeline/raw/."""
import os, json, time, urllib.request, urllib.error, urllib.parse
HERE = os.path.dirname(os.path.abspath(__file__)); RAW = os.path.join(HERE, 'raw'); os.makedirs(RAW, exist_ok=True)
UA = {'User-Agent': 'season-weatherz/1.0 (https://massimilianovitulli.github.io/stagionale/)'}
def get(url, tries=4, timeout=120):
    for k in range(tries):
        t0 = time.time()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                b = r.read(); print(f'  [get] {len(b) // 1024} kB in {time.time() - t0:.1f}s', flush=True); return b
        except urllib.error.HTTPError as e:
            msg = e.read()[:300].decode('utf-8', 'replace')
            print(f'  [get] HTTP {e.code} dopo {time.time() - t0:.0f}s: {msg[:200]}', flush=True)
            if e.code in (400, 404): raise RuntimeError(f'HTTP {e.code} {msg} :: {url[:200]}')
            time.sleep(30 * (k + 1))
        except Exception as e:
            print(f'  [get] errore {type(e).__name__} dopo {time.time() - t0:.0f}s: {e}', flush=True)
            time.sleep(15 * (k + 1))
    raise RuntimeError('download fallito: ' + url[:200])
def cached(name, fn):
    p = os.path.join(RAW, name)
    if os.path.exists(p): return json.load(open(p))
    d = fn(); json.dump(d, open(p, 'w')); return d
def om_points(base, pts, params, batch=150, pause=4):
    """Query an Open-Meteo endpoint for many points; returns list of JSON objects (one per point)."""
    out = []
    print(f'[fetch] {base.split("/")[2]} {list(params)[:2]} punti={len(pts)} lotti={(len(pts) + batch - 1) // batch}', flush=True)
    for i in range(0, len(pts), batch):
        b = pts[i:i + batch]
        q = dict(params, latitude=','.join(f'{y:.3f}' for x, y in b), longitude=','.join(f'{x:.3f}' for x, y in b))
        d = json.loads(get(base + '?' + urllib.parse.urlencode(q)))
        out += d if isinstance(d, list) else [d]
        time.sleep(pause)
    return out
SEAS = 'https://seasonal-api.open-meteo.com/v1/seasonal'
ENS = 'https://ensemble-api.open-meteo.com/v1/ensemble'
def anomalies(pts):
    v = 'temperature_2m_anomaly,precipitation_anomaly,pressure_msl_anomaly'
    return dict(weekly=om_points(SEAS, pts, {'weekly': v}), monthly=om_points(SEAS, pts, {'monthly': v}))
def members_ec46(pts):
    try:
        return om_points(ENS, pts, {'models': 'ecmwf_ec46', 'daily': 'temperature_2m_mean,pressure_msl_mean', 'forecast_days': 36}, batch=25, pause=8)
    except RuntimeError as e:
        print('EC46 con pressione non disponibile, solo temperatura:', e)
        return om_points(ENS, pts, {'models': 'ecmwf_ec46', 'daily': 'temperature_2m_mean', 'forecast_days': 36}, batch=25, pause=8)
def members_seas5(pts):
    try:
        return om_points(SEAS, pts, {'daily': 'temperature_2m_mean,pressure_msl_mean', 'forecast_days': 100}, batch=25, pause=8)
    except RuntimeError as e:
        print('SEAS5 giornaliero con pressione non disponibile:', e)
        return om_points(SEAS, pts, {'daily': 'temperature_2m_max', 'forecast_days': 100}, batch=25, pause=8)
def cpc():
    out = {}
    for k, u in {'nao_obs': 'https://ftp.cpc.ncep.noaa.gov/cwlinks/norm.daily.nao.cdas.z500.19500101_current.csv',
                 'ao_obs': 'https://ftp.cpc.ncep.noaa.gov/cwlinks/norm.daily.ao.cdas.z1000.19500101_current.csv',
                 'ao_fc': 'https://ftp.cpc.ncep.noaa.gov/cwlinks/norm.daily.ao.gefs.z1000.120days.csv',
                 'nao_fc': 'https://ftp.cpc.ncep.noaa.gov/cwlinks/norm.daily.nao.gefs.z500.120days.csv',
                 'oni': 'https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt'}.items():
        try: out[k] = get(u).decode('utf-8', 'replace')
        except Exception as e: print('CPC', k, 'non disponibile:', e); out[k] = None
    return out
def era5(pts, start, end, var='temperature_2m_max'):
    return om_points('https://archive-api.open-meteo.com/v1/archive', pts, {'start_date': start, 'end_date': end, 'daily': var}, batch=50, pause=6)

"""Foreclime – data download (Open-Meteo for ECMWF EC46/SEAS5, NOAA CPC indices, ERA5 archive). Cached in pipeline/raw/."""
import os, json, time, urllib.request, urllib.error, urllib.parse
HERE = os.path.dirname(os.path.abspath(__file__)); RAW = os.path.join(HERE, 'raw'); os.makedirs(RAW, exist_ok=True)
UA = {'User-Agent': 'foreclime/1.0 (https://foreclime.com/)'}
def get(url, tries=4, timeout=120):
    for k in range(tries):
        t0 = time.time()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                b = r.read(); print(f'  [get] {len(b) // 1024} kB in {time.time() - t0:.1f}s', flush=True); return b
        except urllib.error.HTTPError as e:
            msg = e.read()[:300].decode('utf-8', 'replace')
            print(f'  [get] HTTP {e.code} dopo {time.time() - t0:.0f}s: {msg[:200]}', flush=True)
            if e.code in (400, 401, 403, 404): raise RuntimeError(f'HTTP {e.code} {msg} :: {url[:200]}')
            time.sleep(30 * (k + 1))
        except Exception as e:
            print(f'  [get] errore {type(e).__name__} dopo {time.time() - t0:.0f}s: {e}', flush=True)
            time.sleep(15 * (k + 1))
    raise RuntimeError('download fallito: ' + url[:200])
def cached(name, fn):
    p = os.path.join(RAW, name)
    if os.path.exists(p): return json.load(open(p))
    t0 = TOTAL[0] if 'TOTAL' in globals() else 0
    d = fn(); json.dump(d, open(p, 'w'))
    if 'TOTAL' in globals(): print(f'[budget] {name}: {TOTAL[0] - t0:.0f} chiamate', flush=True)
    return d
_BUDGET = []   # (time, weight) of recent requests: free limits are 600 calls/minute, 5000/hour, 10000/day
TOTAL = [0.0]
def _pace(w, per_min=420, per_hour=4600):
    while True:
        now = time.time(); _BUDGET[:] = [(t, x) for t, x in _BUDGET if now - t < 3700]
        m = sum(x for t, x in _BUDGET if now - t < 61); h = sum(x for t, x in _BUDGET)
        if (m + w <= per_min and h + w <= per_hour) or not _BUDGET: break
        if h + w > per_hour and m + w <= per_min: print(f'  [pace] limite orario: attendo ({h:.0f} chiamate nell\'ultima ora)', flush=True); time.sleep(60)
        else: time.sleep(5)
    _BUDGET.append((time.time(), w)); TOTAL[0] += w
def om_points(base, pts, params, batch=150, pause=1, weight=1.0, timeout=120):
    """Query an Open-Meteo endpoint for many points; returns list of JSON objects (one per point).
    weight = estimated API calls per location (Open-Meteo counts many variables/members/days as several calls)."""
    out = []
    batch = max(1, min(batch, int(380 // max(weight, 0.01))))
    print(f'[fetch] {base.split("/")[2]} {list(params)[:2]} punti={len(pts)} lotti={(len(pts) + batch - 1) // batch}', flush=True)
    for i in range(0, len(pts), batch):
        b = pts[i:i + batch]
        q = dict(params, latitude=','.join(f'{y:.3f}' for x, y in b), longitude=','.join(f'{x:.3f}' for x, y in b))
        _pace(len(b) * weight)
        d = json.loads(get(base + '?' + urllib.parse.urlencode(q), timeout=timeout))
        out += d if isinstance(d, list) else [d]
        time.sleep(pause)
    return out
SEAS = 'https://seasonal-api.open-meteo.com/v1/seasonal'
ENS = 'https://ensemble-api.open-meteo.com/v1/ensemble'
def anomalies(pts, part=None):
    v = 'temperature_2m_anomaly,precipitation_anomaly,pressure_msl_anomaly'
    if part: return om_points(SEAS, pts, {part: v}, weight=1.0)
    return dict(weekly=om_points(SEAS, pts, {'weekly': v}, weight=1.0), monthly=om_points(SEAS, pts, {'monthly': v}, weight=1.0))
# ---- kept between daily runs (actions/cache on pipeline/keep): what changes only with the monthly SEAS5 run
KEEP = os.path.join(HERE, 'keep'); os.makedirs(KEEP, exist_ok=True)
def seas5_month(today):   # the SEAS5 run in use: it starts on the 1st and is published around the 5th; from the 7th the new one is surely out
    import datetime as dt_
    return (today - dt_.timedelta(days=6)).strftime('%Y-%m')
def kept(name, valid, fn):
    """a download reused while valid(meta) is true; meta = what the stored copy covers"""
    p = os.path.join(KEEP, name + '.json')
    try:
        c = json.load(open(p))
        if valid(c['meta']): print(f'[keep] {name}: riuso la copia {c["meta"]}', flush=True); return c['data']
    except Exception: pass
    meta, data = fn(); json.dump({'meta': meta, 'data': data}, open(p, 'w')); print(f'[keep] {name}: nuova copia {meta}', flush=True); return data
def extra(pts):
    """SEAS5 monthly soil moisture (7–28 cm) and cloud cover, EC46 weekly cloud cover: one light call per point (coarse subset of the grid).
    Optional: never stops the run."""
    tries = [{'monthly': 'soil_moisture_7_to_28cm_anomaly,soil_moisture_7_to_28cm_mean,cloud_cover_anomaly', 'weekly': 'cloud_cover_anomaly'},
             {'monthly': 'soil_moisture_7_to_28cm_anomaly,cloud_cover_anomaly', 'weekly': 'cloud_cover_anomaly'},
             {'monthly': 'soil_moisture_7_to_28cm_anomaly'}]
    for q in tries:
        try: return om_points(SEAS, pts, q, weight=1.0)
        except Exception as e: print('suolo/nuvole non disponibili con', q, str(e)[:120])
    return None
def _w(nvar, members, days): return max(1.0, nvar * members / 10 * days / 14)
def members_ec46(pts):
    try:
        return om_points(ENS, pts, {'models': 'ecmwf_ec46', 'daily': 'temperature_2m_mean,pressure_msl_mean,precipitation_sum', 'forecast_days': 36}, weight=_w(3, 51, 36))
    except RuntimeError as e:
        print('EC46 con pioggia non disponibile:', e)
    try:
        return om_points(ENS, pts, {'models': 'ecmwf_ec46', 'daily': 'temperature_2m_mean,pressure_msl_mean', 'forecast_days': 36}, weight=_w(2, 51, 36))
    except RuntimeError as e:
        print('EC46 con pressione non disponibile, solo temperatura:', e)
        return om_points(ENS, pts, {'models': 'ecmwf_ec46', 'daily': 'temperature_2m_mean', 'forecast_days': 36}, weight=_w(1, 51, 36))
def members_seas5(pts, start, end):
    days = (end - start).days + 1
    for daily in ('temperature_2m_mean,pressure_msl_mean,precipitation_sum', 'temperature_2m_mean,pressure_msl_mean', 'temperature_2m_mean', 'temperature_2m_max'):
        try:
            return om_points(SEAS, pts, {'daily': daily, 'start_date': start.isoformat(), 'end_date': end.isoformat()}, weight=_w(daily.count(',') + 1, 51, days))
        except RuntimeError as e:
            print('SEAS5 giornaliero', daily, 'non disponibile:', e)
    raise RuntimeError('SEAS5 non disponibile')
def members_6h(pts):
    """six-hourly values of real members for the two halves of the day in the spaghetti: rain of EC46 (26 days), 850 hPa temperature of the ECMWF ensemble (15 days) and of GEFS (26 days). Each one is optional"""
    out = {}
    for k, m, v, d, n in (('p', 'ecmwf_ec46', 'precipitation', 26, 51), ('e', 'ecmwf_ifs025_ensemble', 'temperature_850hPa', 15, 51), ('g', 'ncep_gefs05', 'temperature_850hPa', 26, 31)):
        try: out[k] = om_points(ENS, pts, {'models': m, 'hourly': v, 'forecast_days': d, 'temporal_resolution': 'hourly_6', 'timezone': 'GMT'}, weight=_w(1, n, d))
        except Exception as e: print('dati a 6 ore non disponibili:', m, str(e)[:120], flush=True)
    return out
def profile_850(pts):
    """ECMWF IFS (deterministic, 15 days): hourly 2 m and 850 hPa temperature at the spaghetti points -> the 2 m - 850 hPa difference of the coming days"""
    return om_points('https://api.open-meteo.com/v1/forecast', pts, {'models': 'ecmwf_ifs025', 'hourly': 'temperature_2m,temperature_850hPa', 'forecast_days': 15}, weight=2)
def cpc():
    out = {}
    for k, u in {'nao_obs': 'https://ftp.cpc.ncep.noaa.gov/cwlinks/norm.daily.nao.cdas.z500.19500101_current.csv',
                 'ao_obs': 'https://ftp.cpc.ncep.noaa.gov/cwlinks/norm.daily.ao.cdas.z1000.19500101_current.csv',
                 'ao_fc': 'https://ftp.cpc.ncep.noaa.gov/cwlinks/norm.daily.ao.gefs.z1000.120days.csv',
                 'nao_fc': 'https://ftp.cpc.ncep.noaa.gov/cwlinks/norm.daily.nao.gefs.z500.120days.csv',
                 'oni': 'https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt',
                 'pna_obs': 'https://ftp.cpc.ncep.noaa.gov/cwlinks/norm.daily.pna.cdas.z500.19500101_current.csv',
                 'pna_fc': 'https://ftp.cpc.ncep.noaa.gov/cwlinks/norm.daily.pna.gefs.z500.120days.csv',
                 'tele': 'https://ftp.cpc.ncep.noaa.gov/wd52dg/data/indices/tele_index.nh',
                 'qbo': 'https://www.cpc.ncep.noaa.gov/data/indices/qbo.u30.index',
                 'nino_wk': 'https://www.cpc.ncep.noaa.gov/data/indices/wksst9120.for',
                 'mjo': 'https://psl.noaa.gov/mjo/mjoindex/omi.1x.txt',
                 'pdo': 'https://www.ncei.noaa.gov/pub/data/cmb/ersst/v5/index/ersst.v5.pdo.dat',
                 'snow_eu': 'https://climate.rutgers.edu/snowcover/files/wkcov.eurasia.txt'}.items():
        try: out[k] = get(u).decode('utf-8', 'replace')
        except Exception as e: print('CPC', k, 'non disponibile:', e); out[k] = None
    return out
def era5(pts, start, end, var='temperature_2m_max'):
    import datetime as _dt
    days = (_dt.date.fromisoformat(end) - _dt.date.fromisoformat(start)).days + 1
    return om_points('https://archive-api.open-meteo.com/v1/archive', pts, {'start_date': start, 'end_date': end, 'daily': var},
                     batch=30 if days < 60 else 1, weight=max(1.0, days / 14 / 10), timeout=40 if days < 60 else 120)      # one point a request meant 220 requests, and the server leaves one in six hanging (1 Jan 2027: the whole run lost)

def heatflux():
    """Eddy heat flux v'T' at 100 hPa, 45-75N (K m/s), from GFS (Open-Meteo pressure levels): daily values for 16 days.
    It is the upward push of planetary waves into the stratosphere, i.e. the driver of the Brewer-Dobson circulation."""
    import math
    lats = (45, 55, 65, 75); pts = [(lon, la) for la in lats for lon in range(-180, 180, 10)]
    res = om_points('https://api.open-meteo.com/v1/gfs', pts, {'hourly': 'temperature_100hPa,wind_speed_100hPa,wind_direction_100hPa', 'forecast_days': 16, 'wind_speed_unit': 'ms'}, weight=3)
    times = res[0]['hourly']['time']; out = {}
    for ti in range(0, len(times), 6):                                     # every 6 hours
        tot, wt = 0.0, 0.0
        for la in lats:
            V, T = [], []
            for (lon, la2), r in zip(pts, res):
                if la2 != la: continue
                h = r['hourly']; s, d, t = h['wind_speed_100hPa'][ti], h['wind_direction_100hPa'][ti], h['temperature_100hPa'][ti]
                if s is None or d is None or t is None: continue
                V.append(-s * math.cos(math.radians(d))); T.append(t)
            if len(V) < 30: continue
            mv, mt = sum(V) / len(V), sum(T) / len(T); cov = sum((v - mv) * (t - mt) for v, t in zip(V, T)) / len(V)
            w = math.cos(math.radians(la)); tot += w * cov; wt += w
        if wt: out.setdefault(times[ti][:10], []).append(tot / wt)
    return {k: round(sum(v) / len(v), 1) for k, v in sorted(out.items()) if len(v) >= 3}
def iod():
    """Indian Ocean Dipole from the latest daily NOAA OISST anomaly: west box (10S-10N, 50-70E) minus east box (10S-0, 90-110E)"""
    import csv, io as _io
    for base, ds, zl in (('https://upwell.pfeg.noaa.gov/erddap/griddap/', 'ncdcOisst21NrtAgg_LonPM180', True), ('https://coastwatch.pfeg.noaa.gov/erddap/griddap/', 'ncdcOisst21NrtAgg_LonPM180', True),
                         ('https://erddap.aoml.noaa.gov/hdb/erddap/griddap/', 'SST_OI_DAILY_1981_PRESENT_ML', False)):
      for tt in ('(last)', '(last-1)'):
        try:
            q = f'anom[{tt}]' + ('[(0.0)]' if zl else '') + '[(-10.0):2:(10.0)][(50.0):2:(110.0)]'
            rr = list(csv.reader(_io.StringIO(get(base + ds + '.csv?' + q, tries=2).decode())))
            import datetime as _d
            if (_d.date.today() - _d.date.fromisoformat(rr[2][0][:10])).days > 10: print('IOD', base.split('/')[2], 'fermo al', rr[2][0][:10]); break
            h = rr[0]; il, io_, ia = h.index('latitude'), h.index('longitude'), h.index('anom'); W, E = [], []
            for r in rr[2:]:
                try: y, x, a = float(r[il]), float(r[io_]), float(r[ia])
                except ValueError: continue
                x = x - 360 if x > 180 else x
                if 50 <= x <= 70: W.append(a)
                elif 90 <= x <= 110 and y <= 0: E.append(a)
            v = sum(W) / len(W) - sum(E) / len(E) if W and E else float('nan')
            if v == v: return {'date': rr[2][0][:10], 'v': round(v, 2)}
        except Exception as e: print('IOD', base.split('/')[2], 'non disponibile:', str(e)[:100])
    return None
BLK_LONS = list(range(-60, 81, 5))
def blocking():
    """Atmospheric blocking (Tibaldi-Molteni 1990) at 500 hPa from GFS and ECMWF IFS (Open-Meteo), daily at 12 UTC for about 15 days.
    A longitude is blocked when, for one of the shifts d = -4, 0, +4 degrees, the height gradient between 40N and 60N is reversed
    (GHGS > 0) and the one between 60N and 80N is strongly negative (GHGN < -10 m per degree)."""
    lats = (36, 40, 44, 56, 60, 64, 76, 80, 84); pts = [(lon, la) for la in lats for lon in BLK_LONS]; out = {'lons': BLK_LONS}
    for name, url, nd in (('gfs', 'https://api.open-meteo.com/v1/gfs', 16), ('ecmwf', 'https://api.open-meteo.com/v1/ecmwf', 15)):
        try:
            res = om_points(url, pts, {'hourly': 'geopotential_height_500hPa', 'forecast_days': nd}, weight=1.5)
            times = res[0]['hourly']['time']; Z = {(lon, la): r['hourly']['geopotential_height_500hPa'] for (lon, la), r in zip(pts, res)}
            days, rows = [], []
            for ti, t in enumerate(times):
                if not t.endswith('12:00'): continue
                row = []
                for lon in BLK_LONS:
                    b = 0
                    for d in (-4, 0, 4):
                        zs, z0, zn = Z[(lon, 40 + d)][ti], Z[(lon, 60 + d)][ti], Z[(lon, 80 + d)][ti]
                        if None in (zs, z0, zn): continue
                        if (z0 - zs) / 20 > 0 and (zn - z0) / 20 < -10: b = 1; break
                    row.append(b)
                days.append(t[:10]); rows.append(row)
            out[name] = {'days': days, 'b': rows}; print('[fetch] blocchi', name, len(days), 'giorni', flush=True)
        except Exception as e: print('[fetch] blocchi', name, 'non disponibili:', e, flush=True)
    return out
def vortex():
    """Zonal-mean zonal wind at 60N, 10 hPa, from GFS (Open-Meteo pressure levels): daily values for 16 days."""
    pts = [(lon, 60.0) for lon in range(-180, 180, 30)]
    res = om_points('https://api.open-meteo.com/v1/gfs', pts, {'hourly': 'wind_speed_10hPa,wind_direction_10hPa', 'forecast_days': 16, 'wind_speed_unit': 'ms'}, weight=3)
    import math
    days = {}
    for r in res:
        h = r['hourly']
        for t, s, d in zip(h['time'], h['wind_speed_10hPa'], h['wind_direction_10hPa']):
            if s is None or d is None: continue
            u = -s * math.sin(math.radians(d)); days.setdefault(t[:10], []).append(u)
    return {k: sum(v) / len(v) for k, v in sorted(days.items()) if len(v) > 50}

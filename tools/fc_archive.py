"""Daily archive of medium-range forecasts (days 1-16) from several models, to learn later how often each model's extremes come true.
Writes <dir>/YYYY-MM-DD_HH.json: {city: {model: {t850: [...], tmax: [...], tmin: [...], prec: [...]}}, plus ensemble mean and 10th/90th percentile}.
Source: Open-Meteo forecast and ensemble APIs."""
import sys, os, json, time, datetime as dt, urllib.request, urllib.parse
import numpy as np
OUT = sys.argv[1] if len(sys.argv) > 1 else '.'
CITIES = [('Milano', 45.46, 9.19), ('Torino', 45.07, 7.69), ('Genova', 44.41, 8.93), ('Aosta', 45.74, 7.32), ('Trento', 46.07, 11.12), ('Bolzano', 46.5, 11.35), ('Venezia', 45.44, 12.33),
          ('Trieste', 45.65, 13.77), ('Udine', 46.06, 13.23), ('Bologna', 44.49, 11.34), ('Rimini', 44.06, 12.57), ('Firenze', 43.77, 11.25), ('Ancona', 43.62, 13.52), ('Perugia', 43.11, 12.39),
          ('Pescara', 42.46, 14.21), ('L\'Aquila', 42.35, 13.4), ('Roma', 41.9, 12.5), ('Campobasso', 41.56, 14.66), ('Napoli', 40.85, 14.27), ('Ottati', 40.46, 15.31), ('Bari', 41.12, 16.87),
          ('Lecce', 40.35, 18.17), ('Potenza', 40.64, 15.8), ('Cosenza', 39.3, 16.25), ('Reggio Calabria', 38.11, 15.65), ('Palermo', 38.12, 13.36), ('Catania', 37.5, 15.09),
          ('Cagliari', 39.22, 9.11), ('Sassari', 40.73, 8.56), ('Cuneo', 44.39, 7.55), ('Parigi', 48.86, 2.35), ('Lione', 45.76, 4.85), ('Marsiglia', 43.3, 5.37), ('Madrid', 40.42, -3.7),
          ('Barcellona', 41.39, 2.17), ('Valencia', 39.47, -0.38), ('Londra', 51.51, -0.13), ('Berlino', 52.52, 13.4), ('Monaco di Baviera', 48.14, 11.58), ('Vienna', 48.21, 16.37),
          ('Zurigo', 47.38, 8.54), ('Lubiana', 46.06, 14.51), ('Zagabria', 45.81, 15.98), ('Atene', 37.98, 23.73)]
DET = ['gfs_seamless', 'ecmwf_ifs025', 'ukmo_global_deterministic_10km', 'icon_global', 'gem_global']
ENS = ['gfs025', 'gfs05', 'ecmwf_ifs025']   # GFS ensemble: 0.25° for the surface, 0.5° for 850 hPa
def get(base, q):
    for k in range(5):
        try: return json.loads(urllib.request.urlopen(base + '?' + urllib.parse.urlencode(q), timeout=180).read())
        except Exception as e: print('  riprovo', str(e)[:120], flush=True); time.sleep(20 * (k + 1))
    return None
lat = ','.join(str(c[1]) for c in CITIES); lon = ','.join(str(c[2]) for c in CITIES)
def daily_from_hourly(h, key):
    t = h['time']; v = h.get(key) or []; d = {}
    for ti, x in zip(t, v):
        if x is not None: d.setdefault(ti[:10], []).append(x)
    days = sorted(d); return days, [round(float(np.mean(d[k])), 1) for k in days]
res = {c[0]: {} for c in CITIES}
for m in DET:
    r = get('https://api.open-meteo.com/v1/forecast', dict(latitude=lat, longitude=lon, models=m, forecast_days=16, timezone='Europe/Rome',
                                                         daily='temperature_2m_max,temperature_2m_min,precipitation_sum', hourly='temperature_850hPa'))
    if not r: print(m, 'non disponibile'); continue
    r = r if isinstance(r, list) else [r]
    for c, x in zip(CITIES, r):
        dd = x['daily']; days, t850 = daily_from_hourly(x['hourly'], 'temperature_850hPa')
        res[c[0]][m] = dict(days=dd['time'], tmax=dd['temperature_2m_max'], tmin=dd['temperature_2m_min'], prec=dd['precipitation_sum'], t850=t850)
    print(m, 'ok', flush=True); time.sleep(3)
for m in ENS:
    r = get('https://ensemble-api.open-meteo.com/v1/ensemble', dict(latitude=lat, longitude=lon, models=m, forecast_days=16, timezone='Europe/Rome', hourly='temperature_850hPa,temperature_2m,precipitation'))
    if not r: print(m, 'ensemble non disponibile'); continue
    r = r if isinstance(r, list) else [r]
    for c, x in zip(CITIES, r):
        h = x['hourly']; out = {}
        for var in ('temperature_850hPa', 'temperature_2m', 'precipitation'):
            keys = [k for k in h if k == var or k.startswith(var + '_member')]
            M = []
            for k in keys:
                days, d = daily_from_hourly(h, k)
                if var == 'precipitation': d = [round(v * 24, 1) for v in d]      # mean hourly rate x 24 = daily total
                M.append(d)
            n = min(len(a) for a in M) if M else 0; A = np.array([a[:n] for a in M], float) if n else np.zeros((0, 0))
            if n: out[var] = dict(mean=np.round(A.mean(0), 1).tolist(), p10=np.round(np.percentile(A, 10, 0), 1).tolist(), p90=np.round(np.percentile(A, 90, 0), 1).tolist(), members=len(M))
        out['days'] = days; res[c[0]]['ens_' + m] = out
    print(m, 'ensemble ok', flush=True); time.sleep(3)
now = dt.datetime.utcnow(); fn = os.path.join(OUT, now.strftime('%Y-%m-%d_%H') + '.json')
json.dump({'run': now.strftime('%Y-%m-%dT%H:%MZ'), 'cities': [[c[0], c[1], c[2]] for c in CITIES], 'fc': res}, open(fn, 'w'), separators=(',', ':'))
print('archivio scritto', fn, os.path.getsize(fn) // 1024, 'kB')

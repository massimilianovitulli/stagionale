"""Find strong past events for the premium example cases (one-off helper): prints the top dates per map."""
import json, urllib.request, urllib.parse, numpy as np, time
def get(u):
    for k in range(5):
        try: return json.loads(urllib.request.urlopen(u, timeout=600).read())
        except Exception as e: print('retry', e, flush=True); time.sleep(20 * (k + 1))
def arch(lat, lon, v, a='2010-01-01', b='2025-12-31'):
    return get('https://archive-api.open-meteo.com/v1/archive?' + urllib.parse.urlencode(dict(latitude=lat, longitude=lon, start_date=a, end_date=b, daily=v, timezone='Europe/Rome', models='era5')))['daily']
def dirin(d, a, b): return (d >= a) & (d <= b) if a < b else (d >= a) | (d <= b)
def top(name, D, score, mask, extra, k=10):
    s = np.where(mask, score, -1); idx = np.argsort(-s)[:60]; out = []
    for i in idx:
        if s[i] < 0 or any(abs(i - j) < 4 for j in out): continue
        out.append(i)
        if len(out) >= k: break
    print('==', name); [print('  ', D['time'][i], round(float(s[i]), 1), extra(i)) for i in out]
if __name__ == '__main__':
    V = 'wind_gusts_10m_max,wind_direction_10m_dominant,temperature_2m_max'
    for nm, lat, lon, a, b in [('maestrale Alghero', 40.56, 8.32, 280, 340), ('maestrale Capo Carbonara', 39.1, 9.52, 280, 340), ('bora Trieste', 45.65, 13.77, 30, 100)]:
        D = arch(lat, lon, V); g = np.array(D['wind_gusts_10m_max'], float); d = np.array(D['wind_direction_10m_dominant'], float)
        top(nm, D, g, dirin(d, a, b), lambda i: f"dir {D['wind_direction_10m_dominant'][i]}")
    D = arch(42.46, 14.21, V); t = np.array(D['temperature_2m_max'], float); d = np.array(D['wind_direction_10m_dominant'], float); m = np.array([int(x[5:7]) for x in D['time']])
    top('garbino Pescara (nov-mar, Tmax)', D, t, dirin(d, 190, 280) & np.isin(m, [11, 12, 1, 2, 3]), lambda i: f"dir {D['wind_direction_10m_dominant'][i]} raffica {D['wind_gusts_10m_max'][i]}")
    AQ = 'https://air-quality-api.open-meteo.com/v1/air-quality?'
    for nm, lat, lon, a in [('sabbia Catania', 37.5, 15.09, '2013-01-01'), ('sabbia Palermo', 38.12, 13.36, '2013-01-01'), ('sabbia Roma', 41.9, 12.5, '2013-01-01'), ('calima Las Palmas', 28.12, -15.42, '2022-08-01'), ('calima Madrid', 40.42, -3.7, '2013-01-01')]:
        H = get(AQ + urllib.parse.urlencode(dict(latitude=lat, longitude=lon, hourly='dust', start_date=a, end_date='2026-12-15', timezone='UTC')))
        if not H or 'hourly' not in H: print('==', nm, 'nessun dato', str(H)[:200]); continue
        v = np.array([np.nan if x is None else x for x in H['hourly']['dust']], float); n = len(v) // 24; dm = np.nanmax(v[:n * 24].reshape(n, 24), 1)
        D = {'time': H['hourly']['time'][::24][:n]}; print('  primi dati', D['time'][int(np.argmax(np.isfinite(dm)))])
        top(nm, D, np.nan_to_num(dm, nan=-1), np.isfinite(dm), lambda i: 'µg/m³')
    
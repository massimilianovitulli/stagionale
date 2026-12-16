"""One-off: example cases for the premium maps, chosen automatically in past seasons (historical forecasts) -> data/premium_ex.json"""
import os, sys, json, datetime as dt, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'pipeline'))
import fetch as F, premium
premium.OUT = '/tmp/premium_case.json'
H = 'https://historical-forecast-api.open-meteo.com/v1/forecast'
def daily(pts, a, b, v):
    return F.om_points(H, pts, {'daily': v, 'start_date': a, 'end_date': b, 'timezone': 'Europe/Rome'}, weight=2.0)
def best(pts, a, b, v, score):
    res = daily(pts, a, b, v); t = res[0]['daily']['time']
    sc = np.zeros(len(t))
    for r in res:
        d = {k: np.array([np.nan if x is None else x for x in r['daily'][k]], float) for k in v.split(',')}
        sc += np.nan_to_num(score(d))
    i = int(np.argmax(sc)); print(v.split(',')[0], 'giorno migliore', t[i], 'punteggio', round(float(sc[i]), 1), flush=True); return dt.date.fromisoformat(t[i]) - dt.timedelta(days=1)
CASES = {
    'foehn': ([(7.69, 45.07), (7.55, 44.39), (8.62, 44.91), (7.32, 45.74), (8.0, 45.5)], '2025-12-01', '2026-11-30', 'wind_gusts_10m_max,wind_direction_10m_dominant,relative_humidity_2m_min',
              lambda d: ((d['wind_direction_10m_dominant'] % 360 > 290) | (d['wind_direction_10m_dominant'] % 360 < 40)) * d['wind_gusts_10m_max'] * (d['relative_humidity_2m_min'] < 35)),
    'garbino': ([(13.52, 43.62), (14.21, 42.46), (12.57, 44.06), (16.87, 41.12), (15.54, 41.46)], '2025-09-01', '2026-11-30', 'wind_gusts_10m_max,wind_direction_10m_dominant,relative_humidity_2m_min,temperature_2m_max',
                lambda d: ((d['wind_direction_10m_dominant'] % 360 > 200) & (d['wind_direction_10m_dominant'] % 360 < 280)) * d['wind_gusts_10m_max'] * (d['relative_humidity_2m_min'] < 45) * (d['temperature_2m_max'] / 20)),
    'ase': ([(14.66, 41.56), (13.4, 42.35), (13.52, 43.62), (14.21, 42.46), (15.8, 40.64), (14.99, 42.0)], '2025-11-15', '2026-03-31', 'snowfall_sum,temperature_2m_min', lambda d: d['snowfall_sum']),
    'nwsnow': ([(8.93, 44.41), (8.48, 44.31), (7.55, 44.39), (8.62, 44.91), (8.79, 44.76)], '2025-11-15', '2026-03-31', 'snowfall_sum,temperature_2m_min', lambda d: d['snowfall_sum']),
    'hail': ([(9.19, 45.46), (7.69, 45.07), (11.34, 44.49), (12.33, 45.44), (10.99, 45.44), (13.24, 46.06), (9.67, 45.7), (11.12, 46.07)], '2025-06-01', '2026-09-15', 'weather_code,precipitation_sum',
             lambda d: (d['weather_code'] >= 96) * (1 + d['precipitation_sum'] / 20)),
}
out = {}
for name, (pts, a, b, v, sc) in CASES.items():
    try:
        st = best(pts, a, b, v, sc)
        o = premium.run(st + dt.timedelta(days=0), start=st, only=[name])
        out[name] = {'start': st.isoformat(), 'times': o['times'], 'map': o['maps'][name], 'sst_adriatico': o.get('sst_adriatico')}
    except Exception as e: print(name, 'esempio non disponibile:', str(e)[:200], flush=True)
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'premium_ex.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
print('esempi:', {k: v['start'] for k, v in out.items()})

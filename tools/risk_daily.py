"""Daily weather for the risk map by comune, next 16 days: one point per 0.15° cell that holds at least one Italian comune
(about 1,500 points, elevation = median of the comuni in the cell). The app turns these into risk levels day by day,
with the same thresholds as the daily risks of the Città page. Output: <dir>/risk_daily.json, refreshed every 6 hours."""
import os, sys, json, time, datetime as dt, statistics as stc
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'pipeline'))
import fetch as F
OUT = os.path.join(sys.argv[1] if len(sys.argv) > 1 else '.', 'risk_daily.json'); ST = 0.15
if os.path.exists(OUT):
    try:
        if time.time() - dt.datetime.fromisoformat(json.load(open(OUT))['updated'].replace('Z', '+00:00')).timestamp() < 6 * 3600: print('[rischi giorno] aggiornati da meno di 6 ore'); sys.exit(0)
    except Exception: pass
C = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'comuni.json')))
cells = {}
for c in C: cells.setdefault((round(c[2] / ST), round(c[3] / ST)), []).append(c[4] if c[4] is not None else 0)
keys = sorted(cells); pts = [(round(j * ST, 3), round(i * ST, 3)) for i, j in keys]; elev = [int(stc.median(cells[k])) for k in keys]
VD = 'temperature_2m_max,temperature_2m_min,relative_humidity_2m_mean,precipitation_sum,snowfall_sum,wind_speed_10m_max'
res = []
for a in range(0, len(pts), 100):
    sub = pts[a:a + 100]; el = elev[a:a + 100]
    res += F.om_points('https://api.open-meteo.com/v1/forecast', sub, {'daily': VD, 'hourly': 'visibility', 'forecast_days': 16, 'timezone': 'Europe/Rome', 'elevation': ','.join(map(str, el))}, weight=1.6)
dates = res[0]['daily']['time']; n = len(dates)
def col(r, k, s=1): return [None if v is None else round(v * s) for v in r['daily'][k][:n]]
def fog(r):
    h = r.get('hourly', {}); out = [0] * n
    for t, v in zip(h.get('time', []), h.get('visibility', [])):
        if v is not None and v < 1000 and t[:10] in dates: out[dates.index(t[:10])] += 1
    return out
O = {'updated': dt.datetime.utcnow().strftime('%Y-%m-%dT%H:%MZ'), 'step': ST, 'dates': dates, 'cells': [[i, j] for i, j in keys],
     'tx': [col(r, 'temperature_2m_max', 10) for r in res], 'tn': [col(r, 'temperature_2m_min', 10) for r in res], 'rh': [col(r, 'relative_humidity_2m_mean') for r in res],
     'pr': [col(r, 'precipitation_sum', 10) for r in res], 'sn': [col(r, 'snowfall_sum', 10) for r in res], 'w': [col(r, 'wind_speed_10m_max') for r in res], 'fog': [fog(r) for r in res],
     'src': 'Open-Meteo (modello migliore disponibile), CC BY 4.0'}
json.dump(O, open(OUT, 'w'), separators=(',', ':'))
print('[rischi giorno]', len(pts), 'punti ·', n, 'giorni ·', round(os.path.getsize(OUT) / 1e3), 'kB')

"""Heat index (temperature + humidity, NOAA / Rothfusz) for the next 16 days on a 0.5° grid over Italy -> data/heat.json"""
import os, json, numpy as np
import fetch as F
import core as C
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUT = os.path.join(ROOT, 'data', 'heat.json')
FC = 'https://api.open-meteo.com/v1/forecast'
def log(*a): print('[calore]', *a, flush=True)
def heat_index(t, rh):
    """NOAA heat index in °C (Rothfusz regression with the usual adjustments; equals the temperature below about 27 °C)"""
    f = t * 9 / 5 + 32
    simple = 0.5 * (f + 61 + (f - 68) * 1.2 + rh * 0.094)
    hi = -42.379 + 2.04901523 * f + 10.14333127 * rh - 0.22475541 * f * rh - 6.83783e-3 * f * f - 5.481717e-2 * rh * rh + 1.22874e-3 * f * f * rh + 8.5282e-4 * f * rh * rh - 1.99e-6 * f * f * rh * rh
    hi = np.where((rh < 13) & (f >= 80) & (f <= 112), hi - (13 - rh) / 4 * np.sqrt(np.clip((17 - np.abs(f - 95)) / 17, 0, None)), hi)
    hi = np.where((rh > 85) & (f >= 80) & (f <= 87), hi + (rh - 85) / 10 * (87 - f) / 5, hi)
    hi = np.where((simple + f) / 2 < 80, simple, hi)
    return np.where(t < 26.7, t, (hi - 32) * 5 / 9)
def points():
    pts = []
    for x in np.arange(6.5, 19.01, 0.75):
        for y in np.arange(36.5, 47.01, 0.75):
            i, j = C.cell(y, x)
            if C.LAND[max(0, i - 2):i + 3, max(0, j - 2):j + 3].mean() > 0.3: pts.append((round(float(x), 2), round(float(y), 2)))
    return pts
def run():
    pts = points(); log('punti', len(pts))
    res = F.om_points(FC, pts, {'hourly': 'temperature_2m,relative_humidity_2m', 'forecast_days': 16, 'timezone': 'Europe/Rome'}, weight=1.2)
    days = sorted({t[:10] for t in res[0]['hourly']['time']})[:16]; out = []
    for r in res:
        h = r['hourly']; T = np.array([np.nan if v is None else v for v in h['temperature_2m']], float); RH = np.array([np.nan if v is None else v for v in h['relative_humidity_2m']], float)
        HI = heat_index(T, RH); row = []
        for k in range(len(days)):
            seg = HI[k * 24:(k + 1) * 24]; row.append(None if not np.isfinite(seg).any() else round(float(np.nanmax(seg)), 1))
        out.append(row)
    json.dump({'days': days, 'pts': [list(p) for p in pts], 'hi': out, 'credits': 'Indice di calore NOAA calcolato da temperatura e umidità previste (Open-Meteo, CC BY 4.0)'}, open(OUT, 'w'), separators=(',', ':'))
    mx = np.nanmax(np.array([[np.nan if v is None else v for v in r] for r in out], float)); log('giorni', days[0], '…', days[-1], '· massimo', round(float(mx), 1), '°C')
if __name__ == '__main__': run()

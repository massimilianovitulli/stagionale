"""Data for the 3-D globe in the Home: jet stream at 250 hPa and stratospheric polar vortex (10 hPa geopotential) over the
northern hemisphere, from GFS via Open-Meteo, plus simplified world land outlines (Natural Earth, public domain)."""
import os, json, math, urllib.request, numpy as np
import fetch as F
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUT = os.path.join(ROOT, 'data', 'globe.json'); LAND = os.path.join(ROOT, 'data', 'geo', 'land110.json')
def log(*a): print('[globo]', *a, flush=True)
def land(res='110m', path=LAND, dec=1):
    if os.path.exists(path): return
    u = f'https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_{res}_land.geojson'
    d = json.loads(urllib.request.urlopen(u, timeout=120).read()); polys = []
    for f in d['features']:
        g = f['geometry']; rings = g['coordinates'] if g['type'] == 'Polygon' else [r for p in g['coordinates'] for r in p]
        for r in rings:
            q = []
            for x, y in r:
                pt = [round(x, dec), round(y, dec)]
                if not q or pt != q[-1]: q.append(pt)
            if len(q) >= 4: polys.append(q)
    json.dump(polys, open(path, 'w'), separators=(',', ':')); log('contorni delle terre', res, len(polys))
def run():
    try: land()
    except Exception as e: log('contorni non scaricati:', e)
    try: land('50m', LAND.replace('110', '50'), 2)
    except Exception as e: log('contorni non scaricati:', e)
    lats = [round(20 + 7.5 * i, 1) for i in range(9)]; lons = list(range(-180, 180, 15))
    pts = [(lo, la) for la in lats for lo in lons]
    res = F.om_points('https://api.open-meteo.com/v1/forecast', pts, {'models': 'gfs_seamless', 'hourly': 'wind_speed_250hPa,wind_direction_250hPa,geopotential_height_10hPa', 'forecast_days': 1, 'timezone': 'UTC'}, weight=1.0)
    U, V, Z = [], [], []
    for r in res:
        h = r['hourly']; k = 12
        sp = (h['wind_speed_250hPa'][k] or 0) / 3.6; dr = h['wind_direction_250hPa'][k] or 0; a = math.radians(dr)
        U.append(round(-sp * math.sin(a), 1)); V.append(round(-sp * math.cos(a), 1)); Z.append(round(h['geopotential_height_10hPa'][k] or 0))
    json.dump({'lats': lats, 'lons': lons, 'u': U, 'v': V, 'z10': Z, 'time': res[0]['hourly']['time'][12], 'credits': 'Getto a 250 hPa e vortice a 10 hPa: GFS (NOAA) via Open-Meteo · terre: Natural Earth'}, open(OUT, 'w'), separators=(',', ':'))
    log('getto massimo', round(max(math.hypot(u, v) for u, v in zip(U, V))), 'm/s · vortice minimo', min(Z), 'm')
if __name__ == '__main__': run()

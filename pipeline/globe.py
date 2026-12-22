"""Data for the 3-D globe in the Home: jet stream at 250 hPa and stratospheric polar vortex (10 hPa geopotential) over the
northern hemisphere, from GFS via Open-Meteo, plus simplified world land outlines (Natural Earth, public domain)."""
import os, json, math, datetime as dt, urllib.request, numpy as np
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
CLIM = os.path.join(ROOT, 'pipeline', 'static', 't2m_clim.npz')
def on_land(pts, polys):
    """ray casting against the Natural Earth land rings (a point inside an odd number of rings is on land)"""
    P = np.array(pts, float); inside = np.zeros(len(P), bool)
    for r in polys:
        R = np.array(r, float); x0, y0 = R[:-1, 0], R[:-1, 1]; x1, y1 = R[1:, 0], R[1:, 1]
        if P[:, 1].max() < y0.min() and P[:, 1].max() < y1.min(): continue
        for k, (x, y) in enumerate(P):
            c = ((y0 > y) != (y1 > y)) & (x < (x1 - x0) * (y - y0) / np.where(y1 - y0 == 0, 1e-9, y1 - y0) + x0)
            if c.sum() % 2: inside[k] = ~inside[k]
    return inside
def world_anom():
    """mean 2 m temperature of the next 7 days (GFS) minus the ERA5 1991–2020 normal, on land points every 7.5°"""
    if not os.path.exists(CLIM): log('climatologia T2m assente: anomalie mondo rimandate'); return {}
    C = np.load(CLIM); polys = json.load(open(LAND))
    grid = [(lo, la) for la in np.arange(-52.5, 80.1, 7.5) for lo in np.arange(-180, 180, 7.5)]
    keep = on_land(grid, polys); pts = [(float(lo), float(la)) for (lo, la), k in zip(grid, keep) if k and not (-12 < lo < 42 and 33 < la < 72)]   # Europe comes from the MV Model
    log('punti di terra per le anomalie', len(pts))
    res = F.om_points('https://api.open-meteo.com/v1/forecast', pts, {'models': 'gfs_seamless', 'daily': 'temperature_2m_mean', 'forecast_days': 7, 'timezone': 'UTC'}, weight=1.0)
    d0 = dt.date.today(); mid = d0 + dt.timedelta(days=3); f = (mid.day - 15) / 30; m0 = mid.month - 1; m1 = (m0 + (1 if f >= 0 else -1)) % 12; f = abs(f)
    lat, lon = C['lat'], C['lon']; T = C['t'] * 1.0; Zc = C['z']; out = []
    for (lo, la), r in zip(pts, res):
        v = [x for x in r['daily']['temperature_2m_mean'] if x is not None]
        if len(v) < 5: continue
        i = int(np.argmin(abs(lat - la))); j = int(np.argmin(abs(((lon - lo + 180) % 360) - 180)))
        cl = (1 - f) * T[m0, i, j] + f * T[m1, i, j] + (0.0065 * (Zc[i, j] - (r.get('elevation') or Zc[i, j])) if np.isfinite(Zc[i, j]) else 0)   # lapse-rate correction for the grid heights
        out.append([lo, la, round(float(np.mean(v) - cl), 1)])
    log('anomalie mondo', len(out), 'punti, media', round(float(np.mean([o[2] for o in out])), 1) if out else '-')
    return {'tw': out, 'tweek': [d0.isoformat(), (d0 + dt.timedelta(days=6)).isoformat()]}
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
    out = {'lats': lats, 'lons': lons, 'u': U, 'v': V, 'z10': Z, 'time': res[0]['hourly']['time'][12], 'credits': 'Getto a 250 hPa e vortice a 10 hPa: GFS (NOAA) via Open-Meteo · terre: Natural Earth · anomalie: GFS rispetto a ERA5 1991–2020'}
    prev = json.load(open(OUT)) if os.path.exists(OUT) else {}
    if dt.date.today().weekday() != 6 and prev.get('tw'):   # the MV model now runs every day: world anomalies refreshed on Sundays
      out.update({k: prev[k] for k in ('tw', 'tweek')}); log('anomalie mondo: tengo le ultime (giorno di aggiornamento principale, risparmio chiamate)')
    else:
      try: out.update(world_anom())
      except Exception as e: log('anomalie mondo non calcolate:', e)
    json.dump(out, open(OUT, 'w'), separators=(',', ':'))
    log('getto massimo', round(max(math.hypot(u, v) for u, v in zip(U, V))), 'm/s · vortice minimo', min(Z), 'm')
if __name__ == '__main__': run()

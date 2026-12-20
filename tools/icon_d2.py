"""High-resolution maps for Germany, Austria and Switzerland from ICON-D2 (Deutscher Wetterdienst, about 2.2 km, open data,
CC BY 4.0, "Datenbasis: Deutscher Wetterdienst"): accumulated precipitation (mm) and fresh snow (cm) per day and over the whole
run (+48 h), for the whole area and four zoomed areas. Same drawing as the Italian ICON-2I maps (tools/icon2i.py).
Writes OUT/{var}_{area}_{period}.png and OUT/index.json; published on the branch 'icond2'.
Usage: python tools/icon_d2.py OUTDIR"""
import os, sys, json, time, bz2, datetime as dt, urllib.request, urllib.error
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1] if len(sys.argv) > 1 else '/tmp/icond2'
# drawing helpers of the Italian maps, run with this area's geography
os.environ['DEM'] = '/nonexistent'   # no Copernicus relief outside Italy yet
NS = {'__name__': 'icon2i_shared', '__file__': os.path.join(HERE, 'icon2i.py')}
argv = sys.argv[:]; sys.argv = [sys.argv[0], OUT]
exec(compile(open(os.path.join(HERE, 'icon2i.py')).read().split('\ndef main():')[0], 'icon2i.py', 'exec'), NS); sys.argv = argv
log = lambda *a: print('[icon-d2]', *a, flush=True)
UA = {'User-Agent': 'Foreclime/1.0 (github.com/massimilianovitulli/stagionale)'}
def get(u, timeout=300, tries=3):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=timeout) as r: return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            log('riprovo', u[-60:], e); time.sleep(10 * (k + 1))
        except Exception as e: log('riprovo', u[-60:], str(e)[:80]); time.sleep(10 * (k + 1))
    return None
NE = 'https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/'
def gj(n): return json.loads(get(NE + n))
CC = ('DEU', 'AUT', 'CHE', 'LIE')
AREAS = {'dach': ('Germania, Austria, Svizzera', (5.6, 17.3, 45.7, 55.1)), 'germanianord': ('Germania nord', (5.8, 15.0, 50.6, 55.1)),
         'germaniasud': ('Germania sud', (5.8, 13.9, 47.2, 50.9)), 'austria': ('Austria', (9.4, 17.2, 46.3, 49.1)), 'svizzera': ('Svizzera', (5.9, 10.6, 45.8, 47.9))}

def geography():
    rings = []
    for f in gj('ne_10m_land.geojson')['features']:
        g = f['geometry']; P = [g['coordinates']] if g['type'] == 'Polygon' else g['coordinates']
        for poly in P:
            r = poly[0]
            if any(3 <= q[0] <= 20 and 43 <= q[1] <= 57 for q in r[::10]): rings.append([[round(x, 3), round(y, 3)] for x, y in r[:: max(1, len(r) // 4000)]])
    reg = []
    for f in gj('ne_10m_admin_1_states_provinces_lines.geojson')['features']:
        p = f['properties']
        if (p.get('adm0_a3') or p.get('ADM0_A3')) not in CC: continue
        g = f['geometry']; parts = [g['coordinates']] if g['type'] == 'LineString' else g['coordinates']
        reg += [[[round(x, 3), round(y, 3)] for x, y in l] for l in parts]
    cities = []
    for f in gj('ne_10m_populated_places_simple.geojson')['features']:
        p = f['properties']
        if p.get('adm0_a3') not in CC or (p.get('pop_max') or 0) < 40000: continue
        cities.append([p['name'], p['latitude'], p['longitude'], p.get('pop_max') or 0, 1 if p.get('adm0cap') == 1 or p.get('pop_max', 0) > 900000 else 0])
    log('geografia', len(rings), 'coste', len(reg), 'confini regionali', len(cities), 'città')
    return rings, {'reg': reg, 'cities': cities}

def periods(run, hours=48):
    P, t, end = [], run, run + dt.timedelta(hours=hours)
    while t < end:
        nxt = min(end, (t + dt.timedelta(days=1)).replace(hour=0))
        if (nxt - t).total_seconds() >= 6 * 3600: P.append((int((t - run).total_seconds() // 3600), int((nxt - run).total_seconds() // 3600)))
        t = nxt
    return P + [(0, hours)]

B = 'https://opendata.dwd.de/weather/nwp/icon-d2/grib/'
def url(run, var, step): return f'{B}{run:%H}/{var}/icon-d2_germany_regular-lat-lon_single-level_{run:%Y%m%d%H}_{step:03d}_2d_{var}.grib2.bz2'
def field(run, var, step):
    raw = get(url(run, var, step))
    if raw is None: return None
    p = f'/tmp/d2_{var}_{step}.grib2'; open(p, 'wb').write(bz2.decompress(raw))
    lat, lon, F = NS['fields'](p, {step}); os.remove(p)
    return lat, lon, F.get(step)

def main():
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None, minute=0, second=0, microsecond=0)
    old = json.load(open(os.path.join(OUT, 'index.json'))) if os.path.exists(os.path.join(OUT, 'index.json')) else {}
    cand = [(now - dt.timedelta(hours=h)).replace(hour=(now - dt.timedelta(hours=h)).hour // 3 * 3) for h in (2, 5, 8, 11)]
    run = next((r for r in cand if get(url(r, 'tot_prec', 48), timeout=60, tries=1) is not None), None)
    if run is None:
        import re
        for h in ('', f'{cand[0]:%H}/', f'{cand[0]:%H}/tot_prec/'):
            t = (get(B + h, timeout=60, tries=1) or b'').decode('utf8', 'replace'); log('elenco', B + h, re.findall(r'href="([^"]+)"', t)[:8], re.findall(r'href="([^"]+)"', t)[-3:])
        log('nessuna corsa completa', [url(r, 'tot_prec', 48) for r in cand[:1]]); return
    if old.get('run') == run.strftime('%Y-%m-%dT%HZ'): log('già aggiornata alla corsa', run); return
    log('corsa', run)
    P = periods(run); want = sorted({x for p in P for x in p}); acc = {'pioggia': {}, 'neve': {}}; lat = lon = None
    for s in want:
        if s == 0: continue
        r = field(run, 'tot_prec', s)
        if r is None: log('manca tot_prec', s); return
        lat, lon, acc['pioggia'][s] = r
        sn = [field(run, v, s) for v in ('snow_gsp', 'snow_con')]
        acc['neve'][s] = sum(x[2] for x in sn if x is not None and x[2] is not None) if any(x is not None for x in sn) else np.zeros_like(r[2])
    acc['pioggia'][0] = np.zeros_like(acc['pioggia'][want[-1]]); acc['neve'][0] = np.zeros_like(acc['pioggia'][want[-1]])
    rings, geo = geography()
    COAST = json.load(open(os.path.join(HERE, 'synop_geo.json')))['eu']
    NS.update(AREAS=AREAS, GEO=geo, LAND=rings, COAST=COAST, GEO_CREDIT='ICON-D2 · Datenbasis: Deutscher Wetterdienst (CC BY 4.0)')
    os.makedirs(OUT, exist_ok=True); per = []; VARS = NS['VARS']; lab = {'pioggia': 'Precipitazione cumulata', 'neve': 'Neve fresca'}
    for a, b in P:
        t0, t1 = run + dt.timedelta(hours=a), run + dt.timedelta(hours=b); key = f'{a:02d}_{b:02d}'; mx = {}
        for var in VARS:
            F = np.maximum(acc[var][b] - acc[var][a], 0); mx[var] = round(float(np.nanmax(F)), 1)
            ttl = f'{lab[var]} ({VARS[var][1]}) · {t0:%d/%m %H}:00 → {t1:%d/%m %H}:00 UTC · ICON-D2 {run:%d/%m %H}Z'
            for ar in AREAS: NS['draw'](lat, lon, F, var, ar, os.path.join(OUT, f'{var}_{ar}_{key}.png'), ttl, relief=False)
        per.append({'k': key, 'from': t0.strftime('%Y-%m-%dT%H:00Z'), 'to': t1.strftime('%Y-%m-%dT%H:00Z'), 'max': mx, 'all': (a, b) == (0, 48)}); log('periodo', key, mx)
    json.dump({'run': run.strftime('%Y-%m-%dT%HZ'), 'model': 'ICON-D2 · Deutscher Wetterdienst', 'hours': 48, 'periods': per, 'areas': {k: v[0] for k, v in AREAS.items()},
               'legend': {v: [VARS[v][2][:-1], VARS[v][3]] for v in VARS}}, open(os.path.join(OUT, 'index.json'), 'w'))
    log('fatto', len(per), 'periodi')
if __name__ == '__main__': main()

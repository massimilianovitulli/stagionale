"""Ski areas and mountain huts of Italy from OpenStreetMap (ODbL) -> data/geo/montagna.json
impianti: [name, lat, lon, base_m, top_m]   (landuse=winter_sports areas; base/top sampled from the terrain inside the area)
rifugi:   [name, lat, lon, ele_m]           (tourism=alpine_hut)"""
import os, json, time, urllib.request, urllib.parse
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUT = os.path.join(ROOT, 'data', 'geo', 'montagna.json')
OVP = ['https://overpass-api.de/api/interpreter', 'https://overpass.private.coffee/api/interpreter', 'https://overpass.kumi.systems/api/interpreter']
def log(*a): print('[montagna]', *a, flush=True)
def overpass(q):
    for u in OVP * 2:
        try:
            rq = urllib.request.Request(u, data=urllib.parse.urlencode({'data': q}).encode(), headers={'User-Agent': 'SeasonWeatherz/1.0 (github.com/massimilianovitulli/stagionale)'})
            return json.loads(urllib.request.urlopen(rq, timeout=600).read())['elements']
        except Exception as e: log('overpass non riuscito su', u, str(e)[:120]); time.sleep(20)
    raise RuntimeError('overpass non disponibile')
def elevations(pts):
    out = []
    for i in range(0, len(pts), 100):
        ch = pts[i:i + 100]
        u = 'https://api.open-meteo.com/v1/elevation?' + urllib.parse.urlencode({'latitude': ','.join(f'{p[0]:.4f}' for p in ch), 'longitude': ','.join(f'{p[1]:.4f}' for p in ch)})
        for k in range(4):
            try: out += json.loads(urllib.request.urlopen(u, timeout=60).read())['elevation']; break
            except Exception as e: log('quota non letta, riprovo', str(e)[:80]); time.sleep(15)
        else: out += [None] * len(ch)
        time.sleep(0.4)
    return out
# Italy in tiles (lighter queries); the tiles also catch the ski areas just across the Alpine border
TILES = [(43.5, 6.5, 47.2, 10.5), (43.5, 10.5, 47.2, 14.0), (40.5, 11.0, 43.5, 16.5), (37.5, 14.5, 41.5, 18.6), (38.8, 8.0, 41.4, 10.0), (36.5, 12.3, 38.4, 15.8)]
ski, hut = [], []
for (s_, w_, n_, e_) in TILES:
    bb = f'({s_},{w_},{n_},{e_})'
    ski += overpass(f'[out:json][timeout:300];(way["landuse"="winter_sports"]["name"]{bb};relation["landuse"="winter_sports"]["name"]{bb};);out center bb;')
    hut += overpass(f'[out:json][timeout:300];(node["tourism"="alpine_hut"]["name"]{bb};way["tourism"="alpine_hut"]["name"]{bb};);out center;')
    time.sleep(5)
uniq = {}
for e in hut: uniq[(e['type'], e['id'])] = e
hut = list(uniq.values())
log('aree sciistiche', len(ski), 'rifugi', len(hut))
# ski areas: merge duplicates by name, sample a 4x4 grid of the bounding box for base and top
seen = {}
for e in ski:
    b = e.get('bounds'); c = e.get('center') or {}
    if not b or not c: continue
    n = e['tags']['name'].strip(); area = (b['maxlat'] - b['minlat']) * (b['maxlon'] - b['minlon'])
    if n in seen and seen[n][1] >= area: continue
    seen[n] = (e, area)
grid, owners = [], []
for n, (e, _) in seen.items():
    b = e['bounds']
    for i in range(4):
        for j in range(4):
            grid.append((b['minlat'] + (b['maxlat'] - b['minlat']) * (i + .5) / 4, b['minlon'] + (b['maxlon'] - b['minlon']) * (j + .5) / 4)); owners.append(n)
el = elevations(grid); rng = {}
for n, z in zip(owners, el):
    if z is not None: rng.setdefault(n, []).append(z)
imp = []
for n, (e, _) in seen.items():
    zs = rng.get(n) or []
    if not zs or max(zs) < 700: continue                         # skip urban sledging hills and errors
    imp.append([n, round(e['center']['lat'], 4), round(e['center']['lon'], 4), int(min(zs)), int(max(zs))])
# huts: elevation from the tag when valid, otherwise from the terrain model
rif, miss = [], []
for e in hut:
    c = e if e['type'] == 'node' else e.get('center')
    if not c: continue
    t = e['tags']; z = None
    try: z = int(float(str(t.get('ele', '')).replace(',', '.').split()[0]))
    except Exception: pass
    rif.append([t['name'].strip(), round(c['lat'], 4), round(c['lon'], 4), z])
    if z is None or z < 200 or z > 4810: miss.append(len(rif) - 1)
for k, z in zip(miss, elevations([(rif[k][1], rif[k][2]) for k in miss])): rif[k][3] = int(z) if z is not None else None
rif = [r for r in rif if r[3] and r[3] >= 500]
imp.sort(key=lambda r: r[0].lower()); rif.sort(key=lambda r: r[0].lower())
json.dump({'impianti': imp, 'rifugi': rif, 'fonte': '© OpenStreetMap contributors (ODbL)'}, open(OUT, 'w'), ensure_ascii=False, separators=(',', ':'))
log('scritti', len(imp), 'impianti e', len(rif), 'rifugi')

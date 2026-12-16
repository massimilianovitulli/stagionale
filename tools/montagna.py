"""Ski areas and mountain huts of Italy from OpenStreetMap (ODbL) -> data/geo/montagna.json
impianti: [name, lat, lon, base_m, top_m]   (landuse=winter_sports areas; base/top sampled from the terrain inside the area)
rifugi:   [name, lat, lon, ele_m]           (tourism=alpine_hut)"""
import os, json, time, urllib.request, urllib.parse
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUT = os.path.join(ROOT, 'data', 'geo', 'montagna.json')
OVP = ['https://overpass-api.de/api/interpreter', 'https://overpass.private.coffee/api/interpreter', 'https://overpass.kumi.systems/api/interpreter']
UA = 'SeasonWeatherz/1.0 (github.com/massimilianovitulli/stagionale)'
def log(*a): print('[montagna]', *a, flush=True)
def overpass(q):
    for u in OVP:
        try:
            rq = urllib.request.Request(u, data=urllib.parse.urlencode({'data': q}).encode(), headers={'User-Agent': UA})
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
# ---- ski areas: OpenSkiMap (OpenStreetMap data with lift/run statistics, elevations included)
def skimap():
    rq = urllib.request.Request('https://tiles.openskimap.org/geojson/ski_areas.geojson', headers={'User-Agent': UA})
    d = json.loads(urllib.request.urlopen(rq, timeout=600).read()); out = []
    for f in d['features']:
        pr = f.get('properties') or {}; locs = pr.get('places') or ([pr['location']] if pr.get('location') else [])
        cc = {((l or {}).get('iso3166_1Alpha2') or (l or {}).get('localized', {}).get('en', {}).get('country') or '') for l in locs}
        if not ({'IT', 'Italy'} & cc): continue
        nm = (pr.get('name') or '').strip(); st = pr.get('statistics') or {}
        lo, hi = st.get('minElevation'), st.get('maxElevation')
        if not nm or lo is None or hi is None or hi < 700: continue
        g = f.get('geometry') or {}; c = g.get('coordinates')
        if g.get('type') == 'Point': lon, lat = c[:2]
        else:
            flat = []
            def walk(x):
                if isinstance(x[0], (int, float)): flat.append(x)
                else: [walk(y) for y in x]
            walk(c); lon = sum(p[0] for p in flat) / len(flat); lat = sum(p[1] for p in flat) / len(flat)
        out.append([nm, round(lat, 4), round(lon, 4), int(lo), int(hi)])
    return out
# ---- mountain huts: Wikidata (instances of mountain hut and subclasses, in Italy)
def wikihuts():
    q = """SELECT ?h ?hLabel ?coord ?ele WHERE { ?h wdt:P31/wdt:P279* wd:Q182676; wdt:P17 wd:Q38; wdt:P625 ?coord. OPTIONAL { ?h wdt:P2044 ?ele. }
           SERVICE wikibase:label { bd:serviceParam wikibase:language "it,en". } }"""
    rq = urllib.request.Request('https://query.wikidata.org/sparql?' + urllib.parse.urlencode({'query': q, 'format': 'json'}), headers={'User-Agent': UA})
    rows = json.loads(urllib.request.urlopen(rq, timeout=300).read())['results']['bindings']; out = {}
    for r in rows:
        nm = r['hLabel']['value']; c = r['coord']['value'].replace('Point(', '').replace(')', '').split()
        if nm.startswith('Q') and nm[1:].isdigit(): continue
        z = None
        try: z = int(float(r['ele']['value'])) if 'ele' in r else None
        except Exception: pass
        out[r['h']['value']] = [nm, round(float(c[1]), 4), round(float(c[0]), 4), z]
    return list(out.values())
imp = skimap(); log('impianti OpenSkiMap', len(imp))
rif = []
try:
    hut = overpass('[out:json][timeout:300];(node["tourism"="alpine_hut"]["name"](36.5,6.5,47.2,18.6););out;')
    rif = [[e['tags']['name'].strip(), round(e['lat'], 4), round(e['lon'], 4), None] for e in hut]
    for r, e in zip(rif, hut):
        try: r[3] = int(float(str(e['tags'].get('ele', '')).replace(',', '.').split()[0]))
        except Exception: pass
    src = 'OpenStreetMap'
except Exception as e:
    log('rifugi da OpenStreetMap non disponibili, uso Wikidata'); rif = wikihuts(); src = 'Wikidata'
log('rifugi', len(rif), 'da', src)
miss = [k for k, r in enumerate(rif) if r[3] is None or r[3] < 200 or r[3] > 4810]
for k, z in zip(miss, elevations([(rif[k][1], rif[k][2]) for k in miss])): rif[k][3] = int(z) if z is not None else None
rif = [r for r in rif if r[3] and r[3] >= 500]
# keep only places inside Italy (regional borders, point in polygon) and add the province of the nearest comune
import math
T = json.load(open(os.path.join(ROOT, 'data', 'geo', 'regioni.topo.json'))); sc, tr = T['transform']['scale'], T['transform']['translate']
ARCS = []
for a in T['arcs']:
    x = y = 0; pts = []
    for dx, dy in a: x += dx; y += dy; pts.append((x * sc[0] + tr[0], y * sc[1] + tr[1]))
    ARCS.append(pts)
def ring(ix): return [p for i in ix for p in (ARCS[i] if i >= 0 else ARCS[~i][::-1])]
RINGS = []
for g in T['objects']['regions']['geometries']:
    polys = [g['arcs']] if g['type'] == 'Polygon' else g['arcs']
    for poly in polys: RINGS += [ring(r) for r in poly]
def inside(lat, lon):
    n = 0
    for R in RINGS:
        for (x1, y1), (x2, y2) in zip(R, R[1:] + R[:1]):
            if (y1 > lat) != (y2 > lat) and lon < (x2 - x1) * (lat - y1) / (y2 - y1) + x1: n += 1
    return n % 2 == 1
COM = json.load(open(os.path.join(ROOT, 'data', 'comuni.json')))
def prov(lat, lon):
    if not inside(lat, lon): return None
    return min(COM, key=lambda c: (c[2] - lat) ** 2 + ((c[3] - lon) * math.cos(math.radians(lat))) ** 2)[1]
imp = [r + [prov(r[1], r[2])] for r in imp]; imp = [r for r in imp if r[-1]]
rif = [r + [prov(r[1], r[2])] for r in rif]; rif = [r for r in rif if r[-1]]
imp.sort(key=lambda r: r[0].lower()); rif.sort(key=lambda r: r[0].lower())
json.dump({'impianti': imp, 'rifugi': rif, 'fonte': 'Impianti: OpenSkiMap, © OpenStreetMap contributors (ODbL) · rifugi: ' + ('© OpenStreetMap contributors (ODbL)' if src == 'OpenStreetMap' else 'Wikidata (CC0)')}, open(OUT, 'w'), ensure_ascii=False, separators=(',', ':'))
log('scritti', len(imp), 'impianti e', len(rif), 'rifugi')

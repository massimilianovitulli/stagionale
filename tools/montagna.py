"""Ski areas (Italy, Europe, North America) and mountain huts of Italy from OpenStreetMap (ODbL) -> data/geo/montagna.json
impianti: [name, lat, lon, base_m, top_m, prov, cc, region]   (OpenSkiMap ski areas in Italy, Europe and North America; prov for Italy, region abroad)
rifugi:   [name, lat, lon, ele_m, prov, kind, group]   kind 'r' rifugio (tourism=alpine_hut) or 'b' bivacco (tourism=wilderness_hut,
          amenity=shelter + shelter_type=basic_hut, or named "Bivacco"); group = index in gruppi
gruppi:   [[name, belt]]  mountain group (nearest anchor of a hand-made list of Italian massifs within 45 km) and belt
          (Alpi occidentali / centrali / orientali / Dolomiti / Prealpi / Appennino settentrionale / centrale / meridionale / Isole).
Sources merged: OpenStreetMap (nodes and ways) and Wikidata, duplicates within 300 m removed."""
import os, sys, json, time, urllib.request, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUT = os.path.join(ROOT, 'data', 'geo', 'montagna.json')
OVP = ['https://overpass.private.coffee/api/interpreter', 'https://overpass-api.de/api/interpreter', 'https://maps.mail.ru/osm/tools/overpass/api/interpreter', 'https://overpass.kumi.systems/api/interpreter']
UA = 'Foreclime/1.0 (github.com/massimilianovitulli/stagionale)'
def log(*a): print('[montagna]', *a, flush=True)
def overpass(q):
    for u in OVP * 2:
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
        for k in range(8):
            try: out += json.loads(urllib.request.urlopen(u, timeout=60).read())['elevation']; break
            except Exception as e: log('quota non letta, riprovo', str(e)[:80]); time.sleep(65 if '429' in str(e) else 15)
        else: out += [None] * len(ch)
        time.sleep(1.5)
    return out
# ---- ski areas: OpenSkiMap (OpenStreetMap data with lift/run statistics, elevations included)
SKI_CC = {'IT', 'FR', 'ES', 'CH', 'DE', 'AT', 'SI', 'HR', 'RO', 'BA', 'TR', 'US', 'CA', 'NO', 'SE', 'FI', 'GB', 'IE', 'PL', 'AD', 'CZ', 'SK', 'BG', 'GR', 'RS', 'ME', 'MK', 'AL', 'UA', 'IS', 'LI', 'MA'}
ALPINE = {'IT', 'FR', 'ES', 'CH', 'DE', 'AT', 'SI', 'AD'}
def skimap():
    rq = urllib.request.Request('https://tiles.openskimap.org/geojson/ski_areas.geojson', headers={'User-Agent': UA})
    d = json.loads(urllib.request.urlopen(rq, timeout=900).read()); out = []
    for f in d['features']:
        pr = f.get('properties') or {}; locs = pr.get('places') or ([pr['location']] if pr.get('location') else [])
        if (pr.get('status') or 'operating') not in ('operating', None): continue
        loc = (locs or [{}])[0] or {}; cc = (loc.get('iso3166_1Alpha2') or '').upper()
        if cc not in SKI_CC: continue
        en = ((loc.get('localized') or {}).get('en') or {}); region = (en.get('region') or '').strip()
        nm = (pr.get('name') or '').strip(); st = pr.get('statistics') or {}
        lo, hi = st.get('minElevation'), st.get('maxElevation')
        if not nm or lo is None or hi is None or hi < (700 if cc in ALPINE else 250) or hi - lo < 60: continue
        g = f.get('geometry') or {}; c = g.get('coordinates')
        if g.get('type') == 'Point': lon, lat = c[:2]
        else:
            flat = []
            def walk(x):
                if isinstance(x[0], (int, float)): flat.append(x)
                else: [walk(y) for y in x]
            walk(c); lon = sum(p[0] for p in flat) / len(flat); lat = sum(p[1] for p in flat) / len(flat)
        out.append([nm, round(lat, 4), round(lon, 4), int(lo), int(hi), cc, region])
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
imp = skimap(); log('impianti OpenSkiMap', len(imp), 'per paese', {c: sum(r[5] == c for r in imp) for c in sorted(SKI_CC)})
rif = []; src = []
try:
    hut = overpass('[out:json][timeout:600];(nwr["tourism"="alpine_hut"]["name"](36.5,6.5,47.2,18.6);nwr["tourism"="wilderness_hut"]["name"](36.5,6.5,47.2,18.6);'
                   'nwr["amenity"="shelter"]["shelter_type"="basic_hut"]["name"](36.5,6.5,47.2,18.6);nwr["name"~"^[Bb]ivacco"](36.5,6.5,47.2,18.6););out center tags;')
    for e in hut:
        t = e.get('tags', {}); la = e.get('lat', (e.get('center') or {}).get('lat')); lo = e.get('lon', (e.get('center') or {}).get('lon'))
        if la is None or t.get('disused') == 'yes' or 'abandoned' in ' '.join(t): continue
        nm = t['name'].strip(); kind = 'b' if (t.get('tourism') == 'wilderness_hut' or t.get('amenity') == 'shelter' or nm.lower().startswith('bivacco')) and not nm.lower().startswith('rifugio') else 'r'
        z = None
        try: z = int(float(str(t.get('ele', '')).replace(',', '.').split()[0]))
        except Exception: pass
        rif.append([nm, round(la, 4), round(lo, 4), z, kind])
    src.append('© OpenStreetMap contributors (ODbL)'); log('OpenStreetMap', len(rif))
except Exception as e: log('OpenStreetMap non disponibile', e)
try:
    W = wikihuts(); n0 = len(rif)
    for w in W:
        if not any(abs(r[1] - w[1]) < 0.003 and abs(r[2] - w[2]) < 0.004 for r in rif): rif.append(w + ['b' if w[0].lower().startswith('bivacco') else 'r'])
    src.append('Wikidata (CC0)'); log('Wikidata aggiunti', len(rif) - n0)
except Exception as e: log('Wikidata non disponibile', e)
# duplicates (the same hut as node and way, or twice in OSM)
U = []
for r in sorted(rif, key=lambda r: (r[3] is None, r[0])):
    if not any(abs(u[1] - r[1]) < 0.003 and abs(u[2] - r[2]) < 0.004 and (u[0].lower() == r[0].lower() or abs(u[1] - r[1]) < 0.0012) for u in U): U.append(r)
rif = U
log('rifugi e bivacchi', len(rif), 'da', ' + '.join(src))
miss = [k for k, r in enumerate(rif) if r[3] is None or r[3] < 200 or r[3] > 4810]
for k, z in zip(miss, elevations([(rif[k][1], rif[k][2]) for k in miss])): rif[k][3] = int(z) if z is not None else None
rif = [r for r in rif if r[3] and r[3] >= 400]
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
# Italy: province from the nearest comune (and only inside the borders); abroad: country and region from OpenSkiMap
imp = [r[:5] + [prov(r[1], r[2]) or '', 'IT', ''] if r[5] == 'IT' else r[:5] + ['', r[5], r[6]] for r in imp]; imp = [r for r in imp if r[6] != 'IT' or r[5]]
rif = [r[:4] + [prov(r[1], r[2]), r[4]] for r in rif]; rif = [r for r in rif if r[4]]
from massicci import MASSICCI
GR = [[m[0], m[1]] for m in MASSICCI]
def group(lat, lon):
    best, bk = 1e9, None
    for k, m in enumerate(MASSICCI):
        for a in m[2]:
            d = math.hypot(lat - a[0], (lon - a[1]) * math.cos(math.radians(lat))) * 111
            if d < best: best, bk = d, k
    if best <= 45: return bk
    belt = 'Alpi' if lat > 45.4 else 'Isole' if lat < 38.4 or lon < 9.9 and lat < 41.3 else 'Appennino settentrionale' if lat > 43.6 else 'Appennino centrale' if lat > 41.4 else 'Appennino meridionale'
    nm = 'Altre montagne · ' + belt
    for k, g in enumerate(GR):
        if g[0] == nm: return k
    GR.append([nm, belt]); return len(GR) - 1
rif = [r + [group(r[1], r[2])] for r in rif]
log('bivacchi', sum(r[5] == 'b' for r in rif), 'rifugi', sum(r[5] == 'r' for r in rif))
# ---------- huts abroad: the rest of the Alps, the Pyrenees and Scotland (bothies). Row: [name, lat, lon, ele, '', kind, -1, cc, region]
def admin1():
    """Natural Earth 10 m regions of the countries we cover, as (cc, region, polygons as matplotlib paths, bbox)"""
    from matplotlib.path import Path
    g = json.loads(urllib.request.urlopen('https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_admin_1_states_provinces.geojson', timeout=300).read())
    out = []
    for f in g['features']:
        pr = f['properties']; cc = pr.get('iso_a2')
        if cc not in ABROAD_CC: continue
        geo = f['geometry']; polys = geo['coordinates'] if geo['type'] == 'MultiPolygon' else [geo['coordinates']]
        for poly in polys:
            ring = np.array(poly[0]); out.append((cc, pr.get('name_en') or pr.get('name'), Path(ring), (ring[:, 0].min(), ring[:, 1].min(), ring[:, 0].max(), ring[:, 1].max())))
    return out
ABROAD_CC = {'FR', 'CH', 'AT', 'DE', 'SI', 'LI', 'ES', 'AD', 'GB', 'NO', 'SE', 'FI', 'PL', 'SK', 'CZ', 'RO', 'UA', 'BG', 'RS', 'BA', 'HR', 'ME', 'MK', 'AL', 'GR', 'XK', 'KV', 'MA'}
ABROAD_BOX = [(43.6, 4.8, 48.3, 16.8), (42.0, -2.3, 43.4, 3.4), (54.6, -7.8, 58.8, -0.7),   # Alps, Pyrenees, Scotland (S, W, N, E)
              (57.8, 4.5, 64.0, 18.0), (64.0, 8.0, 71.2, 31.5),   # Norway and Sweden south, then the north with Finnish Lapland
              (47.0, 17.5, 50.6, 27.5), (44.0, 20.0, 47.2, 27.5),   # Tatra and Carpathians
              (36.3, 13.5, 46.6, 28.5),   # Balkans and Greece
              (29.5, -9.9, 35.4, -2.0)]   # Atlas (Morocco): Toubkal, Oukaïmeden, Ifrane
rif_x = []
try:
    import numpy as np
    A1 = admin1(); log('regioni estere', len(A1))
    PREV = []
    try: PREV = [r for r in json.load(open(OUT))['rifugi'] if len(r) > 7]   # huts abroad of the last run, kept for an area Overpass cannot serve now
    except Exception: pass
    for (S_, W_, N_, E_) in ABROAD_BOX:
        bb = f'({S_},{W_},{N_},{E_})'
        try: hut = overpass(f'[out:json][timeout:600];(nwr["tourism"="alpine_hut"]["name"]{bb};nwr["tourism"="wilderness_hut"]["name"]{bb};nwr["amenity"="shelter"]["shelter_type"="basic_hut"]["name"]{bb};);out center tags;')
        except Exception as e:
            keep = [r for r in PREV if S_ <= r[1] <= N_ and W_ <= r[2] <= E_]; rif_x += keep
            log('riquadro', bb, 'non disponibile ora: tengo i', len(keep), 'rifugi della volta scorsa'); continue
        n0 = len(rif_x)
        for e in hut:
            t = e.get('tags', {}); la = e.get('lat', (e.get('center') or {}).get('lat')); lo = e.get('lon', (e.get('center') or {}).get('lon'))
            if la is None or t.get('disused') == 'yes' or 'abandoned' in ' '.join(t): continue
            if inside(la, lo): continue   # Italy is already covered above, with provinces and mountain groups
            reg = next(((cc, nm) for cc, nm, P, b in A1 if b[0] <= lo <= b[2] and b[1] <= la <= b[3] and P.contains_point((lo, la))), None)
            if not reg: continue
            nm = t['name'].strip(); low = nm.lower()
            kind = 'b' if (t.get('tourism') == 'wilderness_hut' or t.get('amenity') == 'shelter' or low.startswith(('bivacco', 'biwak', 'bivouac', 'bothy')) or 'bothy' in low) and not low.startswith(('rifugio', 'refuge', 'hütte', 'cabane')) else 'r'
            z = None
            try: z = int(float(str(t.get('ele', '')).replace(',', '.').split()[0]))
            except Exception: pass
            rif_x.append([nm, round(la, 4), round(lo, 4), z, '', kind, -1, reg[0], reg[1]])
        log('rifugi esteri nel riquadro', bb, len(rif_x) - n0); time.sleep(5)
    U = []
    for r in sorted(rif_x, key=lambda r: (r[3] is None, r[0])):
        if not any(abs(u[1] - r[1]) < 0.003 and abs(u[2] - r[2]) < 0.004 for u in U[-400:]): U.append(r)
    rif_x = U
    miss = [k for k, r in enumerate(rif_x) if r[3] is None]
    for k, z in zip(miss, elevations([(rif_x[k][1], rif_x[k][2]) for k in miss])): rif_x[k][3] = int(z) if z is not None else None
    rif_x = [r for r in rif_x if r[3] is not None and (r[7] in ('GB', 'NO', 'SE', 'FI') or r[3] >= 400)]   # Scottish bothies and Nordic huts sit low
    log('rifugi esteri', len(rif_x), {c: sum(r[7] == c for r in rif_x) for c in sorted(ABROAD_CC)})
except Exception as e: log('rifugi esteri non disponibili', repr(e)[:200]); rif_x = []
rif += rif_x
imp.sort(key=lambda r: r[0].lower()); rif.sort(key=lambda r: r[0].lower())
import re as _re
clean = lambda L: [[_re.sub(r'[<>`]', '', x.replace('&', '+').replace('"', '’')) if isinstance(x, str) else x for x in r] for r in L]   # OSM names are editable by anyone: never markup
imp, rif = clean(imp), clean(rif)
json.dump({'impianti': imp, 'rifugi': rif, 'gruppi': GR, 'fonte': 'Impianti: OpenSkiMap, © OpenStreetMap contributors (ODbL) · rifugi e bivacchi: ' + ' + '.join(src)}, open(OUT, 'w'), ensure_ascii=False, separators=(',', ':'))
log('scritti', len(imp), 'impianti e', len(rif), 'rifugi')

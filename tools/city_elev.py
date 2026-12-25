"""Height and position of the cities of the search (data/citta_eu.json, data/mondo.json). The point of a town in GeoNames can fall on the slope beside it (Tromsø: 506 m, on the
mountain across the strait, instead of about 10 m): the height is used to correct the temperature, so the forecast came out several degrees too cold.
1) the height of the ground (Copernicus DEM 90 m, Open-Meteo elevation API) at the point and at 8 points 1.2 km around it: a town that stands 100 m or more above some of them is checked;
2) its position and height in Wikidata (found by GeoNames id) are read; when the ground there is at least 60 m different, the town takes that position and that height, if the two sources agree.
Writes the corrected lists and OUT/city_elev.json (what changed, and what stays doubtful). data/comuni.json (Italy, position of the town hall) is only checked."""
import json, sys, time, math, io, zipfile, urllib.request, urllib.parse, urllib.error
from collections import defaultdict
OUT = sys.argv[1]; UA = {'User-Agent': 'Foreclime/1.0 (github.com/massimilianovitulli/stagionale)', 'Accept': 'application/sparql-results+json, application/json'}
def log(*a): print('[quote]', *a, flush=True)
def get(u, data=None, tries=6):
    for k in range(tries):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers=UA, data=data), timeout=90).read()
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504): time.sleep(20 * (k + 1)); continue
            log('errore', e.code, u[:80]); return None
        except Exception as e: time.sleep(8 * (k + 1))
    return None
def heights(P):
    o = []
    for i in range(0, len(P), 100):
        q = P[i:i + 100]; r = get('https://api.open-meteo.com/v1/elevation?latitude=' + ','.join('%.5f' % p[0] for p in q) + '&longitude=' + ','.join('%.5f' % p[1] for p in q)); e = json.loads(r)['elevation'] if r else [None] * len(q); o += e; time.sleep(.11)
        if i % 40000 == 0: log('quote lette', i, 'su', len(P))
    return o
def ring(la, lo, km=1.2): return [(la, lo)] + [(la + km * math.sin(a) / 111.2, lo + km * math.cos(a) / (111.2 * max(.05, math.cos(math.radians(la))))) for a in (k * math.pi / 4 for k in range(8))]
L = {f: json.load(open(f'data/{f}.json')) for f in ('citta_eu', 'mondo')}; IT = json.load(open('data/comuni.json')); rows = [(f, i, c[2], c[3], c[4]) for f in L for i, c in enumerate(L[f])] + [('comuni', i, c[2], c[3], c[4]) for i, c in enumerate(IT)]
H = heights([p for r in rows for p in ring(r[2], r[3])]); cand = []
for k, r in enumerate(rows):
    h = H[k * 9:k * 9 + 9]
    if h[0] is None or any(x is None for x in h): continue
    off = r[4] - h[0]
    if h[0] - min(h) >= 100 or abs(off) >= 60: cand.append((r, h))
log('località', len(rows), 'da controllare', len(cand), {f: sum(1 for r, h in cand if r[0] == f) for f in ('citta_eu', 'mondo', 'comuni')})
z = zipfile.ZipFile(io.BytesIO(get('https://download.geonames.org/export/dump/cities500.zip'))); G = defaultdict(list)
for l in z.read('cities500.txt').decode().splitlines(): a = l.split('\t'); G[(round(float(a[4]), 1), round(float(a[5]), 1))].append((a[0], float(a[4]), float(a[5]), a[1], a[2], a[8]))
def gid(c):
    b = None
    for dy in (-.1, 0, .1):
        for dx in (-.1, 0, .1):
            for g in G.get((round(round(c[2], 1) + dy, 1), round(round(c[3], 1) + dx, 1)), []):
                d = math.hypot(g[1] - c[2], (g[2] - c[3]) * math.cos(math.radians(c[2])))
                if d < .03 and (c[7] in (g[3], g[4]) or c[0] in (g[3], g[4]) or d < .002) and (b is None or d < b[0]): b = (d, g[0])
    return b and b[1]
ids = {}
for r, h in cand:
    if r[0] != 'comuni':
        g = gid(L[r[0]][r[1]])
        if g: ids[(r[0], r[1])] = g
log('trovate in GeoNames', len(ids)); W = {}; I = sorted(set(ids.values()))
for i in range(0, len(I), 150):
    q = 'SELECT ?g ?c ?e WHERE { VALUES ?g { ' + ' '.join(f'"{x}"' for x in I[i:i + 150]) + ' } ?s wdt:P1566 ?g; wdt:P625 ?c. OPTIONAL { ?s wdt:P2044 ?e } }'
    r = get('https://query.wikidata.org/sparql?format=json&query=' + urllib.parse.quote(q))
    for b in (json.loads(r)['results']['bindings'] if r else []):
        lo, la = map(float, b['c']['value'][6:-1].split()); W.setdefault(b['g']['value'], []).append((la, lo, float(b['e']['value']) if 'e' in b else None))
    time.sleep(1)
log('trovate in Wikidata', len(W)); todo = []
for (r, h) in cand:
    g = ids.get((r[0], r[1]))
    for w in W.get(g, [])[:1]:
        if math.hypot(w[0] - r[2], (w[1] - r[3]) * math.cos(math.radians(r[2]))) * 111 < 9: todo.append((r, h, w))
E = heights([(w[0], w[1]) for _, _, w in todo]); ch, dubbi = [], []
for (r, h, w), e in zip(todo, E):
    c = L[r[0]][r[1]]
    if e is None: continue
    if abs(e - c[4]) < 60: continue
    if w[2] is not None and abs(w[2] - e) > 150: dubbi.append([c[0], c[1], c[4], round(e), w[2]]); continue
    ch.append([c[0], c[1], c[5], c[2], c[3], c[4], round(w[0], 4), round(w[1], 4), round(e), w[2]]); c[2], c[3], c[4] = round(w[0], 4), round(w[1], 4), round(e)
ch.sort(key=lambda x: -x[2]); it = [[IT[r[1]][0], IT[r[1]][1], r[4], h[0], min(h)] for r, h in cand if r[0] == 'comuni' and abs(r[4] - h[0]) >= 100]
for f in L: json.dump(L[f], open(f'data/{f}.json', 'w'), ensure_ascii=False, separators=(',', ':'))
json.dump({'corrette': ch, 'dubbie': dubbi, 'comuni': it}, open(f'{OUT}/city_elev.json', 'w'), ensure_ascii=False); log('corrette', len(ch), 'dubbie', len(dubbi), 'comuni italiani con quota diversa dal terreno di 100 m o più', len(it)); [log(*x) for x in ch[:40]]

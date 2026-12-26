"""Heights of the towns of all our lists against the official ones (Wikidata: town hall for Italy, by ISTAT code; the rest by GeoNames id). A terrain model at 90 m sees roofs in the big towns (New York 57 m, Tokyo 44 m)
and the slope beside the square in the hill towns (Matera 427 m instead of 401 m). The official height is taken when it fits the ground: between the lowest and the highest within 400 m of the point (averages of a whole municipality stay out).
Without an official one, in towns of 100,000 or more, the lower quarter of the ground within 400 m (streets, not roofs).   python tools/city_official.py OUT   (writes data/*.json, data/quote.json and OUT/city_official.json)"""
import json, sys, time, math, io, re, zipfile, os, collections, unicodedata, urllib.request, urllib.parse, concurrent.futures as cf
OUT = sys.argv[1]; UA = {'User-Agent': 'Foreclime/1.0 (github.com/massimilianovitulli/stagionale)', 'Accept': 'application/sparql-results+json, */*'}; log = lambda *a: print('[quote]', *a, flush=True)
def get(u, data=None, tries=5):
    for k in range(tries):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers=UA, data=data), timeout=100).read()
        except Exception as e: err = repr(e)[:100]; time.sleep(8 * (k + 1))
    log('errore', u[:60], err); return None
def sq(q):
    r = get('https://query.wikidata.org/sparql', urllib.parse.urlencode({'query': q, 'format': 'json'}).encode())
    try: return json.loads(r)['results']['bindings']
    except Exception as e: log('sparql', repr(e)[:80]); return []
pt = lambda b: tuple(float(x) for x in b['c']['value'][6:-1].split())[::-1] if b['c']['value'].startswith('Point') else None
nm = lambda s: re.sub(r'[^a-z]', '', unicodedata.normalize('NFD', s.lower()).encode('ascii', 'ignore').decode())
os.environ.update(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR', CPL_VSIL_CURL_ALLOWED_EXTENSIONS='.tif', GDAL_HTTP_MAX_RETRY='3', GDAL_HTTP_RETRY_DELAY='2', GDAL_HTTP_TIMEOUT='60', AWS_NO_SIGN_REQUEST='YES')
def ground(P, km=1.2):
    """(at the point, lowest and highest within 1.2 km, lower quarter within 400 m), Copernicus DEM 90 m"""
    import rasterio, numpy as np; from rasterio.windows import from_bounds
    G = collections.defaultdict(list); o = [None] * len(P)
    for i, (la, lo) in enumerate(P): G[(math.floor(la), math.floor(lo))].append(i)
    def one(t):
        y, x = t; k = f"Copernicus_DSM_COG_30_{'N' if y >= 0 else 'S'}{abs(y):02d}_00_{'E' if x >= 0 else 'W'}{abs(x):03d}_00_DEM"
        try:
            with rasterio.open(f'/vsicurl/https://copernicus-dem-90m.s3.amazonaws.com/{k}/{k}.tif') as d:
                for i in G[t]:
                    la, lo = P[i]
                    def w(q): dy = q / 111.2; dx = dy / max(.05, math.cos(math.radians(la))); return d.read(1, window=from_bounds(max(x, lo - dx), max(y, la - dy), min(x + 1, lo + dx), min(y + 1, la + dy), d.transform))
                    A, B, C = w(km), w(.4), w(.09)
                    if A.size and B.size and C.size: o[i] = (float(np.median(C)), float(A.min()), float(A.max()), float(np.percentile(B, 25)), float(B.min()), float(B.max()), float(np.percentile(B, 75) - np.percentile(B, 25)))
        except Exception as e:
            if '404' not in str(e) and 'not recognized' not in str(e) and 'does not exist' not in str(e): log(k, repr(e)[:90])
    list(cf.ThreadPoolExecutor(24).map(one, G)); return o
NM = ['citta_eu', 'mondo', 'nordamerica', 'caraibi', 'giapponecorea', 'sudestasiatico', 'europa', 'comuni']; L = {f: json.load(open(f'data/{f}.json')) for f in NM}
P = sorted({(c[2], c[3]) for f in NM for c in L[f]}); g = dict(zip(P, ground(P))); log('punti', len(P), 'con terreno', sum(v is not None for v in g.values()))
IT = collections.defaultdict(list)
for b in sq('SELECT ?l ?c ?e WHERE { ?s wdt:P635 ?i; wdt:P625 ?c; wdt:P2044 ?e; rdfs:label ?l. FILTER(lang(?l)="it") }'):
    q = pt(b)
    if q: IT[nm(b['l']['value'])].append((*q, float(b['e']['value'])))
z = zipfile.ZipFile(io.BytesIO(get('https://download.geonames.org/export/dump/cities500.zip'))); G = collections.defaultdict(list)
for l in z.read('cities500.txt').decode().splitlines(): a = l.split('\t'); G[(round(float(a[4]), 1), round(float(a[5]), 1))].append((a[0], float(a[4]), float(a[5]), a[1], a[2]))
def gid(c):
    b = None
    for dy in (-.1, 0, .1):
        for dx in (-.1, 0, .1):
            for q in G.get((round(round(c[2], 1) + dy, 1), round(round(c[3], 1) + dx, 1)), []):
                d = math.hypot(q[1] - c[2], (q[2] - c[3]) * math.cos(math.radians(c[2])))
                if d < .04 and (c[7] in (q[3], q[4]) or c[0] in (q[3], q[4]) or d < .002) and (b is None or d < b[0]): b = (d, q[0])
    return b and b[1]
ids = {}
for f in NM[:-1]:
    for c in L[f]:
        if (c[2], c[3]) not in ids: ids[(c[2], c[3])] = gid(c)
I = sorted({v for v in ids.values() if v}); log('GeoNames', len(I), 'su', len(ids)); W = collections.defaultdict(list)
for i in range(0, len(I), 400):
    for b in sq('SELECT ?g ?c ?e WHERE { VALUES ?g { ' + ' '.join(f'"{x}"' for x in I[i:i + 400]) + ' } ?s wdt:P1566 ?g; wdt:P625 ?c; wdt:P2044 ?e }'):
        q = pt(b)
        if q: W[b['g']['value']].append((*q, float(b['e']['value'])))
    time.sleep(1)
log('Wikidata: comuni', len(IT), 'città', len(W)); ch = []; Q = {}; src = collections.Counter(); QO = json.load(open('data/quote.json'))
for f in NM:
    for c in L[f]:
        k = (c[2], c[3]); h = g.get(k)
        if h is None: src['senza terreno'] += 1; continue
        w = [q[2] for q in (IT.get(nm(c[0]), []) if f == 'comuni' else W.get(ids.get(k), [])) if math.hypot(q[0] - c[2], (q[1] - c[3]) * math.cos(math.radians(c[2]))) * 111 < 9]
        flat = h[6] <= 14      # half of the ground within 400 m is within 14 m: a tall roof or two do not make a hill
        w = [e for e in w if (abs(e - h[3]) <= 12 if flat else h[4] - 8 <= e <= h[5] + 3 or (h[1] - 5 <= e <= h[2] + 5 and abs(e - h[0]) <= 60)) and (f == 'comuni' or abs(e - h[0]) <= 35)]
        if w: e = min(w, key=lambda e: abs(e - min(h[0], h[3]))); src['ufficiale'] += 1
        elif flat: e = min(h[0], h[3]); src['strada'] += 1
        else: e = c[4]; src['terreno'] += 1
        e = round(e if c[0] != 'Milano' else 122)      # Milan: the value of the municipality; Wikidata has 138
        if abs(e - c[4]) >= 1:
            if not w and abs(e - c[4]) >= 60: continue      # without an official height a big change is not trusted
            ch.append([f, c[0], c[1], c[5], c[4], e, 'uff' if w else 'mod'])
            if f != 'comuni' and abs(e - c[4]) >= 8 and c[5] >= 20000: Q[k] = [c[7], c[1], c[2], c[3], c[2], c[3], e]
            c[4] = e
for q in QO:      # the towns moved in December keep their row, with the new height
    k = (q[4], q[5]); m = next((c[4] for f in NM[:-1] for c in L[f] if (c[2], c[3]) == k), None)
    if m is not None: q[6] = m
have = {(q[2], q[3]) for q in QO}; QN = QO + [q for k, q in Q.items() if k not in have]
for f in NM: json.dump(L[f], open(f'data/{f}.json', 'w'), ensure_ascii=False, separators=(',', ':'))
json.dump(QN, open('data/quote.json', 'w'), ensure_ascii=False, separators=(',', ':')); ch.sort(key=lambda x: -x[3]); json.dump(ch, open(f'{OUT}/city_official.json', 'w'), ensure_ascii=False)
D = [abs(x[4] - x[5]) for x in ch]; log(dict(src), 'cambiate', len(ch), 'di 20 m o più', sum(d >= 20 for d in D), 'di 50 o più', sum(d >= 50 for d in D), 'righe quote', len(QN)); [log(*x) for x in ch[:45]]; [log('IT', *x[1:]) for x in [x for x in ch if x[0] == 'comuni'][:45]]

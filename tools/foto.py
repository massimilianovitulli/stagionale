"""One-off: main image (Wikidata P18, files on Wikimedia Commons) of every Italian comune, keyed by 'name|province'."""
import json, urllib.request, urllib.parse, sys
UA = {'User-Agent': 'season-weatherz/1.0 (https://massimilianovitulli.github.io/stagionale/)', 'Accept': 'application/sparql-results+json'}
Q = """SELECT ?istat ?img WHERE { ?c wdt:P635 ?istat; wdt:P18 ?img. }"""
def sparql(q):
    u = 'https://query.wikidata.org/sparql?format=json&query=' + urllib.parse.quote(q)
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=300) as r: return json.loads(r.read())['results']['bindings']
rows = sparql(Q)
print('risultati Wikidata', len(rows))
img = {}
for r in rows:
    code = r['istat']['value'].zfill(6); f = urllib.parse.unquote(r['img']['value'].split('/')[-1])
    img.setdefault(code, f)
topo = json.load(open('data/geo/comuni.topo.json')); obj = next(iter(topo['objects'].values()))
out = {}; miss = 0
for g in obj['geometries']:
    p = g['properties']; f = img.get(p['com_istat_code'])
    if f: out[p['name'] + '|' + p['prov_acr']] = f
    else: miss += 1
json.dump(out, open('data/geo/foto.json', 'w'), ensure_ascii=False, separators=(',', ':'))
print('comuni con foto', len(out), 'senza', miss)

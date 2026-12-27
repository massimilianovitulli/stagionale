#!/usr/bin/env python3
"""data/sci_top.json: the largest ski area of each region [name, lat, lon, base, top, country, region], for the box of the skier in the Home.
Usage: sci_top.py km.txt      km.txt = name|top|kilometres of downhill runs (statistics of OpenSkiMap, ODbL)"""
import json, re, sys
K = {}
for l in open(sys.argv[1]):
    q = l.rstrip('\n').rsplit('|', 2)
    if len(q) == 3: K[(q[0], q[1])] = float(q[2])
P = json.loads(re.search(r'const PROV_FULL = (\{.*?\});', open('index.html').read())[1]); B = {}
for r in json.load(open('data/geo/montagna.json'))['impianti']:
    k = K.get((r[0], str(r[4]))); cc = r[6] or 'IT'; g = P.get(r[5], ['', ''])[1] if cc == 'IT' else r[7]
    if k and g and k > B.get((cc, g), (0,))[0]: B[(cc, g)] = (k, [re.split(r' \(| – |, ', r[0].strip('’'))[0], *r[1:5], cc, g])
json.dump([v[1] for v in B.values()], open('data/sci_top.json', 'w'), ensure_ascii=False, separators=(',', ':'))
for (c, g), v in sorted(B.items()):
    if c == 'IT': print(g, v)
print(len(B))

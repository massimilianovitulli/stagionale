#!/usr/bin/env python3
"""Road data for the navigator, all from public sources, written to the branch `strade`:
 cam.json   fixed speed cameras in Italy, from OpenStreetMap (ODbL). ITALY ONLY on purpose: in Switzerland, France, Germany and other countries warning a driver
            about cameras is forbidden or restricted, so no camera outside Italy is ever collected or shown.
 lav.json   road works, closures, accidents and queues: CCISS Viaggiare Informati (public RSS, Italy, placed between two motorway exits known to OpenStreetMap), Autostrada del Brennero (Open Data Hub),
            Die Autobahn (Germany), DGT (Spain), Bison Futé (France, Licence Ouverte)
Usage: strade.py out_dir [prev_dir]"""
import sys, os, re, json, time, html, math, unicodedata, urllib.request, urllib.parse, datetime as dt, xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
OUT = sys.argv[1]; PREV = sys.argv[2] if len(sys.argv) > 2 else ''; os.makedirs(OUT, exist_ok=True); NOW = time.time()
def get(u, data=None, to=90, n=2):
    for k in range(n):
        try: return urllib.request.urlopen(urllib.request.Request(u, data=data, headers={'User-Agent': 'foreclime.com (weather app; road works on the route)'}), timeout=to).read()
        except Exception as e: err = e; time.sleep(4)
    raise RuntimeError(f'{u[:90]}: {err!r}')
def over(q):
    for h in ('https://overpass-api.de/api/interpreter', 'https://overpass.private.coffee/api/interpreter'):
        try: return json.loads(get(h, urllib.parse.urlencode({'data': q}).encode(), 240, 1))['elements']
        except Exception as e: print('overpass', h, repr(e)[:120])
    return None
def prev(f):
    try: return json.load(open(os.path.join(PREV, f)))
    except Exception: return None
def km(a, b, c, d): return math.hypot((c - a) * math.cos(math.radians((b + d) / 2)) * 111.32, (d - b) * 110.57)
def save(f, o): json.dump(o, open(os.path.join(OUT, f), 'w'), ensure_ascii=False, separators=(',', ':')); print(f, os.path.getsize(os.path.join(OUT, f)) // 1024, 'kB')
# ---- cameras and exits: once a week
AREA = '[out:json][timeout:220];area["ISO3166-1"=IT][admin_level=2]->.a;'
def weekly(f, fn, days=6.5):
    p = prev(f)
    if p and NOW - p['t'] < days * 86400: save(f, p); return p
    try:
        d = fn()
        if d: o = {'t': int(NOW), 'd': d}; save(f, o); return o
    except Exception as e: print(f, repr(e)[:160])
    if p: save(f, p)
    return p or {'t': 0, 'd': []}
def cams():
    E = over(AREA + 'node[highway=speed_camera](area.a);out;')
    if not E or len(E) < 3000: return None
    out = []
    for e in sorted(E, key=lambda e: 'maxspeed' not in e.get('tags', {})):   # two nodes of the same device within 60 m: keep the one with the limit
        t = e.get('tags', {}); m = re.match(r'\d+', t.get('maxspeed', '')); v = int(m[0]) if m and 20 <= int(m[0]) <= 130 else 0; x, y = round(e['lon'], 5), round(e['lat'], 5); out.append([x, y, v])
    G = {}; R = []
    for c in out:
        k = (int(c[0] * 500), int(c[1] * 500)); near = [q for i in (-1, 0, 1) for j in (-1, 0, 1) for q in G.get((k[0] + i, k[1] + j), [])]
        if any(km(c[0], c[1], q[0], q[1]) < .06 and (not c[2] or c[2] == q[2]) for q in near): continue
        G.setdefault(k, []).append(c); R.append(c)
    print('autovelox', len(E), '->', len(R)); return R
def norm(s):
    s = unicodedata.normalize('NFKD', s.lower()).encode('ascii', 'ignore').decode(); s = re.sub(r"\b(svincolo|casello|uscita|raccordo|allacciamento|barriera|di|del|della|dell|d|area|servizio)\b", ' ', re.sub(r"[^a-z0-9]+", ' ', s)); return ' '.join(s.split())
def exits():
    E = over(AREA + 'node[highway=motorway_junction][name](area.a);out;')
    return [[norm(e['tags']['name']), round(e['lon'], 4), round(e['lat'], 4)] for e in E if norm(e['tags']['name'])] if E and len(E) > 1500 else None
weekly('cam.json', cams); EX = {}
for n, x, y in weekly('uscite.json', exits, 27)['d']: EX.setdefault(n, []).append((x, y))
KIND = [('i', r'incident|accident|unfall'), ('x', r'chius|sbarrat|closed|closure|sperrung|cortad|interrott'), ('l', r'lavori|cantier|works|baustelle|obras|manutenz|maintenance|personale su strada'), ('q', r'cod[ae]\b|rallentat|queue|stau|traffic')]
def kind(t): return next((k for k, r in KIND if re.search(r, t, re.I)), None)
W, SRC = [], {}
def add(src, n): SRC[src] = n; print(src, n)
MES = {m: i + 1 for i, m in enumerate('gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre'.split())}
def cciss():
    R = ET.fromstring(get('https://www.cciss.it/rss')); n = tot = 0
    for it in R.iter('item'):
        road = (it.findtext('title') or '').strip(); d = html.unescape(html.unescape(it.findtext('description') or '')); d = re.sub(r'<[^>]+>|\(Fonte[^)]*\)|\xa0', ' ', d); d = re.sub(r'\s+', ' ', d).strip(); body = d[len(road):].strip() if d.startswith(road) else d; k = kind(re.split(r'\btra\b|\bdalle\b', body)[0] or body) or kind(body); tot += 1
        if not k: continue
        m = re.search(r'\btra (.+?) e (.+?)(?: in direzione (.+))?$', body); names = [m[1], m[2]] if m else re.findall(r'(Svincolo [A-Z][^,;(]*?)(?= in direzione| e |$)', body)[:1]
        P = [EX.get(norm(re.sub(r'^[\d.,]+ km (prima|dopo)( di)? ', '', x)), []) for x in names]
        if len(P) == 2 and P[0] and P[1]: a, b = min(((a, b) for a in P[0] for b in P[1]), key=lambda q: km(*q[0], *q[1])); 
        elif P and any(P): L = next(q for q in P if q); a, b = L[0], None; 
        else: continue
        if b and km(*a, *b) > 60: continue
        if not b and any(km(*a, *q) > 5 for q in next(q for q in P if q)): continue   # the same name in two places: no guess
        end = 0; q = re.search(r'alle (\d+):(\d+) del (\d+) (\w+) (\d{4})', body)
        if q and q[4] in MES: end = int(dt.datetime(int(q[5]), MES[q[4]], int(q[3]), int(q[1]), int(q[2])).timestamp()) - 3600 * (2 if 3 < MES[q[4]] < 11 else 1)
        if end and end < NOW: continue
        cl = lambda s: re.sub(r'^(Svincolo|Casello) ', '', s).strip(); W.append([*a, *(b or (None, None)), k, road.split(' ')[0] if re.match(r'(A|SS|RA|T|E)\d', road) else road, f'{cl(names[0])} – {cl(names[1])}' if m else cl(names[0]), end, 'CCISS']); n += 1
    add('CCISS', n); print('  su', tot)
def a22():
    n = 0; J = json.loads(get('https://tourism.api.opendatahub.com/v1/Announcement?pagesize=400&active=true&source=a22&rawsort=-StartTime')); print('  a22 tot', J['TotalResults'], json.dumps(J['Items'][0], ensure_ascii=False)[-1500:] if J['Items'] else '')
    for i in J['Items']:
        e = i.get('EndTime'); s = i.get('StartTime') or ''; T = ' '.join(str(v) for v in ((i.get('Detail') or {}).get('it') or {}).values() if v) + ' ' + ' '.join(i.get('TagIds') or []) + json.dumps(i.get('Mapping') or {}); k = kind(T); g = ((i.get('Geo') or {}).get('position') or {}).get('Geometry') or ''
        P = [tuple(map(float, p.split()[:2])) for p in re.findall(r'-?\d+\.\d+ -?\d+\.\d+', g)]
        if not k or not P: continue
        try: end = int(dt.datetime.fromisoformat(e.replace('Z', '+00:00')[:19] + '+00:00').timestamp()) if e else 0
        except Exception: end = 0
        if (end and end < NOW) or s[:10] > dt.date.today().isoformat() or (not end and s[:10] < (dt.date.today() - dt.timedelta(days=2)).isoformat()): continue
        W.append([round(P[0][0], 4), round(P[0][1], 4), round(P[-1][0], 4) if len(P) > 1 else None, round(P[-1][1], 4) if len(P) > 1 else None, k, 'A22', re.sub(r'\s+', ' ', str(((i.get('Detail') or {}).get('it') or {}).get('Title') or ''))[:70], end, 'A22']); n += 1
    add('A22', n)
def autobahn():
    R = [r.strip() for r in json.loads(get('https://verkehr.autobahn.de/o/autobahn/'))['roads']]; n = 0
    def one(q):
        r, s = q
        try: return r, s, json.loads(get(f'https://verkehr.autobahn.de/o/autobahn/{urllib.parse.quote(r)}/services/{s}', to=40)).get('roadworks' if s == 'roadworks' else s, [])
        except Exception: return r, s, []
    with ThreadPoolExecutor(4) as ex:
        for r, s, L in ex.map(one, [(r, s) for r in R for s in ('roadworks', 'closure')]):
            for w in L:
                if w.get('future'): continue
                try: a = [float(v) for v in w['extent'].split(',')]
                except Exception: continue
                y0, x0, y1, x1 = a if len(a) == 4 else (*a, None, None); two = y1 is not None and km(x0, y0, x1, y1) > .15
                W.append([round(x0, 4), round(y0, 4), round(x1, 4) if two else None, round(y1, 4) if two else None, 'x' if s == 'closure' or w.get('isBlocked') == 'true' else 'l', r, re.sub(r'^.*?\|\s*', '', w.get('title', ''))[:70], 0, 'Autobahn GmbH']); n += 1
    add('Autobahn GmbH', n)
def datex(src, u, road_tags):
    n = 0; root = ET.fromstring(get(u, to=120)); L = lambda e: e.tag.split('}')[-1]
    for r in root.iter():
        if L(r) != 'situationRecord': continue
        ty = next((v for a, v in r.attrib.items() if a.endswith('type')), ''); tx = {}; P = []; la = None
        for e in r.iter():
            t, v = L(e), (e.text or '').strip()
            if t == 'latitude': la = v
            elif t == 'longitude' and la: P.append((round(float(v), 4), round(float(la), 4))); la = None
            elif v and t not in tx: tx[t] = v
        S = ' '.join([ty, *[tx.get(q, '') for q in ('causeType', 'roadMaintenanceType', 'constructionWorkType', 'detailedCauseType', 'roadOrCarriagewayOrLaneManagementType', 'accidentType', 'abnormalTrafficType')]]); C = re.sub(r'([a-z])([A-Z])', r'\1 \2', S)
        k = 'i' if re.search('accident', S, re.I) else 'x' if re.search('roadClosed|carriagewayClosures', S) else 'l' if re.search('works|maintenance|resurfac|construction', S, re.I) else 'q' if re.search('AbnormalTraffic|queu|stationary', S, re.I) else None
        if not k or not P: continue
        try: end = int(dt.datetime.fromisoformat(tx['overallEndTime'].replace('Z', '+00:00')).timestamp()) if 'overallEndTime' in tx else 0
        except Exception: end = 0
        try:
            if 'overallStartTime' in tx and dt.datetime.fromisoformat(tx['overallStartTime'].replace('Z', '+00:00')).timestamp() > NOW + 7200: continue
        except Exception: pass
        if (end and end < NOW) or tx.get('validityStatus') == 'suspended': continue
        a, b = P[0], P[-1]; two = km(*a, *b) > .15; W.append([*a, *(b if two else (None, None)), k, next((tx[q] for q in road_tags if q in tx), '')[:20], '', end, src]); n += 1
    add(src, n)
for f in (cciss, a22, autobahn, lambda: datex('DGT', 'https://nap.dgt.es/datex2/v3/dgt/SituationPublication/datex2_v36.xml', ('roadName', 'roadNumber')), lambda: datex('Bison Futé', 'http://tipi.bison-fute.gouv.fr/bison-fute-ouvert/publicationsDIR/Evenementiel-DIR/grt/RRN/content.xml', ('roadNumber', 'roadName'))):
    try: f()
    except Exception as e: print('FONTE NON LETTA', repr(e)[:200])
P0 = prev('lav.json')   # a source that did not answer keeps its previous list for three hours
if P0:
    for s, t in P0.get('at', {}).items():
        if s not in SRC and NOW - t < 10800: L = [w for w in P0['w'] if w[8] == s and (not w[7] or w[7] > NOW)]; W += L; SRC[s] = -len(L)
at = {s: int(NOW) if n >= 0 else P0['at'][s] for s, n in SRC.items()}; seen = set(); W = [w for w in W if not (json.dumps(w[:6]) in seen or seen.add(json.dumps(w[:6])))]
save('lav.json', {'t': int(NOW), 'at': at, 'w': W}); print({k: sum(w[4] == k for w in W) for k in 'lxiq'}, W[:3])
if not W: sys.exit(1)

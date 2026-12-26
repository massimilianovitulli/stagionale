"""Courses of the rivers of the page "Fiumi e laghi" from OpenStreetMap (ODbL), through Overpass: for each place of tools/fiumi.py the waterway relation passing there, its ways joined from the source to the mouth.
  python tools/fiumi_linee.py OUT.json      [{n: [names used by fiumi.py], id, km, g: line (polyline, 4 decimals), downstream}]      run once; the file lives in data/geo/fiumi.json"""
import json, math, os, sys, time, urllib.request, urllib.parse
R0 = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fiumi.py'), encoding='utf8').read().split("R = '''")[1].split("'''")[0]
S = ['https://overpass.private.coffee/api/interpreter', 'https://overpass-api.de/api/interpreter']; AL = {'Pescara': '(Aterno[- /]*)?Pescara', 'Simeto': '.*Simeto', 'Loira': 'Loire', 'Duero': '(R[ií]o )?(Duero|Douro).*', 'Guadalquivir': '(R[ií]o )?Guadalquivir', 'Meno': 'Main', 'Oder': '(Oder|Odra).*', 'Moldava': 'Vltava', 'Sava': '(Sava|Save).*', 'Garigliano': 'Liri', 'Dnepr': '(Dnepr|Dnipro)', 'Aliakmonas': '(Aliakmonas|Aliacmone|Haliacmon)', 'Axios': '(Axios|Vardar)', 'Fiume Azzurro': 'yangtze', 'Fiume Giallo': 'yellow river', 'San Lorenzo': 'saint lawrence', 'Rio delle Amazzoni': 'amazon', 'Bacchiglione': 'bacchiglione'}; T0 = time.time()
def ask(q):
    for k in range(4):
        try: return json.loads(urllib.request.urlopen(urllib.request.Request(S[k % 2], data=urllib.parse.urlencode({'data': q}).encode(), headers={'User-Agent': 'Foreclime/1.0 (github.com/massimilianovitulli/stagionale)'}), timeout=70).read())
        except Exception as e: print('  attesa', S[k % 2][8:30], repr(e)[:80], round(time.time() - T0), flush=True); time.sleep(6 + 6 * k)
    return None
def km(a, b): return 111.2 * math.hypot(a[0] - b[0], (a[1] - b[1]) * math.cos(math.radians((a[0] + b[0]) / 2)))
def ln(P): return sum(km(P[i], P[i + 1]) for i in range(len(P) - 1))
def simp(P, tol):
    keep = [False] * len(P); keep[0] = keep[-1] = True; st = [(0, len(P) - 1)]
    while st:
        a, b = st.pop()
        if b - a < 2: continue
        (y0, x0), (y1, x1) = P[a], P[b]; c = math.cos(math.radians(y0)); dx, dy = (x1 - x0) * c, y1 - y0; L = math.hypot(dx, dy) or 1e-12; m = -1; k = a
        for i in range(a + 1, b):
            px, py = (P[i][1] - x0) * c, P[i][0] - y0; t = max(0, min(1, (px * dx + py * dy) / L / L)); d = math.hypot(px - t * dx, py - t * dy)
            if d > m: m, k = d, i
        if m > tol: keep[k] = True; st += [(a, k), (k, b)]
    return [p for p, q in zip(P, keep) if q]
def enc(P):
    o, a, b = [], 0, 0
    for la, lo in P:
        for v, p in ((round(la * 1e4), a), (round(lo * 1e4), b)):
            d = v - p; d = ~(d << 1) if d < 0 else d << 1
            while d >= 32: o.append(chr((32 | d & 31) + 63)); d >>= 5
            o.append(chr(d + 63))
        a, b = round(la * 1e4), round(lo * 1e4)
    return ''.join(o)
def dec(s):
    v, i = [], 0
    while i < len(s):
        r = k = 0
        while True:
            c = ord(s[i]) - 63; i += 1; r |= (c & 31) << k; k += 5
            if c < 32: break
        v.append(~(r >> 1) if r & 1 else r >> 1)
    o, a, b = [], 0, 0
    for i in range(0, len(v), 2): a += v[i]; b += v[i + 1]; o.append((a / 1e4, b / 1e4))
    return o
def chain(W, at, gap=4):
    """ways (lists of points, in the direction of the water) joined up and down from the one nearest the place"""
    key = lambda p: (round(p[0], 6), round(p[1], 6)); L = [ln(w) for w in W]; st, en = {}, {}
    for i, w in enumerate(W): st.setdefault(key(w[0]), []).append(i); en.setdefault(key(w[-1]), []).append(i)
    s = min(range(len(W)), key=lambda i: min(km(p, at) for p in W[i])); use = {s}; P = list(W[s])
    for side in (1, 0):
        while True:
            e = P[-1] if side else P[0]; C = [i for i in (st if side else en).get(key(e), []) if i not in use]
            if not C:   # a lake or a missing piece: the nearest end within 4 km
                d, i = min(((km(W[i][0] if side else W[i][-1], e), i) for i in range(len(W)) if i not in use), default=(9, 0))
                if d > gap: break
                C = [i]
            i = max(C, key=lambda i: L[i]); use.add(i); P = P + W[i][1:] if side else W[i][:-1] + P
    return P
if __name__ == '__main__':
    O, seen = [], {}
    O = json.load(open(os.environ['GIA'])) if os.environ.get('GIA') else []; [o.update(P=dec(o['g'])) for o in O]
    def save(): json.dump([{k: v for k, v in o.items() if k != 'P'} for o in O], open(sys.argv[1], 'w'), ensure_ascii=False, separators=(',', ':'))
    for l in R0.strip().split('\n'):
        if time.time() - T0 > float(os.environ.get('SECONDI', '1500')): print('tempo finito', flush=True); break
        n, p, c, la, lo, m = l.split('|'); la, lo = float(la), float(lo)
        near = [o for o in O if n in o['n'] and min(km(q, (la, lo)) for q in o['P']) < 5]
        if near: print('già', n, p); continue
        if not (34 < la < 72 and -12 < lo < 42): continue   # the rest of the world comes from Natural Earth (ne() below)
        nm = AL.get(n, n) ; j = ask(f'[out:json][timeout:60];(rel[type=waterway]["name:it"~"^(Fiume )?{nm}$",i]({la - .12:.2f},{lo - .16:.2f},{la + .12:.2f},{lo + .16:.2f});rel[type=waterway][name~"^(Fiume |La |Le |Il )?{nm}$",i]({la - .12:.2f},{lo - .16:.2f},{la + .12:.2f},{lo + .16:.2f}););out geom;')
        E = [e for e in (j or {}).get('elements', []) if e['tags'].get('waterway', 'river') == 'river']
        if not E: print('NO', n, p, 'nessuna risposta' if j is None else 'non trovato', flush=True); continue
        best = max(E, key=lambda e: len(e['members'])); M = best['members']
        W = [[(q['lat'], q['lon']) for q in x['geometry'] if q] for x in M if x['type'] == 'way' and x.get('role', '') in ('main_stream', '') and x.get('geometry')]; W = [w for w in W if len(w) > 1]
        if not W: print('NO linee', n); continue
        P = chain(W, (la, lo)); T = ln(P)
        if sum(map(ln, W)) > 1.5 * T: P = chain(W, (la, lo), 60); T = ln(P)   # a big lake in the middle
        G = simp(P, .0012 if T < 300 else .002 if T < 900 else .004); o = {'n': [n], 'id': best['id'], 'P': P, 'km': round(T), 'g': enc(G)}; O.append(o); save()
        print(f'{n:14s} {p:16s} {best["tags"].get("name", "")[:24]:24s} vie {len(W):4d} km {T:6.0f} (somma {sum(map(ln, W)):6.0f}) punti {len(G)} dal posto {min(km(q, (la, lo)) for q in P):.1f} km', flush=True); time.sleep(1.5)
    save(); print(len(O), 'fiumi', os.path.getsize(sys.argv[1]) // 1024, 'KB')

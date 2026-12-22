"""Avalanche danger for the whole of Europe, from the bulletins collected by EAWS (European Avalanche Warning Services)
at static.avalanche.report: each warning service publishes in the common CAAMLv6 format, we keep per micro-region the
danger level (1-5, with the split by elevation), the highlights and the avalanche problems, plus the link to the service.
Output: LIVE/valanghe.json  {time, b: [bulletin], r: {region id: bulletin index}, src}
and, once, data/geo/valanghe_regioni.json with the micro-region outlines (rounded to 0.01°).
Runs at most once an hour (the bulletins come out once or twice a day)."""
import os, sys, json, time, re, datetime as dt, urllib.request
LIVE = sys.argv[1] if len(sys.argv) > 1 else 'live'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(LIVE, 'valanghe.json'); GEO = os.path.join(ROOT, 'data', 'geo', 'valanghe_regioni.json')
def log(*a): print('[valanghe]', *a, flush=True)
def tm(x):
    t = dt.datetime.fromisoformat(str(x).replace('Z', '+00:00'))
    return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)
def get(u, t=60):
    try: return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Foreclime/1.0'}), timeout=t).read()
    except Exception as e:
        if '404' not in str(e): log('non letto', u, str(e)[:80])
        return None
if os.path.exists(OUT) and time.time() - os.path.getmtime(OUT) < 50 * 60 and os.environ.get('FORCE') != '1':
    try:
        if time.time() - dt.datetime.fromisoformat(json.load(open(OUT))['time'].replace('Z', '+00:00')).timestamp() < 50 * 60: log('aggiornato da meno di un\'ora'); sys.exit(0)
    except Exception: pass
PROV = ['CH', 'AT-02', 'AT-03', 'AT-04', 'AT-05', 'AT-06', 'AT-07', 'AT-08', 'DE-BY', 'IT-21', 'IT-23', 'IT-25', 'IT-32-BZ', 'IT-32-TN', 'IT-34', 'IT-36', 'IT-57',
        'IT-MeteoMont', 'FR', 'SI', 'AD', 'ES', 'ES-CT-L', 'GB', 'NO', 'SE', 'FI', 'PL', 'SK', 'CZ']
LV = {'low': 1, 'moderate': 2, 'considerable': 3, 'high': 4, 'very_high': 5}
now = dt.datetime.now(dt.timezone.utc)
B, R = [], {}
for p in PROV:
    j = None
    for d in ([now + dt.timedelta(days=1)] if now.hour >= 15 else []) + [now, now - dt.timedelta(days=1)]:   # the evening bulletin is filed under the next day
        time.sleep(0.5); ds = d.strftime('%Y-%m-%d'); raw = get(f'https://static.avalanche.report/eaws_bulletins/{ds}/{ds}-{p}.json', 20)
        if not raw: continue
        j = json.loads(raw)
        # only bulletins valid now (or starting within the next 18 hours, for the evening issue)
        ok = [b for b in j.get('bulletins', []) if tm(b['validTime']['endTime']) > now]
        if ok: j['bulletins'] = ok; break
        j = None
    if not j: log('nessun bollettino valido per', p); continue
    n0 = len(B)
    for b in j['bulletins']:
        D = [(LV.get(x.get('mainValue')), x.get('elevation') or {}, x.get('validTimePeriod', 'all_day')) for x in b.get('dangerRatings', [])]
        D = [x for x in D if x[0]]
        if not D: continue
        pm = [x for x in D if x[2] != 'later'] or D   # morning / all day first; the afternoon rise is kept apart
        lo = max([x[0] for x in pm if 'upperBound' in x[1]] or [0]); hi = max([x[0] for x in pm if 'lowerBound' in x[1]] or [0])
        bound = next((x[1].get('lowerBound') or x[1].get('upperBound') for x in pm if x[1]), None)
        later = max([x[0] for x in D if x[2] == 'later'] or [0])
        pr = b.get('source', {}).get('provider', {}) if isinstance(b.get('source'), dict) else {}
        txt = lambda k: ((b.get(k) or {}).get('highlights') or '') if isinstance(b.get(k), dict) else ''
        B.append({'l': max(x[0] for x in D), 'lo': lo or None, 'hi': hi or None, 'z': bound, 'pm': later or None,
                  'pb': sorted({q.get('problemType') for q in b.get('avalancheProblems', []) if q.get('problemType')}),
                  'h': (b.get('highlights') or txt('avalancheActivity'))[:400], 'from': tm(b['validTime']['startTime']).strftime('%Y-%m-%dT%H:%MZ'), 'to': tm(b['validTime']['endTime']).strftime('%Y-%m-%dT%H:%MZ'),
                  'src': pr.get('name') or p, 'url': pr.get('website') or 'https://www.avalanches.org', 'lang': b.get('lang')})
        for r in b.get('regions', []):
            rid = r.get('regionID')
            if rid and (rid not in R or B[R[rid]]['l'] < B[-1]['l']): R[rid] = len(B) - 1
    log(p, 'bollettini', len(B) - n0)
# ---- Canada: Avalanche Canada (forecast regions of the mountain parks and backcountry), rating by elevation band
CLV = {'low': 1, 'moderate': 2, 'considerable': 3, 'high': 4, 'extreme': 5}
def cpb(v):
    v = (v or '').lower()
    return 'wind_slab' if 'wind' in v else 'persistent_weak_layers' if 'persistent' in v else 'wet_snow' if 'wet' in v else 'gliding_snow' if 'glid' in v else 'cornices' if 'cornice' in v else 'new_snow' if ('storm' in v or 'dry' in v or 'new' in v) else None
try:
    P_ = json.loads(get('https://api.avalanche.ca/forecasts/en/products', 90) or b'[]'); nC = 0
    for pr_ in P_:
        rep = pr_.get('report') or {}; aid = (pr_.get('area') or {}).get('id'); dr = (rep.get('dangerRatings') or [])
        if pr_.get('type') != 'avalancheforecast' or not aid or not dr: continue
        d0 = dr[0]; rt = {k: CLV.get(((d0.get('ratings') or {}).get(k) or {}).get('rating', {}).get('value')) for k in ('alp', 'tln', 'btl')}
        if not any(rt.values()): continue   # early season / no rating
        t0 = tm(d0['date']['value']); t1 = t0 + dt.timedelta(days=1)
        if t1 < now: continue
        B.append({'l': max(v for v in rt.values() if v), 'lo': rt['btl'], 'hi': rt['alp'], 'z': None, 'pm': None, 'alp': rt['alp'], 'tln': rt['tln'], 'btl': rt['btl'],
                  'pb': sorted({x for x in (cpb(((q.get('type') or {}).get('value') if isinstance(q.get('type'), dict) else q.get('type'))) for q in rep.get('problems') or []) if x}),
                  'h': re.sub(r'<[^>]+>', ' ', rep.get('highlights') or '').strip()[:400], 'from': tm(rep.get('dateIssued') or d0['date']['value']).strftime('%Y-%m-%dT%H:%MZ'), 'to': t1.strftime('%Y-%m-%dT%H:%MZ'),
                  'src': 'Avalanche Canada', 'url': pr_.get('url') or 'https://avalanche.ca', 'lang': 'en', 'ca': 1})
        R['CA-' + aid[:16]] = len(B) - 1; nC += 1
    log('Avalanche Canada bollettini', nC)
except Exception as e: log('Avalanche Canada non letto', repr(e)[:120])
# ---- United States: the forecast zones of the US avalanche centres, through the avalanche.org map layer (danger 1-5, -1 = no rating)
US_G = {}
try:
    g = json.loads(get('https://api.avalanche.org/v2/public/products/map-layer', 90) or b'{}'); nU = 0
    for f in g.get('features', []):
        q = f.get('properties') or {}; lv = q.get('danger_level'); fid = 'US-' + str(f.get('id') or q.get('name'))
        geo = f.get('geometry') or {}; polys = geo.get('coordinates', []) if geo.get('type') == 'MultiPolygon' else [geo.get('coordinates', [])] if geo.get('type') == 'Polygon' else []
        P = []
        for poly in polys:
            ring = []
            for x, y, *_ in poly[0]:
                q_ = [round(round(x / 0.02) * 0.02, 2), round(round(y / 0.02) * 0.02, 2)]
                if not ring or ring[-1] != q_: ring.append(q_)
            if len(ring) >= 4: P.append(ring)
        if P: US_G[fid] = P
        if not isinstance(lv, int) or lv < 1: continue
        try: t1 = tm(q.get('end_date')) if q.get('end_date') else now + dt.timedelta(hours=24)
        except Exception: t1 = now + dt.timedelta(hours=24)
        if t1 < now: continue
        B.append({'l': min(lv, 5), 'lo': None, 'hi': None, 'z': None, 'pm': None, 'pb': [], 'h': re.sub(r'<[^>]+>', ' ', q.get('travel_advice') or '').strip()[:400],
                  'from': tm(q['start_date']).strftime('%Y-%m-%dT%H:%MZ') if q.get('start_date') else now.strftime('%Y-%m-%dT%H:%MZ'), 'to': t1.strftime('%Y-%m-%dT%H:%MZ'),
                  'src': q.get('center') or 'avalanche.org', 'url': q.get('link') or q.get('center_link') or 'https://avalanche.org', 'lang': 'en', 'ca': 1})
        R[fid] = len(B) - 1; nU += 1
    log('USA (avalanche.org) bollettini', nU, 'zone', len(US_G))
except Exception as e: log('avalanche.org non letto', repr(e)[:120])
if not B: log('nessun bollettino'); sys.exit(0)
os.makedirs(LIVE, exist_ok=True)
json.dump({'time': now.strftime('%Y-%m-%dT%H:%MZ'), 'b': B, 'r': R, 'src': 'EAWS · avalanches.org'}, open(OUT, 'w'), ensure_ascii=False, separators=(',', ':'))
log('scritto', OUT, len(B), 'bollettini', len(R), 'regioni', os.path.getsize(OUT) // 1024, 'kB')
# the micro-region outlines change rarely: written into the repository once (the workflow commits it)
if not os.path.exists(GEO) or os.environ.get('GEO') == '1':
    g = json.loads(get('https://regions.avalanches.org/micro-regions.geojson', 300) or b'{}'); out = {}
    for f in g.get('features', []):
        rid = (f.get('properties') or {}).get('id'); geo = f.get('geometry') or {}
        if not rid or rid not in R and not any(rid.startswith(p) for p in PROV): continue
        polys = geo.get('coordinates', []) if geo.get('type') == 'MultiPolygon' else [geo.get('coordinates', [])] if geo.get('type') == 'Polygon' else []
        P = []
        for poly in polys:
            ring = []
            for x, y, *_ in poly[0]:
                q = [round(x, 2), round(y, 2)]
                if not ring or ring[-1] != q: ring.append(q)
            if len(ring) >= 4: P.append(ring)
        if P: out[rid] = P
    os.makedirs(os.path.dirname(GEO), exist_ok=True)
    json.dump(out, open(GEO, 'w'), separators=(',', ':')); log('regioni', len(out), os.path.getsize(GEO) // 1024, 'kB')
try: G_ = json.load(open(GEO))
except Exception: G_ = {}
if US_G and (not any(k.startswith('US-') for k in G_) or os.environ.get('GEO') == '1'):
    G_.update(US_G); json.dump(G_, open(GEO, 'w'), separators=(',', ':')); log('regioni USA', len(US_G))
if not any(k.startswith('CA-') for k in G_) or os.environ.get('GEO') == '1':
    try:
        g = json.loads(get('https://api.avalanche.ca/forecasts/en/areas', 120) or b'{}'); n_ = 0
        for f in g.get('features', []):
            geo = f.get('geometry') or {}; polys = geo.get('coordinates', []) if geo.get('type') == 'MultiPolygon' else [geo.get('coordinates', [])] if geo.get('type') == 'Polygon' else []
            P = []
            for poly in polys:
                ring = []
                for x, y, *_ in poly[0]:
                    q = [round(round(x / 0.03) * 0.03, 2), round(round(y / 0.03) * 0.03, 2)]
                    if not ring or ring[-1] != q: ring.append(q)
                if len(ring) >= 4: P.append(ring)
            if P and f.get('id'): G_['CA-' + str(f['id'])[:16]] = P; n_ += 1
        json.dump(G_, open(GEO, 'w'), separators=(',', ':')); log('regioni Canada', n_, os.path.getsize(GEO) // 1024, 'kB')
    except Exception as e: log('regioni Canada non lette', repr(e)[:120])
# ---- one file per country for the app (data/geo/ava/CC.json + index.json with the boxes): nobody downloads the whole world
def split_geo():
    import re as _re
    G = json.load(open(GEO)); by = {}
    def simp(r, eps=0.012):   # Douglas-Peucker at ~1 km: plenty for "which micro-region am I in", a fraction of the points
        if len(r) < 8: return r
        keep = [False] * len(r); keep[0] = keep[-1] = True; st = [(0, len(r) - 1)]
        while st:
            i, j = st.pop(); (x1, y1), (x2, y2) = r[i], r[j]; dx, dy = x2 - x1, y2 - y1; L = (dx * dx + dy * dy) ** 0.5 or 1e-12; dm, km = 0, None
            for k in range(i + 1, j):
                d = abs(dy * (r[k][0] - x1) - dx * (r[k][1] - y1)) / L if (dx or dy) else ((r[k][0] - x1) ** 2 + (r[k][1] - y1) ** 2) ** 0.5
                if d > dm: dm, km = d, k
            if km is not None and dm > eps: keep[km] = True; st += [(i, km), (km, j)]
        out = [q for q, k in zip(r, keep) if k]; return out if len(out) >= 4 else r
    for k, P in G.items():
        cc = _re.match(r'[A-Z]+', k).group(0)[:2]; by.setdefault(cc, {})[k] = [simp(r) for r in P]
    D = os.path.join(ROOT, 'data', 'geo', 'ava'); os.makedirs(D, exist_ok=True); ix = {}
    for cc, part in sorted(by.items()):
        xs = [q[0] for P in part.values() for r in P for q in r]; ys = [q[1] for P in part.values() for r in P for q in r]
        ix[cc] = [round(min(xs), 2), round(min(ys), 2), round(max(xs), 2), round(max(ys), 2)]
        txt = json.dumps(part, separators=(',', ':')); fn = os.path.join(D, cc + '.json')
        if not os.path.exists(fn) or open(fn).read() != txt: open(fn, 'w').write(txt)
    txt = json.dumps(ix, separators=(',', ':')); fn = os.path.join(D, 'index.json')
    if not os.path.exists(fn) or open(fn).read() != txt: open(fn, 'w').write(txt)
    log('regioni divise per paese', len(ix))
try: split_geo()
except Exception as e: log('regioni non divise', repr(e)[:120])


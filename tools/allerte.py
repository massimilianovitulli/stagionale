"""Official weather warnings outside Italy, for the app: LIVE/alerts.json.
Sources (all open data, shown unaltered with their source, as the licences ask):
  DWD          Germany: CAP warnings for municipalities, polygons (GeoNutzV / CC BY 4.0, "Quelle: Deutscher Wetterdienst")
  GeoSphere    Austria: current warnings as GeoJSON polygons (CC BY 4.0, "Datenquelle: GeoSphere Austria")
  Met Éireann  Ireland: CAP warnings (CC BY 4.0, warnings must not be altered and must be kept up to date)
  IPMA         Portugal: warnings per district (open data, "Fonte: IPMA"); district outlines from Natural Earth 1:10m
Each warning: {src, cc, lvl 1..4 (yellow, orange, red, violet), ev (short type), head, desc, from, to, area, poly: [[[lon, lat], ...], ...], url}
Polygons are simplified (about 1 km) to keep the file small. Usage: python tools/allerte.py LIVE_DIR"""
import os, sys, io, re, json, time, zipfile, datetime as dt, urllib.request, urllib.error
import xml.etree.ElementTree as ET
LIVE = sys.argv[1] if len(sys.argv) > 1 else '/tmp/live'
UA = {'User-Agent': 'Foreclime/1.0 (github.com/massimilianovitulli/stagionale)'}
log = lambda *a: print('[allerte]', *a, flush=True)
NOW = dt.datetime.now(dt.timezone.utc)
def get(url, timeout=90):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r: return r.read()
    except Exception as e: log('errore', url[-80:], str(e)[:120]); return None
def iso(t):
    try: return dt.datetime.fromisoformat(str(t).replace('Z', '+00:00')).astimezone(dt.timezone.utc).strftime('%Y-%m-%dT%H:%MZ')
    except Exception: return None
SEV = {'minor': 1, 'moderate': 2, 'severe': 3, 'extreme': 4}
def simp(ring, step=0.01):
    out, last = [], None
    for x, y in ring:
        p = (round(x / step) * step, round(y / step) * step)
        if p != last: out.append([round(p[0], 3), round(p[1], 3)]); last = p
    if len(out) > 300: out = out[:: len(out) // 300 + 1]
    return out if len(out) >= 4 else None

# ---------- CAP (DWD, Met Éireann): one <alert> per file
NS = {'c': 'urn:oasis:names:tc:emergency:cap:1.2'}
def cap(xml, src, cc, url=None, lang_pref=('de', 'en')):
    try: root = ET.fromstring(xml)
    except Exception: return []
    if root.findtext('c:status', '', NS) not in ('Actual', '') or root.findtext('c:msgType', '', NS) == 'Cancel': return []
    infos = root.findall('c:info', NS)
    info = next((i for l in lang_pref for i in infos if (i.findtext('c:language', '', NS) or '').lower().startswith(l)), infos[0] if infos else None)
    if info is None: return []
    if (info.findtext('c:responseType', '', NS) or '') == 'AllClear': return []
    sev = SEV.get((info.findtext('c:severity', '', NS) or '').lower(), 0)
    to = iso(info.findtext('c:expires', '', NS))
    if not sev or (to and to < NOW.strftime('%Y-%m-%dT%H:%MZ')): return []
    poly, names = [], []
    for a in info.findall('c:area', NS):
        names.append(a.findtext('c:areaDesc', '', NS))
        for pg in a.findall('c:polygon', NS):
            pts = [tuple(map(float, q.split(',')))[::-1] for q in (pg.text or '').split() if ',' in q]   # CAP: "lat,lon" pairs
            r = simp(pts)
            if r: poly.append(r)
    if not poly: return []
    return [{'src': src, 'cc': cc, 'lvl': sev, 'ev': info.findtext('c:event', '', NS), 'head': info.findtext('c:headline', '', NS),
             'desc': (info.findtext('c:description', '', NS) or '')[:600], 'from': iso(info.findtext('c:onset', '', NS) or info.findtext('c:effective', '', NS)), 'to': to,
             'area': ', '.join(sorted(set(n for n in names if n)))[:200], 'poly': poly, 'url': url}]

def dwd():
    raw = get('https://opendata.dwd.de/weather/alerts/cap/COMMUNEUNION_DWD_STAT/Z_CAP_C_EDZW_LATEST_PVW_STATUS_PREMIUMDWD_COMMUNEUNION_DE.zip')
    if not raw: return []
    z = zipfile.ZipFile(io.BytesIO(raw)); out = []
    for n in z.namelist():
        out += cap(z.read(n), 'Deutscher Wetterdienst', 'DE', 'https://www.dwd.de/warnungen')
    log('DWD', len(z.namelist()), 'file,', len(out), 'allerte'); return out

GS_TYPE = {1: 'Wind', 2: 'Regen', 3: 'Schnee', 4: 'Glatteis', 5: 'Gewitter', 6: 'Hitze', 7: 'Kälte'}
def geosphere():
    raw = get('https://warnungen.zamg.at/wsapp/api/getWarnstatus?lang=de')
    if not raw: return []
    j = json.loads(raw); F = j.get('features') or []; out = []
    if F: log('GeoSphere esempio', json.dumps(F[0].get('properties'))[:400])
    for f in F:
        pr = f.get('properties') or {}; g = f.get('geometry') or {}
        lvl = int(pr.get('wlevel') or pr.get('warnstufeid') or 0); typ = int(pr.get('wtype') or pr.get('warntypid') or 0)
        if not lvl: continue
        P = [g['coordinates']] if g.get('type') == 'Polygon' else g.get('coordinates') or []
        poly = [r for r in (simp(p[0]) for p in P if p) if r]
        if not poly: continue
        t0, t1 = pr.get('start') or pr.get('begin'), pr.get('end')
        ts = lambda v: dt.datetime.fromtimestamp(int(v), dt.timezone.utc).strftime('%Y-%m-%dT%H:%MZ') if str(v).isdigit() else iso(v)
        out.append({'src': 'GeoSphere Austria', 'cc': 'AT', 'lvl': lvl, 'ev': GS_TYPE.get(typ, 'Warnung'), 'head': f"{GS_TYPE.get(typ, 'Warnung')} · Warnstufe {lvl}",
                    'desc': '', 'from': ts(t0) if t0 else None, 'to': ts(t1) if t1 else None, 'area': '', 'poly': poly, 'url': 'https://warnungen.geosphere.at'})
    log('GeoSphere', len(F), 'aree,', len(out), 'allerte'); return out

def met_eireann():
    raw = get('https://www.met.ie/Open_Data/json/warning_IRELAND.json')
    out = []
    if raw:
        try:
            W = json.loads(raw); log('Met Éireann JSON', len(W), 'avvisi', (json.dumps(W[0])[:300] if W else ''))
            for w in W:
                u = w.get('capId') and f"https://www.met.ie/Open_Data/xml/{w['capId']}.xml"
                x = get(u) if u else None
                if x: out += cap(x, 'Met Éireann', 'IE', 'https://www.met.ie/warnings', ('en',))
        except Exception as e: log('Met Éireann non letto', repr(e)[:150])
    log('Met Éireann', len(out), 'allerte'); return out

IPMA_D = {'AVR': 'Aveiro', 'BJA': 'Beja', 'BRG': 'Braga', 'BGC': 'Bragança', 'CBO': 'Castelo Branco', 'CBR': 'Coimbra', 'EVR': 'Évora', 'FAR': 'Faro', 'GDA': 'Guarda',
          'LRA': 'Leiria', 'LSB': 'Lisboa', 'PTG': 'Portalegre', 'PTO': 'Porto', 'STM': 'Santarém', 'STB': 'Setúbal', 'VCT': 'Viana do Castelo', 'VRL': 'Vila Real', 'VIS': 'Viseu'}
IPMA_LV = {'yellow': 1, 'orange': 2, 'red': 3}
def ipma():
    raw = get('https://api.ipma.pt/open-data/forecast/warnings/warnings_www.json')
    if not raw: return []
    W = json.loads(raw); W = [w for w in W if IPMA_LV.get(str(w.get('awarenessLevelID', '')).lower())]
    log('IPMA', len(W), 'avvisi attivi', json.dumps(W[0])[:300] if W else '')
    if not W: return []
    geo = json.loads(get('https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_admin_1_states_provinces.geojson') or b'{}')
    norm = lambda t: re.sub(r'[^a-z]', '', __import__('unicodedata').normalize('NFD', t or '').encode('ascii', 'ignore').decode().lower())
    shapes = {}
    for f in geo.get('features', []):
        pr = f['properties']
        if pr.get('adm0_a3') != 'PRT': continue
        g = f['geometry']; P = [g['coordinates']] if g['type'] == 'Polygon' else g['coordinates']
        shapes[norm(pr.get('name'))] = [r for r in (simp(p[0], 0.02) for p in P) if r]
    out = []
    for w in W:
        d = IPMA_D.get(w.get('idAreaAviso')); poly = shapes.get(norm(d)) if d else None
        if not poly: continue
        out.append({'src': 'IPMA', 'cc': 'PT', 'lvl': IPMA_LV[str(w['awarenessLevelID']).lower()], 'ev': w.get('awarenessTypeName', ''), 'head': f"{w.get('awarenessTypeName', '')} · {d}",
                    'desc': w.get('text') or '', 'from': iso(w.get('startTime')), 'to': iso(w.get('endTime')), 'area': d, 'poly': poly, 'url': 'https://www.ipma.pt/pt/otempo/prev-sam/'})
    log('IPMA', len(out), 'allerte'); return out

A = []
for f in (dwd, geosphere, met_eireann, ipma):
    try: A += f()
    except Exception as e: log(f.__name__, 'fallita', repr(e)[:200])
os.makedirs(LIVE, exist_ok=True)
json.dump({'time': NOW.strftime('%Y-%m-%dT%H:%MZ'), 'n': len(A), 'alerts': A}, open(os.path.join(LIVE, 'alerts.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
log('scritte', len(A), 'allerte,', os.path.getsize(os.path.join(LIVE, 'alerts.json')) // 1024, 'kB')

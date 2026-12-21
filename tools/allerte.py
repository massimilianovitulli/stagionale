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
def cap(xml, src, cc, url=None, lang_pref=('de', 'en'), sevmap=None):
    try: root = ET.fromstring(xml)
    except Exception: return []
    if root.findtext('c:status', '', NS) not in ('Actual', '') or root.findtext('c:msgType', '', NS) == 'Cancel': return []
    infos = root.findall('c:info', NS)
    info = next((i for l in lang_pref for i in infos if (i.findtext('c:language', '', NS) or '').lower().startswith(l)), infos[0] if infos else None)
    if info is None: return []
    if (info.findtext('c:responseType', '', NS) or '') == 'AllClear': return []
    sev = (sevmap or SEV).get((info.findtext('c:severity', '', NS) or '').lower(), 0)
    for pr in info.findall('c:parameter', NS):   # MeteoAlarm colour, when given, is the reference (yellow 2 -> 1, orange 3 -> 2, red 4 -> 3)
        if (pr.findtext('c:valueName', '', NS) or '').lower() == 'awareness_level':
            try: sev = max(0, int((pr.findtext('c:value', '', NS) or '').split(';')[0]) - 1)
            except Exception: pass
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

NE_A1 = {}
def admin1(a3):
    """Natural Earth regions of a country: {normalised name: [rings]}"""
    if 'geo' not in NE_A1: NE_A1['geo'] = json.loads(get('https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_admin_1_states_provinces.geojson') or b'{}')
    out = {}
    for f in NE_A1['geo'].get('features', []):
        pr = f['properties']
        if pr.get('adm0_a3') != a3: continue
        g = f['geometry']; P = [g['coordinates']] if g['type'] == 'Polygon' else g['coordinates']
        rings = [r for r in (simp(p[0], 0.02) for p in P) if r]
        for nm in (pr.get('name'), pr.get('name_en'), pr.get('name_alt')):
            for part in str(nm or '').split('|'):
                if part: out[NORM(part)] = rings
    return out
NORM = lambda t: re.sub(r'[^a-z]', '', __import__('unicodedata').normalize('NFD', t or '').encode('ascii', 'ignore').decode().lower())
def met_norway():
    raw = get('https://api.met.no/weatherapi/metalerts/2.0/current.json')
    if not raw: return []
    out = []
    for f in json.loads(raw).get('features', []):
        p = f.get('properties', {})
        if p.get('geographicDomain') == 'marine': continue
        try: lvl = int(str(p.get('awareness_level', '')).split(';')[0]) - 1
        except Exception: continue
        if lvl < 1: continue
        g = f.get('geometry') or {}; P = [g['coordinates']] if g.get('type') == 'Polygon' else g.get('coordinates', []) if g.get('type') == 'MultiPolygon' else []
        poly = [r for r in (simp(q[0]) for q in P) if r]
        if not poly: continue
        out.append({'src': 'MET Norway', 'cc': 'NO', 'lvl': min(lvl, 4), 'ev': p.get('eventAwarenessName') or p.get('event', ''), 'head': p.get('title', ''), 'desc': ' '.join(x for x in (p.get('description'), p.get('instruction')) if x),
                    'from': iso(p.get('eventStartingTime') or p.get('onset')), 'to': iso(p.get('eventEndingTime')), 'area': p.get('area', ''), 'poly': poly, 'url': 'https://www.yr.no/en/weather-warnings'})
    log('MET Norway', len(out), 'allerte'); return out
SMHI_LV = {'YELLOW': 1, 'ORANGE': 2, 'RED': 3}
def smhi():
    raw = get('https://opendata-download-warnings.smhi.se/ibww/api/version/1/warning.json')
    if not raw: return []
    out = []; A1 = None
    for w in json.loads(raw):
        for a in w.get('warningAreas', []):
            lvl = SMHI_LV.get((a.get('warningLevel') or {}).get('code'))
            if not lvl: continue
            g = a.get('area') or {}; g = g.get('geometry', g) if isinstance(g, dict) else {}
            P = [g['coordinates']] if g.get('type') == 'Polygon' else g.get('coordinates', []) if g.get('type') == 'MultiPolygon' else []
            poly = [r for r in (simp(q[0]) for q in P) if r]
            if not poly:
                A1 = A1 or admin1('SWE')
                for aa in a.get('affectedAreas', []):
                    nm = NORM(re.sub(r'\s*(County|län)$', '', aa.get('en') or aa.get('sv') or ''))
                    poly += A1.get(nm) or A1.get(nm + 'lan') or []
            if not poly: continue
            ev = (a.get('eventDescription') or {}).get('en') or (w.get('event') or {}).get('en', '')
            desc = ' '.join((d.get('text') or {}).get('en') or (d.get('text') or {}).get('sv', '') for d in a.get('descriptions', []))
            out.append({'src': 'SMHI', 'cc': 'SE', 'lvl': lvl, 'ev': ev, 'head': f"{ev} · {(a.get('areaName') or {}).get('sv', '')}", 'desc': desc,
                        'from': iso(a.get('approximateStart')), 'to': iso(a.get('approximateEnd')), 'area': (a.get('areaName') or {}).get('sv', ''), 'poly': poly, 'url': 'https://www.smhi.se/vader/varningar-och-brandrisk'})
    log('SMHI', len(out), 'allerte'); return out

def fmi():
    raw = get('https://alerts.fmi.fi/cap/feed/atom_en-GB.xml', 120)
    if not raw: return []
    out = []
    for a in re.findall(rb'<alert xmlns="urn:oasis:names:tc:emergency:cap:1.2">.*?</alert>', raw, re.S):
        out += cap(a, 'FMI', 'FI', 'https://en.ilmatieteenlaitos.fi/warnings', ('en', 'fi'), {'moderate': 1, 'severe': 2, 'extreme': 3})   # MetCoOp profile: yellow = Moderate
    log('FMI', len(out), 'allerte'); return out

A = []
for f in (dwd, geosphere, met_eireann, ipma, met_norway, smhi, fmi):
    try: A += f()
    except Exception as e: log(f.__name__, 'fallita', repr(e)[:200])
os.makedirs(LIVE, exist_ok=True)
json.dump({'time': NOW.strftime('%Y-%m-%dT%H:%MZ'), 'n': len(A), 'alerts': A}, open(os.path.join(LIVE, 'alerts.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
log('scritte', len(A), 'allerte,', os.path.getsize(os.path.join(LIVE, 'alerts.json')) // 1024, 'kB')

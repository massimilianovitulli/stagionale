"""Official weather warnings outside Italy, for the app: LIVE/alerts.json.
Sources (all open data, shown unaltered with their source, as the licences ask):
  DWD          Germany: CAP warnings for municipalities, polygons (GeoNutzV / CC BY 4.0, "Quelle: Deutscher Wetterdienst")
  GeoSphere    Austria: current warnings as GeoJSON polygons (CC BY 4.0, "Datenquelle: GeoSphere Austria")
  Met Éireann  Ireland: CAP warnings (CC BY 4.0, warnings must not be altered and must be kept up to date)
  IPMA         Portugal: warnings per district (open data, "Fonte: IPMA"); district outlines from Natural Earth 1:10m
Each warning: {src, cc, lvl 1..4 (yellow, orange, red, violet), ev (short type), head, desc, from, to, area, poly: [[[lon, lat], ...], ...], url}
Polygons are simplified (about 1 km) to keep the file small. Usage: python tools/allerte.py LIVE_DIR

"NOTHING READ" IS NOT "NO WARNING". Every source (each national service, each MeteoAlarm country, each CAP feed, each fire service) ends a round as
  ok    read in full: its warnings replace the old ones (an empty answer means: no warning in force)
  part  read, but something did not come (a message, the outlines of some areas): the new warnings, plus the old ones that are missing among the new
  fail  not read (no answer, error, damaged answer, out of time): its previous warnings stay, each marked "kept" with the time of the last good
        reading, until they expire or until 12 hours have passed without a good reading
The previous warnings come from the files published last time (every warning carries "sid", the id of its source). Each file has
"src_ok": {sid: {cc, ok (1 read in full or in part, 0 not read), p (1 = in part), t (last good reading, UTC), n, u (warnings whose area matched no outline: they are in the list with "na": 1 and an empty "poly", for the app to show at country level), ua (areas without outline inside the other warnings)}} for the sources of its countries,
and alerts_src.json has the same for every source: the app uses it to say "warnings of <country> not updated since HH:MM" instead of showing nothing.
The files are written at the end, each one through a temporary file: a round that is killed leaves the old files as they were."""
import os, sys, io, re, json, time, zipfile, threading, datetime as dt, urllib.request, urllib.error
import urllib.parse
import xml.etree.ElementTree as ET
LIVE = sys.argv[1] if len(sys.argv) > 1 else '/tmp/live'
UA = {'User-Agent': 'Foreclime/1.0 (github.com/massimilianovitulli/stagionale)'}
log = lambda *a: print('[allerte]', *a, flush=True)
NOW = dt.datetime.now(dt.timezone.utc); NOWS = NOW.strftime('%Y-%m-%dT%H:%MZ'); T_START = time.time()
T_MAX = float(os.environ.get('ALLERTE_MAX', '210'))     # seconds for the whole round (the caller kills it at 360): what is not read by then keeps its old warnings
TL = threading.local()                                  # per source (one thread each): how many requests failed and how many came back
def note(ok): setattr(TL, 'ok' if ok else 'fail', getattr(TL, 'ok' if ok else 'fail', 0) + 1)
def left(most): return max(2.0, min(most, T_START + T_MAX - time.time()))      # never a time limit that goes past the end of the round
def get(url, timeout=25):
    raw = get0(url, left(timeout)); note(raw is not None); return raw
FAKE = os.environ.get('ALLERTE_TEST_BASE')      # tests only: every address is asked to a local server as BASE/?u=<address>
def get0(url, timeout):
    if FAKE: url = FAKE + '/?u=' + urllib.parse.quote(url, safe='')
    elif 'weather.gc.ca' in url:   # Environment Canada answers GitHub runners unevenly over Python: curl on IPv4 is reliable
        import subprocess
        r = subprocess.run(['curl', '-4', '-s', '-f', '-m', str(timeout), '-A', 'Foreclime/1.0', url], capture_output=True)
        if r.returncode == 0 and r.stdout: return r.stdout
        log('errore', url, 'curl', r.returncode); return None
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r: return r.read() or None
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
def cap(xml, src, cc, url=None, lang_pref=('de', 'en'), sevmap=None, geo=None):
    try: root = ET.fromstring(xml)
    except Exception: return []
    if root.findtext('c:status', '', NS) not in ('Actual', '') or root.findtext('c:msgType', '', NS) == 'Cancel': return []
    infos = root.findall('c:info', NS)
    info = next((i for l in lang_pref for i in infos if (i.findtext('c:language', '', NS) or '').lower().startswith(l)), infos[0] if infos else None)
    if info is None: return []
    if (info.findtext('c:responseType', '', NS) or '') == 'AllClear': return []
    sev = (sevmap or SEV).get((info.findtext('c:severity', '', NS) or '').lower().strip(), 0)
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
        for ci in a.findall('c:circle', NS):   # "lat,lon radius_km": a 24-sided ring, at least 2 km across (fire incidents are often a point)
            try:
                c_, r_ = (ci.text or '').split(); la_, lo_ = map(float, c_.split(',')); rk = max(2.0, float(r_))
                import math
                ring = [[round(lo_ + rk / (111.3 * math.cos(math.radians(la_))) * math.cos(2 * math.pi * k / 24), 4), round(la_ + rk / 111.3 * math.sin(2 * math.pi * k / 24), 4)] for k in range(25)]
                poly.append(ring)
            except Exception: pass
        if geo and not a.findall('c:polygon', NS):   # areas given only as codes (BoM AMOC): outlines from a file of ours
            for gc in a.findall('c:geocode', NS): poly += geo(gc.findtext('c:valueName', '', NS), gc.findtext('c:value', '', NS))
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
    j = json.loads(raw); F = j['features'] or []; out = []      # (no list of areas at all: an error page, a failed reading)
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
        except Exception as e: log('Met Éireann non letto', repr(e)[:150]); raise      # a damaged answer is a failed reading, not an empty one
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
    geo = json.loads(get('https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_admin_1_states_provinces.geojson', 60) or b'{}')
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
    with LAZY:
        if 'repo' not in NE_A1: NE_A1['repo'] = repo_geo('admin1_ma.json') or {}
    if NE_A1['repo'].get(a3):      # in the repo: nothing is downloaded at each round
        out = {}
        for names, rings in NE_A1['repo'][a3]:
            for nm in names: out[NORM(nm)] = rings
        return out
    with LAZY:
        if 'geo' not in NE_A1: NE_A1['geo'] = json.loads(get0('https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_admin_1_states_provinces.geojson', left(60)) or b'{}')
    if not NE_A1['geo'].get('features'): note(False)
    out = {}
    for f in NE_A1['geo'].get('features', []):
        pr = f['properties']
        if pr.get('adm0_a3') != a3: continue
        g = f['geometry']; P = [g['coordinates']] if g['type'] == 'Polygon' else g['coordinates']
        rings = [r for r in (simp(p[0], 0.02) for p in P) if r]
        for nm in (pr.get('name'), pr.get('name_en'), pr.get('name_alt'), pr.get('name_local'), pr.get('gn_name'), pr.get('woe_name'), pr.get('name_it')):
            for part in str(nm or '').split('|'):
                if part: out[NORM(part)] = rings
    return out
NORM = lambda t: re.sub(r'[^a-z]', '', __import__('unicodedata').normalize('NFD', t or '').encode('ascii', 'ignore').decode().lower())
def met_norway():
    raw = get('https://api.met.no/weatherapi/metalerts/2.0/current.json')
    if not raw: return []
    out = []
    for f in json.loads(raw)['features']:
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
    raw = get('https://alerts.fmi.fi/cap/feed/atom_en-GB.xml', 40)
    if not raw: return []
    if b'<feed' not in raw[:2000]: raise ValueError('FMI: not an Atom feed')
    out = []
    for a in re.findall(rb'<alert xmlns="urn:oasis:names:tc:emergency:cap:1.2">.*?</alert>', raw, re.S):
        out += cap(a, 'FMI', 'FI', 'https://en.ilmatieteenlaitos.fi/warnings', ('en', 'fi'), {'moderate': 1, 'severe': 2, 'extreme': 3})   # MetCoOp profile: yellow = Moderate
    log('FMI', len(out), 'allerte'); return out

# ---------- MeteoAlarm (EUMETNET): official warnings of the European services that have no open feed of their own here.
# Areas come as codes: NUTS (France, Hungary, Bulgaria, part of Croatia) -> Eurostat GISCO outlines; EMMA_ID areas -> matched by name
# with the Natural Earth regions (fallback; the EMMA_ID codes first use the MeteoAlarm outlines in data/geo/emma.json)
# where the names are the administrative ones (Italy, Netherlands, Lithuania, Croatia, Poland by voivodeship).
MA_C = {'italy': ('IT', 'ITA'), 'netherlands': ('NL', 'NLD'), 'belgium': ('BE', 'BEL'), 'france': ('FR', 'FRA'), 'hungary': ('HU', 'HUN'), 'bulgaria': ('BG', 'BGR'),
        'croatia': ('HR', 'HRV'), 'poland': ('PL', 'POL'), 'lithuania': ('LT', 'LTU'), 'latvia': ('LV', 'LVA'), 'estonia': ('EE', 'EST'), 'slovenia': ('SI', 'SVN'),
        'czechia': ('CZ', 'CZE'), 'slovakia': ('SK', 'SVK'), 'luxembourg': ('LU', 'LUX'), 'romania': ('RO', 'ROU'), 'greece': ('GR', 'GRC'), 'cyprus': ('CY', 'CYP'),
        'malta': ('MT', 'MLT'), 'denmark': ('DK', 'DNK'), 'switzerland': ('CH', 'CHE'), 'united-kingdom': ('GB', 'GBR'), 'spain': ('ES', 'ESP'),
        'serbia': ('RS', 'SRB'), 'bosnia-herzegovina': ('BA', 'BIH'), 'montenegro': ('ME', 'MNE'), 'moldova': ('MD', 'MDA'), 'iceland': ('IS', 'ISL'), 'ukraine': ('UA', 'UKR'), 'israel': ('IL', 'ISR')}
EMMA = {}
def emma():
    if not EMMA:
        try: EMMA.update(json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'geo', 'emma.json'))))
        except Exception as e: log('aree EMMA mancanti', e); EMMA['_'] = []
    return EMMA
NOAREA, PARTAREA = {}, {}      # country -> names (and codes) of the areas that matched no outline in this round: logged, counted in src_ok, never silent
EMMA_NM = {}
def emma_names(cc):
    """{normalised name: EMMA_ID} of the MeteoAlarm areas of a country (data/geo/emma_names.json; Ireland has two prefixes)"""
    if not EMMA_NM: EMMA_NM.update(repo_geo('emma_names.json') or {'_': {}})
    out = {}
    for k in ({'IE': ('IE', 'EI'), 'GB': ('UK', 'GB'), 'GR': ('GR', 'EL')}.get(cc, (cc,))): out.update(EMMA_NM.get(k, {}))
    return out
NUTS = {}
LAZY = threading.Lock()
GEO_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'geo')
def repo_geo(name):
    """an outline file of the repo (tools/alert_geo.py), or None: the round then falls back to the download of before"""
    try: return json.load(open(os.path.join(GEO_DIR, name)))
    except Exception as e: log('contorni nel repo mancanti:', name, repr(e)[:80]); return None
def nuts():
  with LAZY:
    if not NUTS:
        R = repo_geo('nuts.json')
        if R: NUTS.update(R); NUTS['_'] = []; return NUTS      # in the repo: nothing is downloaded at each round
        g = json.loads(get0('https://gisco-services.ec.europa.eu/distribution/v2/nuts/geojson/NUTS_RG_20M_2021_4326.geojson', left(60)) or b'{}'); NUTS['_'] = [] if g.get('features') else None
        for f in g.get('features', []):
            gg = f['geometry']; P = [gg['coordinates']] if gg['type'] == 'Polygon' else gg['coordinates']
            NUTS[f['properties'].get('NUTS_ID')] = [r for r in (simp(p[0], 0.02) for p in P) if r]
    if NUTS.get('_') is None: note(False)      # the outlines did not come: whoever needed them has read only in part
    return NUTS
def ma_country(c, cc, a3):
    """the warnings of one MeteoAlarm country; raises when the feed is not read or is not a list of warnings"""
    out = []; LV = {'yellow': 1, 'orange': 2, 'red': 3}
    if True:
        raw = get(f'https://feeds.meteoalarm.org/api/v1/warnings/feeds-{c}', 30)
        if not raw: raise OSError('non letto')
        A1 = None; n = 0
        for w in json.loads(raw)['warnings']:
            al = w.get('alert', {})
            if al.get('status') not in (None, 'Actual') or al.get('msgType') == 'Cancel': continue
            infos = al.get('info', []); info = next((i for i in infos if str(i.get('language', '')).lower().startswith('en')), infos[0] if infos else None)
            if not info or not info.get('expires') or iso(info['expires']) < NOW.strftime('%Y-%m-%dT%H:%MZ'): continue
            lvl = 0
            for pr in info.get('parameter', []):
                if pr.get('valueName') == 'awareness_level':
                    try: lvl = int(str(pr.get('value')).split(';')[0]) - 1
                    except Exception: pass
            if lvl < 1: continue
            poly, names, lost = [], [], []
            for a in info.get('area', []):
                nm = str(a.get('areaDesc', '')); names.append(nm); pa = []      # the outline of THIS area (it used to be the warning's: after the first area found, the others were not even looked up)
                for pg in ([a['polygon']] if isinstance(a.get('polygon'), str) else a.get('polygon') or []):
                    r = simp([tuple(map(float, q.split(',')))[::-1] for q in str(pg).split() if ',' in q])
                    if r: pa.append(r)
                codes = [(str(gc.get('valueName', '')), str(gc.get('value', ''))) for gc in a.get('geocode', [])]
                if not pa:
                    for k, v in codes:
                        if k.startswith('NUTS'): pa += nuts().get(v, [])
                if not pa:   # MeteoAlarm area codes (Poland by county, Spain, Denmark, …): outlines in data/geo/emma.json
                    for k, v in codes:
                        if k == 'EMMA_ID': pa += [r for r in emma().get(v, [])]
                if not pa:   # no code we know: the name of the area among the MeteoAlarm areas of the country, then among its regions
                    EN = emma_names(cc)
                    A1 = A1 if A1 is not None else admin1(a3)
                    for cand in (nm, re.sub(r'\s+(apskritis|county|province|provincie)$', '', nm, flags=re.I), re.sub(r'^województwo\s+(\S+).*$', r'\1', nm), re.sub(r'^(regione|provincia( autonoma)? di|zona di allerta)\s+', '', nm, flags=re.I)):
                        k = NORM(cand)
                        if k and k in EN: pa += emma().get(EN[k], [])
                        elif k and k in A1: pa += A1[k]
                        if pa: break
                if pa: poly += pa
                else: lost.append(nm + (' [' + ', '.join(f'{k}={v}' for k, v in codes) + ']' if codes else ''))
            w_ = {'src': f"MeteoAlarm · {info.get('senderName') or c.title()}", 'cc': cc, 'lvl': min(lvl, 4), 'ev': info.get('event', ''), 'head': info.get('headline') or info.get('event', ''),
                  'desc': (info.get('description') or '')[:600], 'from': iso(info.get('onset') or info.get('effective')), 'to': iso(info.get('expires')),
                  'area': ', '.join(sorted(set(n_ for n_ in names if n_)))[:200], 'poly': poly, 'url': info.get('web') or 'https://www.meteoalarm.org'}
            if not poly: w_['na'] = 1; NOAREA.setdefault(cc, []).extend(lost or ['(senza nome)'])      # no outline at all: kept, shown by the app for the whole country, never dropped
            elif lost: w_['pa'] = len(lost); PARTAREA.setdefault(cc, []).extend(lost)                     # some of its areas have no outline: shown where it has one, counted
            out.append(w_); n += 1
        na = sum(1 for a in out if a.get('na'))
        if na: log(f'ma-{cc.lower()}: {na} avvisi senza area:', '; '.join(sorted(set(NOAREA.get(cc, []))))[:900])
        if PARTAREA.get(cc): log(f'ma-{cc.lower()}: {len(PARTAREA[cc])} aree senza contorno dentro avvisi che ne hanno altre:', '; '.join(sorted(set(PARTAREA[cc])))[:900])
        log('MeteoAlarm', c, n - na, 'allerte con area' + (f', {na} senza' if na else ''))
    seen, U = set(), []   # the same warning repeated in several messages (updates, languages)
    for a in out:
        k = (a['cc'], a['ev'], a['lvl'], a['area'], a['from'], a['to'])
        if k not in seen: seen.add(k); U.append(a)
    return U

def canada():   # Environment and Climate Change Canada, MSC GeoMet (Open Government Licence – Canada)
    raw = get('https://api.weather.gc.ca/collections/weather-alerts/items?f=json&limit=2000', 45)
    if not raw: return []
    LV = {'yellow': 1, 'orange': 2, 'red': 3}; TY = {'warning': 2, 'watch': 1, 'advisory': 1, 'statement': 1}
    out, seen = [], set()
    for f in json.loads(raw)['features']:      # (a JSON without the list is an error page: a failed reading)
        p = f.get('properties', {})
        if str(p.get('status_en', '')).lower() in ('ended', 'cancelled', 'expired'): continue
        if (p.get('event_end_datetime') or p.get('expiration_datetime') or '') < NOW.strftime('%Y-%m-%dT%H:%M'): continue
        if str(p.get('alert_type', '')).lower() == 'statement' and not p.get('risk_colour_en'): continue   # special weather statements: information, not warnings
        k = (p.get('feature_id'), p.get('alert_code'))
        if k in seen: continue
        seen.add(k)
        lvl = LV.get(str(p.get('risk_colour_en') or '').lower()) or TY.get(str(p.get('alert_type', '')).lower(), 1)
        g = f.get('geometry') or {}; P = [g['coordinates']] if g.get('type') == 'Polygon' else g.get('coordinates', []) if g.get('type') == 'MultiPolygon' else []
        poly = [r for r in (simp(q[0], 0.04) for q in P) if r]
        if not poly: continue
        out.append({'src': 'Environment Canada', 'cc': 'CA', 'lvl': lvl, 'ev': p.get('alert_short_name_en') or p.get('alert_name_en', ''), 'head': (p.get('alert_name_en') or '').capitalize() + ' · ' + (p.get('feature_name_en') or ''),
                    'desc': (p.get('alert_text_en') or '')[:600], 'from': iso(p.get('validity_datetime') or p.get('publication_datetime')), 'to': iso(p.get('event_end_datetime') or p.get('expiration_datetime')),
                    'area': p.get('feature_name_en', ''), 'poly': poly, 'url': 'https://weather.gc.ca/warnings/index_e.html',
                    'hfr': (p.get('alert_name_fr') or '').capitalize() + ' · ' + (p.get('feature_name_fr') or ''), 'dfr': (p.get('alert_text_fr') or '')[:600]})
    log('Environment Canada', len(out), 'allerte'); return out

def usa():   # US National Weather Service (api.weather.gov, public domain): areas from the NWS zone/county outlines (data/geo/us_ugc.json)
    import subprocess
    try: UG = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'geo', 'us_ugc.json')))
    except Exception: log('USA: zone NWS mancanti'); raise
    r = subprocess.run(['curl', '-4', '-s', '-f', '-m', str(int(left(60))), '-A', 'Foreclime/1.0 (github.com/massimilianovitulli/stagionale)', '-H', 'Accept: application/geo+json',
                        (FAKE + '/?u=' if FAKE else '') + 'https://api.weather.gov/alerts/active?status=actual&message_type=alert,update'], capture_output=True)
    if r.returncode or not r.stdout: log('USA non letto', r.returncode); raise OSError('USA: curl %s' % r.returncode)
    from shapely.geometry import Polygon, shape
    from shapely.ops import unary_union
    SKIP = re.compile(r'Statement|Air Quality|Test|Small Craft|Gale|Hazardous Seas|Storm Warning$|Freezing Spray|Marine|Brisk Wind|Beach Hazards|Rip Current|Low Water|Special Weather', re.I)
    out = []
    for f in json.loads(r.stdout)['features']:
        p = f.get('properties', {}); ev = p.get('event') or ''
        t_ = iso(p.get('ends') or p.get('expires'))
        if SKIP.search(ev) or (t_ and t_ < NOW.strftime('%Y-%m-%dT%H:%MZ')): continue
        G = []
        if f.get('geometry'):
            try: G.append(shape(f['geometry']))
            except Exception: pass
        else:
            for u in (p.get('geocode') or {}).get('UGC', []):
                for ring in UG.get(u, []):
                    try: G.append(Polygon(ring).buffer(0))
                    except Exception: pass
        if not G: continue   # marine zones: no land to warn
        g = unary_union(G).simplify(0.03); P = [g] if g.geom_type == 'Polygon' else list(getattr(g, 'geoms', []))
        poly = [[[round(x, 2), round(y, 2)] for x, y in q.exterior.coords] for q in P if q.area > 0.002] or [[[round(x, 2), round(y, 2)] for x, y in max(P, key=lambda q: q.area).exterior.coords]]
        sev = p.get('severity'); w = ev.endswith('Warning') or ev.endswith('Emergency')
        lvl = 3 if (w and sev == 'Extreme') or 'Emergency' in ev or ev.startswith(('Tornado Warning', 'Hurricane Warning', 'Blizzard Warning', 'Ice Storm Warning', 'Extreme Wind')) else 2 if w else 1
        out.append({'src': 'NWS · ' + (p.get('senderName') or 'National Weather Service'), 'cc': 'US', 'lvl': lvl, 'ev': ev, 'head': ev + ' · ' + (p.get('areaDesc') or '')[:120],
                    'desc': ((p.get('description') or '') + ('\n' + p['instruction'] if p.get('instruction') else ''))[:700], 'from': iso(p.get('onset') or p.get('effective')), 'to': iso(p.get('ends') or p.get('expires')),
                    'area': (p.get('areaDesc') or '')[:200], 'poly': poly, 'url': 'https://alerts.weather.gov/'})
    log('NWS USA', len(out), 'allerte'); return out

# ---------- rest of the world: official CAP feeds of the national services (feed list as in the WMO Register of Alerting
# Authorities / Alert Hub; the services publish them for redistribution). Alerts with a polygon only; refreshed every 30 minutes.
CAPW = [('ar-smn-es', 'AR', 'Servicio Meteorológico Nacional (Argentina)', 'https://ssl.smn.gob.ar/CAP/AR.php', ('es',)),
        ('za-saws-en', 'ZA', 'South African Weather Service', 'https://caps.weathersa.co.za/Home/RssFeed', ('en',)),
        ('ke-kmd-en', 'KE', 'Kenya Meteorological Department', 'https://meteo.go.ke/api/cap/rss.xml', ('en',)),
        ('ng-nimet-en', 'NG', 'Nigerian Meteorological Agency', 'https://cap-sources.s3.amazonaws.com/ng-nimet-en/rss.xml', ('en',)),
        ('ir-irimo-fa', 'IR', 'Iran Meteorological Organization', 'https://cap-sources.s3.amazonaws.com/ir-irimo-fa/rss.xml', ('en', 'fa')),
        ('iq-imos-en', 'IQ', 'Iraqi Meteorological Organization and Seismology', 'https://cap-sources.s3.amazonaws.com/iq-imos-en/rss.xml', ('en', 'ar')),
        ('sa-ncm-en', 'SA', 'National Center for Meteorology (Saudi Arabia)', 'https://ncm.gov.sa/en/cap-alerts', ('en', 'ar')),
        ('tz-tma-en', 'TZ', 'Tanzania Meteorological Authority', 'https://cap-sources.s3.amazonaws.com/tz-tma-en/rss.xml', ('en', 'sw')),
        ('br-inmet-pt', 'BR', 'INMET (Brasil)', 'https://apiprevmet3.inmet.gov.br/avisos/rss', ('pt',)),
        ('cl-meteo-es', 'CL', 'Dirección Meteorológica de Chile', 'https://archivos.meteochile.gob.cl/portaldmc/rss/rss.php', ('es',)),
        ('au-bom-en', 'AU', 'Bureau of Meteorology (Australia)', 'https://severeweather.wmo.int/v2/cap-alerts/au-bom-en/rss.xml', ('en',)),
        ('nz-nms-en', 'NZ', 'MetService (New Zealand)', 'https://alerts.metservice.com/cap/rss', ('en',)),
        ('kr-kma-weather-en', 'KR', 'Korea Meteorological Administration', 'https://www.weather.go.kr/w/rss/cap/warning.do', ('en', 'ko')),
        ('id-bmkg-en', 'ID', 'BMKG (Indonesia)', 'https://www.bmkg.go.id/alerts/nowcast/en', ('en', 'id')),
        ('hk-hko-xx', 'HK', 'Hong Kong Observatory', 'https://alerts.weather.gov.hk/V1/cap_atom.xml', ('en', 'zh')),
        ('ph-pagasa-en', 'PH', 'PAGASA (Philippines)', 'https://publicalert.pagasa.dost.gov.ph/feeds/', ('en',)),
        ('co-ungrd-es', 'CO', 'UNGRD (Colombia)', 'https://www.gestiondelriesgo.gov.co/rss/AtomAlert.aspx', ('es',))]
BOM = {}
def bom_geo(name, code):   # BoM warning areas: land districts only (marine areas are not shown)
    if name != 'AMOC-AreaCode' or re.search(r'_(MW|CW|OW|HW|LW|MZ)', code or ''): return []
    if not BOM:
        try: BOM.update(json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'geo', 'bom_areas.json'))))
        except Exception as e: log('aree BoM mancanti', e); BOM['_'] = []
    return BOM.get(code, [])
def cap_sources():   # the hand-checked list above, then every other national feed with polygons (tools/cap_sources.json, from the WMO Alert Hub / FOSS Public Alert Server lists)
    S = [tuple(f) for f in CAPW]; have = {f[1] for f in S}
    try:
        for f in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cap_sources.json'))):
            if f['cc'] not in have: S.append((f['id'], f['cc'], f['name'], f['url'], tuple(f['lang']))); have.add(f['cc'])
    except Exception as e: log('elenco CAP mancante', e)
    return S
# Australian states: bushfire and grass-fire warnings of the fire services (CAP-AU inside EDXL), point incidents drawn as small circles
AUFIRE = [('ACT Emergency Services Agency', 'https://data.esa.act.gov.au/feeds/esa-cap-incidents.xml'), ('NSW Rural Fire Service', 'https://www.rfs.nsw.gov.au/feeds/majorIncidentsCAP.xml'),
          ('Queensland Fire Department', 'https://publiccontent-gis-psba-qld-gov-au.s3.amazonaws.com/content/Feeds/BushfireCurrentIncidents/bushfireAlert_capau.xml'),
          ('SA Country Fire Service', 'https://data.eso.sa.gov.au/prod/cfs/criimson/cfs_cap_incidents.xml'), ('Tasmania Fire Service', 'https://alert.tas.gov.au/data/cap-au.xml'),
          ('WA Department of Fire and Emergency Services', 'https://api.emergency.wa.gov.au/v1/capau')]
FIRE_RX = re.compile(r'fire|burn|smoke', re.I)
def aufire_one(name, url):
    raw = get(url, 25)
    if not raw or b'<html' in raw[:200].lower(): log('incendi', name, 'non letto'); raise OSError('non letto')
    out = []
    for a in re.findall(rb'<(?:\w+:)?alert[ >].*?</(?:\w+:)?alert>', raw, re.S):
        a = re.sub(rb'<(/?)\w+:', rb'<\1', a)   # namespace prefixes off: plain CAP 1.2
        a = re.sub(rb'^<alert[^>]*>', b'<alert xmlns="urn:oasis:names:tc:emergency:cap:1.2">', a)
        for x in cap(a, name, 'AU', None, ('en',), {'minor': 1, 'moderate': 2, 'severe': 3, 'extreme': 3}):
            if FIRE_RX.search(x['ev'] + ' ' + (x['head'] or '')): out.append(x)   # the app shows 🔥 for fire events
    log('incendi', name, len(out)); return out
def thin(R):   # lighter outlines for the rest of the world: 0.03° and at most 120 points a ring
    out = []
    for r in R:
        q = simp([tuple(p) for p in r], 0.03) or r
        if len(q) > 120: q = q[:: len(q) // 120 + 1]
        out.append(q)
    return out
def capworld(live):
    """Every CAP feed of the rest of the world: {sid: (cc, 'ok' | 'part' | 'fail', warnings)}. A feed is the list of its messages; each message is read
    once and kept (cache by address) for as long as its feed lists it. A feed that is not read keeps the messages it listed last time; a feed read
    whose new messages did not all come in time is 'part' (the missing ones are read at the next round)."""
    os.makedirs(live, exist_ok=True); cache = os.path.join(live, 'alerts_wcache.json')
    try: C = json.load(open(cache))
    except Exception: C = {}
    MSG = C.get('msg', {}); FEEDS = C.get('feeds', {})   # address -> warnings parsed from it ([] = nothing to show); feed id -> the addresses it listed at its last good reading
    from concurrent.futures import ThreadPoolExecutor
    t_end = min(time.time() + 90, T_START + T_MAX - 20)   # the radar round must not wait: what is not read in time comes at the next refresh
    SRC = cap_sources(); RES = {}
    def feed(f):
        sid, cc, name, url, lang = f
        raw = get0(url, left(25))
        if not raw or not re.search(rb'<(rss|feed|rdf)', raw[:3000], re.I): log('CAP', sid, 'non letto'); return f, None, 0
        links = []
        for it in re.findall(rb'<(?:item|entry)[ >].*?</(?:item|entry)>', raw, re.S)[:150]:
            m = re.search(rb'<link[^>]*href="([^"]+)"', it) or re.search(rb'<link>\s*([^<\s]+)\s*</link>', it)
            if m:
                u = m.group(1).decode().replace('&amp;', '&')
                if 'weathersa.co.za' in u: u = u.replace('http://', 'https://')   # SAWS links are http, the server answers only https
                if u not in links: links.append(u)
        new = [u for u in links if u not in MSG]; miss = 0
        def one(u): return u, (get0(u, left(20)) if time.time() < t_end else None)
        with ThreadPoolExecutor(6) as ex2:
            for u, x in ex2.map(one, new):
                if x is not None: MSG[u] = cap(x, name, cc, url if url.startswith('https') else None, lang, {'minor': 1, 'moderate': 1, 'severe': 2, 'extreme': 3}, bom_geo if cc == 'AU' else None)
                else: miss += 1
        return f, links, miss
    with ThreadPoolExecutor(10) as ex:
        for f, links, miss in ex.map(feed, SRC):
            sid, cc = f[0], f[1]
            if links is None:   # not read: the messages it listed last time (before this version kept that list: the cached messages of that country)
                old = FEEDS.get(sid); links = old if old is not None else [u for u, v in MSG.items() if any(a.get('cc') == cc for a in v or [])]; st = 'fail'
            else: FEEDS[sid] = links; st = 'part' if miss else 'ok'
            seen, U = set(), []
            for u in links:
                for a in MSG.get(u) or []:
                    if a.get('to') and a['to'] < NOWS: continue
                    k = (a['cc'], a['ev'], a['area'], a['to'])
                    if k not in seen: seen.add(k); U.append(dict(a, poly=thin(a['poly'])))
            RES[sid] = (cc, st, U); log('CAP', sid, st, len(links), 'messaggi', len(U), 'allerte', ('· %d non letti' % miss) if miss else '')
    keep = {u for L in FEEDS.values() for u in L}; MSG = {u: v for u, v in MSG.items() if u in keep}   # a message gone from its feed is gone for us too
    tmp = cache + '.tmp'; json.dump({'at': time.time(), 'msg': MSG, 'feeds': FEEDS}, open(tmp, 'w')); os.replace(tmp, cache)
    return RES

# ---------- the round: every source on its own, in parallel, inside the time limit; then what was not read keeps its previous warnings
FILES = ['alerts.json', 'alerts_ca.json', 'alerts_us.json'] + [f'alerts_w{k}.json' for k in ('am', 'af', 'as', 'oc')]
KEEP_H = 12      # hours without a good reading after which the kept warnings of a source are dropped
def load_old(live):
    """the warnings published last time, by source id, and the state of each source: ({sid: [warnings]}, {sid: {cc, ok, t, n}})"""
    by, ok = {}, {}
    for fn in FILES:
        try: j = json.load(open(os.path.join(live, fn)))
        except Exception: continue
        for a in j.get('alerts') or []:
            if a.get('sid'): by.setdefault(a['sid'], []).append(a)
    try: ok = json.load(open(os.path.join(live, 'alerts_src.json'))).get('src') or {}
    except Exception: ok = {}
    return by, ok
def akey(a): return (a.get('cc'), a.get('ev'), a.get('area'), a.get('from'), a.get('to'))
def settle(sid, cc, st, new, old, prev):
    """what a source gives to this round: (warnings, state). old: its warnings of last time; prev: its state of last time ({} if never seen)"""
    t_old = prev.get('t'); live_old = []
    if st != 'ok' and t_old and (NOW - dt.datetime.fromisoformat(t_old.replace('Z', '+00:00'))).total_seconds() <= KEEP_H * 3600:
        live_old = [dict(a, kept=a.get('kept') or t_old) for a in old if not (a.get('to') and a['to'] < NOWS)]      # still in force as far as we know, marked with the last good reading
    un = lambda L: {k: v for k, v in (('u', sum(1 for a in L if a.get('na'))), ('ua', sum(a.get('pa', 0) for a in L))) if v}      # u: warnings with no outline at all (shown for the whole country); ua: areas without outline inside the others
    if st == 'ok': out = [dict(a, sid=sid) for a in new]; return out, {'cc': cc, 'ok': 1, 't': NOWS, 'n': len(out), **un(out)}
    if st == 'part':
        have = {akey(a) for a in new}; out = [dict(a, sid=sid) for a in new] + [a for a in live_old if akey(a) not in have]; return out, {'cc': cc, 'ok': 1, 'p': 1, 't': NOWS, 'n': len(out), **un(out)}
    return live_old, {'cc': cc, 'ok': 0, 't': t_old, 'n': len(live_old), **un(live_old)}
def run_source(fn):
    """one source in its own thread: ('ok' | 'part' | 'fail', warnings). Failed: an exception, or requests that failed and none that came back"""
    TL.ok = TL.fail = 0
    try: out = fn()
    except Exception as e: log(getattr(fn, '__name__', '?'), 'fallita', repr(e)[:160]); return 'fail', []
    if getattr(TL, 'fail', 0) and not getattr(TL, 'ok', 0): return 'fail', []
    return ('part' if getattr(TL, 'fail', 0) else 'ok'), out
SIMPLE = [('dwd', 'DE', dwd), ('geosphere', 'AT', geosphere), ('met_eireann', 'IE', met_eireann), ('ipma', 'PT', ipma), ('met_norway', 'NO', met_norway), ('smhi', 'SE', smhi), ('fmi', 'FI', fmi), ('canada', 'CA', canada), ('usa', 'US', usa)]
def write_json(path, obj):
    tmp = path + '.tmp'
    with open(tmp, 'w') as fh: json.dump(obj, fh, ensure_ascii=False, separators=(',', ':'))
    os.replace(tmp, path)
def main():
    from concurrent.futures import ThreadPoolExecutor, wait
    os.makedirs(LIVE, exist_ok=True); OLD, PREV = load_old(LIVE); RES = {}      # sid -> (cc, status, warnings)
    jobs = {sid: (cc, fn) for sid, cc, fn in SIMPLE}
    for c, (cc, a3) in MA_C.items():
        sid = 'ma-' + cc.lower(); pv = PREV.get(sid) or {}
        # MeteoAlarm asks for at most one reading an hour: a country read in full less than 55 minutes ago keeps that reading; one that failed is asked again at every round
        if pv.get('ok') and not pv.get('p') and pv.get('t') and (NOW - dt.datetime.fromisoformat(pv['t'].replace('Z', '+00:00'))).total_seconds() < 55 * 60: RES[sid] = (cc, 'same', OLD.get(sid, []))
        else: jobs[sid] = (cc, (lambda c_=c, cc_=cc, a3_=a3: ma_country(c_, cc_, a3_)))
    for i, (name, url) in enumerate(AUFIRE): jobs[f'aufire-{i}'] = ('AU', (lambda n_=name, u_=url: aufire_one(n_, u_)))
    ex = ThreadPoolExecutor(14); F = {sid: ex.submit(run_source, fn) for sid, (cc, fn) in jobs.items()}; W = ex.submit(capworld, LIVE)
    wait(list(F.values()) + [W], timeout=max(1, T_START + T_MAX - time.time()))
    for sid, fu in F.items():
        st, out = fu.result() if fu.done() and not fu.exception() else ('fail', [])
        if not fu.done(): log(sid, 'non ha finito in tempo: restano le allerte di prima')
        RES[sid] = (jobs[sid][0], st, out)
    if W.done() and not W.exception(): RES.update(W.result())
    else:
        log('CAP mondo non ha finito in tempo o è fallita: restano le allerte di prima', repr(W.exception())[:160] if W.done() else '')
        for f in cap_sources(): RES[f[0]] = (f[1], 'fail', [])
    A, SRC = [], {}
    for sid, (cc, st, new) in RES.items():
        if st == 'same': A += OLD.get(sid, []); SRC[sid] = PREV[sid]; continue
        out, state = settle(sid, cc, st, new, OLD.get(sid, []), PREV.get(sid) or {}); A += out; SRC[sid] = state
    A = [a for a in A if not (a.get('to') and a['to'] < NOWS)]      # nothing expired goes out, whatever its source
    bad = sorted(k for k, v in SRC.items() if not v['ok']); log('sorgenti lette', sum(1 for v in SRC.values() if v['ok']), 'su', len(SRC), '· non lette:', ', '.join(bad) or 'nessuna', '· allerte tenute da prima:', sum(1 for a in A if a.get('kept')))
    tot = {k: v.get('u', 0) for k, v in SRC.items() if v.get('u')}
    log('avvisi senza area (mostrati per tutto il paese):', ', '.join(f'{k} {v}' for k, v in sorted(tot.items())) or 'nessuno', '· aree senza contorno in altri avvisi:', ', '.join(f"{k} {v['ua']}" for k, v in sorted(SRC.items()) if v.get('ua')) or 'nessuna')
    if os.environ.get('ALLERTE_DEBUG'):      # for filling the gaps of data/geo/emma.json: every name and code that matched nothing in this round, country by country
        for cc in sorted(set(NOAREA) | set(PARTAREA)):
            for nm in sorted(set(NOAREA.get(cc, []) + PARTAREA.get(cc, []))): log('DEBUG senza contorno', cc, '|', nm)
    return A, SRC
A, SRC = main()
# Europe, Canada and the USA in separate files: the app loads the North American ones only for places over there
WCC = {f[1] for f in cap_sources()}   # the rest of the world in files of its own, by continent (the app picks the one of the place)
def wreg(a):
    P = [p for r in a['poly'] for p in r]
    if not P: return 'af'
    lo = sum(p[0] for p in P) / len(P); la = sum(p[1] for p in P) / len(P)
    return 'am' if lo < -30 else 'oc' if lo > 110 and la < -9 else 'as' if lo >= 60 or la >= 36 else 'af'
for fn_, sel in (('alerts.json', lambda a: a['cc'] not in ('CA', 'US') and a['cc'] not in WCC), ('alerts_ca.json', lambda a: a['cc'] == 'CA'), ('alerts_us.json', lambda a: a['cc'] == 'US'),
                 *[(f'alerts_w{k}.json', (lambda k_: lambda a: a['cc'] in WCC and wreg(a) == k_)(k)) for k in ('am', 'af', 'as', 'oc')]):
    B_ = [x for x in A if sel(x)]; here = {x['sid'] for x in B_}
    # the state of the sources of this file: those of its warnings, and for the files with fixed countries (Europe, Canada, USA) every source of those countries, also when it has no warning
    ok_ = {k: v for k, v in SRC.items() if k in here or (not fn_.startswith('alerts_w') and sel({'cc': v['cc']}))}
    write_json(os.path.join(LIVE, fn_), {'time': NOWS, 'n': len(B_), 'alerts': B_, 'src_ok': ok_})
    log('scritte', len(B_), 'allerte in', fn_, os.path.getsize(os.path.join(LIVE, fn_)) // 1024, 'kB')
write_json(os.path.join(LIVE, 'alerts_src.json'), {'time': NOWS, 'keep_h': KEEP_H, 'src': SRC})
sys.stdout.flush(); os._exit(0)      # a request still hanging in a thread must not keep the round alive

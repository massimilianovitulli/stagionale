"""Real-time station observations for the "Adesso" map, published every hour to the branch 'live' (obs.json).
Sources (all free and open):
  m  METAR from European airports — NOAA Aviation Weather Center (public domain)
  e  Arpae Emilia-Romagna regional network, realtime.jsonl (CC BY 4.0)
  l  ARPA Lombardia regional network, open data portal of Regione Lombardia (Socrata)
  b  Provincia di Bolzano – Ufficio meteorologia (CC0)
  t  Meteotrentino – Provincia autonoma di Trento (open data)
  w  SYNOP reports of the national weather services of the whole world, exchanged through the WMO (core data, free) and republished without a key by the US National Weather Service
     (tgftp.nws.noaa.gov): the only free source for Myanmar, Mongolia, much of Africa and Central Asia. Every 3 hours in most countries, every hour in some
Output: {"t": iso, "s": [[name, lat, lon, elev, T °C, gust km/h|null, wind km/h|null, src, minutes before t], ...]}"""
import os, re, io, csv, gzip, json, time, datetime as dt, urllib.request, urllib.parse, urllib.error
UA = {'User-Agent': 'Foreclime/1.0 (github.com/massimilianovitulli/stagionale)'}
NOW = dt.datetime.now(dt.timezone.utc)
OUT = os.environ.get('OBS_OUT', 'obs.json')
S, LOG = [], {}
def log(*a): print('[obs]', *a, flush=True)
def get(url, timeout=60, tries=3):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r: return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404: return None   # missing file: no point in retrying
            log('errore', url[:90], e); time.sleep(5 * (i + 1))
        except Exception as e:
            log('errore', url[:90], e); time.sleep(5 * (i + 1))
    return None
def mins(t): return max(0, round((NOW - t).total_seconds() / 60))
from zoneinfo import ZoneInfo
MID = dt.datetime.now(ZoneInfo('Europe/Rome')).replace(hour=0, minute=0, second=0, microsecond=0).astimezone(dt.timezone.utc)   # local midnight: start of today's rain
def add(name, lat, lon, el, T, gust, wind, src, t, maxm=180, rain=None):
    if T is None or not (-62 < T < 50): return
    if not (-90 <= lat <= 90 and -180 <= lon <= 180): return   # the whole world: each region goes to its own file at the end
    m = mins(t)
    if m > maxm: return
    try: el = None if el is None else float(el)
    except (TypeError, ValueError): el = None
    if el is not None and not (-450 < el < 6500): el = None   # a date or a missing code in the height column is not a height
    name = re.sub(r'[<>`]', '', str(name).replace('&', '+').replace('"', '’').replace("'", '’'))   # names come from third parties (also amateur networks): never markup
    S.append([name[:40], round(lat, 4), round(lon, 4), None if el is None else round(el), round(T, 1), None if gust is None else round(gust), None if wind is None else round(wind), src, m, None if rain is None or not (0 <= rain < 900) else round(rain, 1)])

# ---------- METAR (Europe)
def metar():
    names = {}
    raw = get('https://aviationweather.gov/data/cache/stations.cache.json.gz')
    if raw:
        try:
            for s in json.loads(gzip.decompress(raw)): names[s.get('icaoId') or s.get('id')] = (s.get('site') or '').strip()
        except Exception as e: log('nomi stazioni METAR', e)
    raw = get('https://aviationweather.gov/data/cache/metars.cache.csv.gz')
    if not raw or len(raw) < 1000:
        log('METAR cache vuota o mancante, uso l\'API')
        j = None
        for bb in ('34,-25,72,45', '6,-140,72,-52', '-60,-180,34,180', '34,45,72,180'):
            b = get('https://aviationweather.gov/api/data/metar?bbox=' + bb + '&format=json&hours=2')
            if b: j = (j or []) + json.loads(b)
        n = 0
        for r in j or []:
            try:
                t = dt.datetime.fromtimestamp(r['obsTime'], dt.timezone.utc); kt = lambda v: None if v in (None, '') or isinstance(v, str) else float(v) * 1.852
                add(names.get(r['icaoId']) or (r.get('name') or r['icaoId']).split(',')[0], r['lat'], r['lon'], r.get('elev'), r.get('temp'), kt(r.get('wgst')), kt(r.get('wspd')), 'm', t); n += 1
            except Exception: pass
        LOG['m'] = n; log('METAR (API)', n); return
    txt = gzip.decompress(raw).decode('utf-8', 'replace').splitlines(); i0 = next(i for i, l in enumerate(txt) if l.startswith('raw_text'))
    n = 0
    for r in csv.DictReader(txt[i0:]):
        try:
            lat, lon = float(r['latitude']), float(r['longitude'])
            if not r['temp_c']: continue   # airports of the whole world (NOAA Aviation Weather Center, public domain)
            t = dt.datetime.fromisoformat(r['observation_time'].replace('Z', '+00:00'))
            kt = lambda k: float(r[k]) * 1.852 if r.get(k) not in (None, '') else None
            sid = r['station_id']; nm = names.get(sid) or sid
            add(nm, lat, lon, float(r['elevation_m']) if r.get('elevation_m') else None, float(r['temp_c']), kt('wind_gust_kt'), kt('wind_speed_kt'), 'm', t); n += 1
        except Exception: pass
    LOG['m'] = n; log('METAR', n)

# ---------- Arpae Emilia-Romagna
def arpae():
    raw = get('https://dati-simc.arpae.it/opendata/osservati/meteo/realtime/realtime.jsonl', timeout=120)
    if not raw: return
    last = {}
    for line in raw.decode('utf-8', 'replace').splitlines():
        try: o = json.loads(line)
        except Exception: continue
        key = (o.get('lon'), o.get('lat')); t = dt.datetime.fromisoformat(o['date'].replace('Z', '+00:00'))
        st = last.setdefault(key, {'t': None, 'T': None, 'g': None, 'w': None, 'name': None, 'el': None})
        for d in o.get('data', []):
            v = d.get('vars', {})
            if 'timerange' not in d:
                st['name'] = (v.get('B01019') or {}).get('v') or st['name']; st['el'] = (v.get('B07030') or {}).get('v', st['el']); continue
            if 'B12101' in v and (d.get('level') or [0, 0])[:2] == [103, 2000] and v['B12101'].get('v') is not None and (st['t'] is None or t >= st['t']):
                st['t'], st['T'] = t, v['B12101']['v'] - 273.15
            if 'B11041' in v and v['B11041'].get('v') is not None and (st.get('tg') is None or t >= st['tg']): st['tg'], st['g'] = t, v['B11041']['v'] * 3.6
            if 'B11002' in v and v['B11002'].get('v') is not None and (st.get('tw') is None or t >= st['tw']): st['tw'], st['w'] = t, v['B11002']['v'] * 3.6
            tr = d.get('timerange') or [0, 0, 0]
            if 'B13011' in v and v['B13011'].get('v') is not None and tr[0] == 1 and t > MID and tr[2] and t - dt.timedelta(seconds=tr[2]) >= MID - dt.timedelta(seconds=1):
                st.setdefault('rr', {})[(t, tr[2])] = v['B13011']['v']
    n = 0
    for (lo, la), st in last.items():
        if st['T'] is None or lo is None: continue
        fresh = lambda k: st[k] if st.get('t' + k) and abs((st['t'] - st['t' + k]).total_seconds()) < 5400 else None
        rr = st.get('rr') or {}; ds = sorted({k[1] for k in rr}); rain = None
        if rr: dur = min(ds); rain = sum(v for (t_, d_), v in rr.items() if d_ == dur)      # one accumulation interval only (no double counting)
        add(st['name'] or 'Stazione Arpae', la / 1e5, lo / 1e5, st['el'], st['T'], fresh('g'), fresh('w'), 'e', st['t'], rain=rain); n += 1
    LOG['e'] = n; log('Arpae', n)

# ---------- ARPA Lombardia (Socrata)
def soc(dom, rid, q):
    raw = get(f'https://{dom}/resource/{rid}.json?' + urllib.parse.urlencode(q), timeout=120)
    return json.loads(raw) if raw else []
def lombardia():
    dom = 'www.dati.lombardia.it'
    reg = soc(dom, 'nf78-nj6b', {'$limit': 20000, '$where': "storico='N'"}) or soc(dom, 'nf78-nj6b', {'$limit': 20000})
    sens = {}
    for r in reg:
        ty = (r.get('tipologia') or '').lower()
        k = 'T' if ty.startswith('temperatura') else 'w' if ty.startswith('velocit') else None
        if k: sens[str(r['idsensore'])] = (k, r.get('nomestazione', ''), float(r['lat']), float(r['lng']), float(r['quota']) if r.get('quota') else None, r.get('idstazione'))
    log('Lombardia sensori', len(sens))
    if not sens: return
    q = urllib.parse.urlencode({'q': 'dati sensori meteo', 'only': 'datasets', 'limit': 30})
    cat = get(f'https://{dom}/api/catalog/v1?{q}', tries=1) or get(f'https://api.eu.socrata.com/api/catalog/v1?domains={dom}&{q}', tries=1)
    ids = []
    if cat:
        res = [x['resource'] for x in json.loads(cat).get('results', [])]
        log('Lombardia catalogo', [(r['id'], r['name']) for r in res][:8])
        res = [r for r in res if 'sensori meteo' in r['name'].lower() and 'idsensore' in [c.lower() for c in r.get('columns_field_name', [])]]
        res.sort(key=lambda r: r.get('data_updated_at') or r.get('updatedAt') or '', reverse=True)
        for r in res[:4]: log('Lombardia dataset', r['id'], r['name'], r.get('data_updated_at'))
        ids = [r['id'] for r in res[:3]]
    ids += [i for i in ('647i-nhxk',) if i not in ids]
    loc = NOW.astimezone(dt.timezone(dt.timedelta(hours=1))) - dt.timedelta(hours=8)   # dates are local (CET; in summer the window is just 1 h longer)
    rows = []
    for rid in ids:
        rows = soc(dom, rid, {'$limit': 50000, '$where': f"data > '{loc:%Y-%m-%dT%H:%M:%S}'", '$order': 'data DESC'})
        log('Lombardia righe', rid, len(rows))
        if rows: break
        last = soc(dom, rid, {'$limit': 1, '$order': 'data DESC'}); log('Lombardia ultimo dato', rid, last[:1])
    st = {}
    for r in rows:
        s = sens.get(str(r.get('idsensore')))
        if not s: continue
        try: v = float(r['valore'])
        except Exception: continue
        if v <= -999 or str(r.get('stato', 'VA')).upper() in ('NA', 'NV'): continue
        t = dt.datetime.fromisoformat(r['data'][:19]).replace(tzinfo=dt.timezone(dt.timedelta(hours=1)))
        e = st.setdefault(s[5] or s[1], {'name': s[1], 'lat': s[2], 'lon': s[3], 'el': s[4]})
        if s[0] not in e or t > e[s[0]][0]: e[s[0]] = (t, v)
    n = 0
    for e in st.values():
        if 'T' not in e: continue
        w = e['w'][1] * 3.6 if 'w' in e and abs((e['w'][0] - e['T'][0]).total_seconds()) < 5400 else None
        add(e['name'], e['lat'], e['lon'], e['el'], e['T'][1], None, w, 'l', e['T'][0], 480); n += 1
    LOG['l'] = n; log('Lombardia', n)

# ---------- Alto Adige (CC0)
def bolzano():
    raw = None
    for B in ('https://geoservices.buergernetz.bz.it/services/meteo/v1/', 'https://daten.buergernetz.bz.it/services/meteo/v1/', 'http://dati.retecivica.bz.it/services/meteo/v1/'):
        for q in ('stations?coord_sys=EPSG:4326', 'stations'):
            raw = get(B + q, tries=1)
            if raw: break
        if raw: log('Bolzano servizio', B + q); break
    if not raw: return
    st = {}
    for f in json.loads(raw).get('features', []):
        p = f['properties']; la, lo = float(p['LAT']), float(p['LONG'])
        if la > 90: (lo, la) = f['geometry']['coordinates'][:2] if abs(f['geometry']['coordinates'][1]) <= 90 else (None, None)
        if la is None: continue
        st[p['SCODE']] = (p.get('NAME_I') or p.get('NAME_D') or p['SCODE'], la, lo, float(p['ALT']) if p.get('ALT') not in (None, '') else None)
    log('Bolzano stazioni', len(st))
    rows = []
    raw = get(B + 'sensors', tries=1)
    try: rows = json.loads(raw) if raw else []
    except Exception: rows = []
    if not rows:
        for c in st:
            r = get(B + 'sensors?station_code=' + urllib.parse.quote(c), tries=1)
            try: rows += json.loads(r) if r else []
            except Exception: pass
    by = {}
    for r in rows:
        ty = r.get('TYPE'); v = r.get('VALUE')
        if ty not in ('LT', 'WG', 'WG.BOE') or v is None or v <= -99: continue
        try: t = dt.datetime.strptime(r['DATE'][:19], '%Y-%m-%dT%H:%M:%S').replace(tzinfo=dt.timezone(dt.timedelta(hours=2 if 'CEST' in r['DATE'] else 1)))
        except Exception: continue
        by.setdefault(r['SCODE'], {})[ty] = (t, v)
    n = 0
    for c, d in by.items():
        if 'LT' not in d or c not in st: continue
        nm, la, lo, el = st[c]; t = d['LT'][0]
        g = d['WG.BOE'][1] * 3.6 if 'WG.BOE' in d else None; w = d['WG'][1] * 3.6 if 'WG' in d else None
        add(nm, la, lo, el, d['LT'][1], g, w, 'b', t); n += 1
    LOG['b'] = n; log('Bolzano', n)

# ---------- Trentino (Meteotrentino open data, XML)
def trentino():
    import xml.etree.ElementTree as ET
    strip = lambda e: [x.tag.split('}')[-1] for x in e]
    raw = None
    for base in ('https://dati.meteotrentino.it/service.asmx/', 'http://dati.meteotrentino.it/service.asmx/', 'https://content.meteotrentino.it/dati-meteo/service.asmx/'):
        raw = get(base + 'listaStazioni', timeout=25, tries=1)
        if raw: log('Trentino servizio', base); break
    if not raw: return
    root = ET.fromstring(raw); st = []
    for a in root.iter():
        if a.tag.split('}')[-1] != 'anagrafica': continue
        d = {x.tag.split('}')[-1]: (x.text or '').strip() for x in a}
        if d.get('fine'): continue
        try: st.append((d['codice'], d.get('nome') or d['codice'], float(d['latitudine'].replace(',', '.')), float(d['longitudine'].replace(',', '.')), float(d['quota'].replace(',', '.')) if d.get('quota') else None))
        except Exception: pass
    log('Trentino stazioni', len(st))
    n = 0
    for code, nm, la, lo, el in st:
        r = get(base + 'ultimiDatiStazione?codice=' + code, timeout=20, tries=1)
        if not r: continue
        try: x = ET.fromstring(r)
        except Exception: continue
        T = W = G = None; tT = None
        for e in x.iter():
            tag = e.tag.split('}')[-1]; kids = {k.tag.split('}')[-1]: (k.text or '').strip() for k in e}
            if 'data' not in kids: continue
            try: t = dt.datetime.fromisoformat(kids['data'][:19]).replace(tzinfo=dt.timezone(dt.timedelta(hours=1)))
            except Exception: continue
            if 'temperatura' in kids and kids['temperatura'] not in ('', None) and (tT is None or t >= tT):
                try: T, tT = float(kids['temperatura'].replace(',', '.')), t
                except Exception: pass
            if tag.startswith('vento') and kids.get('v'):
                try: W = float(kids['v'].replace(',', '.')) * 3.6
                except Exception: pass
            for gk in ('raffica', 'vmax', 'raff'):
                if kids.get(gk):
                    try: G = float(kids[gk].replace(',', '.')) * 3.6
                    except Exception: pass
        if T is not None: add(nm, la, lo, el, T, G, W, 't', tT); n += 1
    LOG['t'] = n; log('Trentino', n)

# ---------- Liguria (ARPAL OMIRL): temperature and wind, times in UTC
def liguria():
    T = json.loads(get('https://omirl.regione.liguria.it/Omirl/rest/stations/Termo') or b'[]')
    W = {w['shortCode']: w for w in json.loads(get('https://omirl.regione.liguria.it/Omirl/rest/stations/Vento') or b'[]')}
    n = 0
    for r in T:
        try:
            t = dt.datetime.fromisoformat(r['refDate']).replace(tzinfo=dt.timezone.utc); w = W.get(r['shortCode'])
            add(r['name'], r['lat'], r['lon'], r.get('alt'), r.get('value'), None, (w or {}).get('value') if w and isinstance(w.get('value'), (int, float)) else None, 'g', t); n += 1
        except Exception: pass
    LOG['g'] = n; log('Liguria', n)

# ---------- Toscana (Centro Funzionale / SIR): last value of the thermometers, coordinates from the station registry
def toscana():
    t = (get('https://www.cfr.toscana.it/monitoraggio/stazioni.php?type=termo') or b'').decode('utf8', 'replace')
    rows = [re.findall(r'"([^"]*)"', a) for a in re.findall(r'dcaabebfddbef\[\d+\] = new Array\((.*?)\);', t)]
    if not rows:   # the array names change: take the variable whose rows carry the values
        from collections import Counter
        for v, _ in Counter(re.findall(r'(\w+)\[\d+\] = new Array\(', t)).most_common(8):
            R = [re.findall(r'"([^"]*)"', a) for a in re.findall(re.escape(v) + r'\[\d+\] = new Array\((.*?)\);', t)]
            if sum(1 for r in R if len(r) > 7 and r[6] not in ('-', '')) > 20: rows = R; break
    C = {}
    for u in ('http://www.sir.toscana.it/archivio/dati.php?D=json_stations', 'https://dati.toscana.it/dataset/75bfe987-24ec-4a66-8283-28bc57220e84/resource/5c7f4728-c107-4eeb-b33c-dc61d4c0a9fe/download/anagrafica-stazioni.csv'):
        b = get(u)
        if not b: continue
        txt = b.decode('utf8', 'replace')
        try:
            j = json.loads(txt)
            if isinstance(j, dict) and j.get('type') == 'FeatureCollection':
                for f in j['features']:
                    try: C[f['properties']['Codice']] = (float(f['geometry']['coordinates'][1]), float(f['geometry']['coordinates'][0]))
                    except Exception: pass
                L = []
            else: L = j if isinstance(j, list) else next(v for v in j.values() if isinstance(v, list))
            for e in L:
                k = {kk.lower(): vv for kk, vv in e.items()}
                sid = next((str(v) for kk, v in k.items() if 'cod' in kk or kk in ('id', 'idstazione', 'stazione')), None)
                la = next((v for kk, v in k.items() if kk.startswith('lat')), None); lo = next((v for kk, v in k.items() if kk.startswith('lon') or kk.startswith('lng')), None)
                if sid and la and lo: C[sid] = (float(str(la).replace(',', '.')), float(str(lo).replace(',', '.')))
        except Exception:
            rd = list(csv.reader(txt.splitlines(), delimiter=';' if txt.count(';') > txt.count(',') else ','))
            if rd:
                h = [x.lower() for x in rd[0]]; log('Toscana colonne anagrafica', h[:15])
                ic = next((i for i, x in enumerate(h) if 'cod' in x or x in ('id', 'idstazione')), 0); il = next((i for i, x in enumerate(h) if x.startswith('lat')), None); io = next((i for i, x in enumerate(h) if x.startswith('lon')), None)
                if il is not None and io is not None:
                    for r in rd[1:]:
                        try: C[r[ic].strip()] = (float(r[il].replace(',', '.')), float(r[io].replace(',', '.')))
                        except Exception: pass
        log('Toscana anagrafica', u[:60], len(C), list(C.items())[:2])
        if len(C) > 50: break
    now_loc = NOW + dt.timedelta(hours=1); n = 0
    for r in rows:
        try:
            if len(r) < 8 or r[6] in ('-', '') or r[0] not in C: continue
            hh, mm = map(int, r[7].split('.')); tl = now_loc.replace(hour=hh, minute=mm, second=0, microsecond=0)
            if tl > now_loc + dt.timedelta(minutes=5): tl -= dt.timedelta(days=1)
            la, lo = C[r[0]]; add(re.sub(r'\s*\(RADIO\)', '', r[1]), la, lo, float(r[5]) if r[5] not in ('-', '') else None, float(r[6]), None, None, 's', tl - dt.timedelta(hours=1)); n += 1
        except Exception: pass
    LOG['s'] = n; log('Toscana righe', len(rows), 'stazioni', n)

# ---------- Valle d'Aosta (Centro Funzionale): real-time temperature bulletins in PDF, one page per station (local time)
def vda():
    try: from pypdf import PdfReader
    except Exception: log('pypdf mancante'); return
    n = 0; today = (NOW + dt.timedelta(hours=1)).date()
    for z in 'ABCD':
        b = get(f'https://cf.regione.vda.it/allegati/bollettini/dettaglio/temperature_Zona_{z}.pdf')
        if not b: continue
        txt = '\n'.join(pg.extract_text() or '' for pg in PdfReader(io.BytesIO(b)).pages[1:])
        pat = r'([A-ZÀ-Ý][^\n]*(?:\n[A-ZÀ-Ý.][^\n]*)?)\nQuota:\s*(\d+)m[^\n]*\nCoordinate WGS84: latitudine ([\d.]+);\s*\nlongitudine ([\d.]+)\n.*?Temperatura\(°C\)\n((?:\d{1,2}:\d{2}[^\n]*(?:\n|$))+)'
        for m in re.finditer(pat, txt, re.S):
            try:
                vals = re.findall(r'^(\d{1,2}):(\d{2}) (-?\d+(?:[.,]\d+)?)\s*$', m.group(5), re.M)
                if not vals: continue
                name = re.sub(r'-\s*\n\s*', '-', m.group(1)); name = re.sub(r'\s+', ' ', name).strip().title()
                hh, mm, v = vals[-1]; tl = dt.datetime.combine(today, dt.time(int(hh), int(mm)))
                if tl > (NOW + dt.timedelta(hours=1)).replace(tzinfo=None) + dt.timedelta(minutes=10): tl -= dt.timedelta(days=1)
                add(name, float(m.group(3)), float(m.group(4)), int(m.group(2)), float(v.replace(',', '.')), None, None, 'v', tl.replace(tzinfo=dt.timezone.utc) - dt.timedelta(hours=1)); n += 1
            except Exception as e: log('VdA stazione', str(e)[:80])
    LOG['v'] = n; log("Valle d'Aosta", n)

# ---------- Umbria (Centro Funzionale, the same "allerta" platform as Emilia-Romagna): last value of every thermometer and anemometer
def umbria():
    U = 'https://cfumbria.regione.umbria.it/o/api/allerta/get-sensor-values?variabile='
    T = json.loads(get(U + '254,0,0/103,2000,-,-/B12101') or b'[]'); W = {w.get('idstazione'): w.get('value') for w in json.loads(get(U + '254,0,0/103,10000,-,-/B11002') or b'[]') if isinstance(w, dict)}
    n = 0
    for r in T:
        try:
            if 'nomestaz' not in r or r.get('value') is None: continue
            w = W.get(r['idstazione']); nm = r['nomestaz'].split(' - ')[0]
            add(nm, int(r['lat']) / 1e5, int(r['lon']) / 1e5, None, float(r['value']), None, None if w is None else float(w) * 3.6, 'u', NOW - dt.timedelta(minutes=30)); n += 1
        except Exception: pass
    LOG['u'] = n; log('Umbria', n)

# ---------- Campania (Centro Funzionale): hourly values of the last days per thermometer (local time, UTC+1 in winter)
def campania():
    C = 'https://centrofunzionale.regione.campania.it/CentroFunzionalePortaleRest/rest/'
    L = (json.loads(get(C + 'utils/getAllTermometri') or b'{}').get('sensoriBeanList') or []); n = 0
    off = dt.timedelta(hours=1 if not (3 < NOW.month < 11) else 2)
    for s_ in L:
        try:
            d = json.loads(get(C + f'recuperodati/temporeale/{s_["idSensore"]}') or b'{}').get('data') or []
            v = [x for x in d if x.get('value') is not None]
            if not v: continue
            last = v[-1]; t = dt.datetime.strptime(last['timestamp'], '%Y-%m-%d %H:%M:%S').replace(tzinfo=dt.timezone.utc) - off
            add(s_['nome'].title(), float(s_['latitudine']), float(s_['longitudine']), float(s_['quota']) if s_.get('quota') else None, float(last['value']), None, None, 'c', t); n += 1
            time.sleep(0.15)
        except Exception as e: log('Campania sensore', str(e)[:60])
    LOG['c'] = n; log('Campania', n, 'su', len(L))

# ---------- MeteoNetwork (amateur stations all over Italy): only with the GitHub secret METEONETWORK_TOKEN
def meteonetwork():
    tok = os.environ.get('METEONETWORK_TOKEN', '').strip()
    if not tok: log('MeteoNetwork: nessuna chiave, salto'); return
    L = None
    # all stations at once: needs a BULK token (a standard token reads one station at a time)
    for u in ('https://api.meteonetwork.it/v3/data-realtime?data_quality=true', 'https://api.meteonetwork.it/v3/data-realtime?country=IT&data_quality=true'):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=dict(UA, Authorization='Bearer ' + tok, Accept='application/json')), timeout=120) as r: L = json.loads(r.read()); break
        except urllib.error.HTTPError as e: log('MeteoNetwork', u, e.code, e.read()[:200])
        except Exception as e: log('MeteoNetwork', u, str(e)[:80])
    if isinstance(L, dict): L = next((v for v in L.values() if isinstance(v, list)), [])
    if not L: return
    log('MeteoNetwork campi', sorted(L[0].keys())[:30])
    g = lambda d, *ks: next((d[k] for k in ks if d.get(k) not in (None, '')), None); n = 0
    for d in L:
        try:
            ts = g(d, 'observation_time_utc', 'observation_time', 'time_utc')
            t = dt.datetime.fromisoformat(str(ts).replace('Z', '+00:00').replace(' ', 'T'))
            if t.tzinfo is None: t = t.replace(tzinfo=dt.timezone.utc)
            gust = g(d, 'wind_gust', 'gust', 'wind_gust_kmh')
            add(g(d, 'place', 'name', 'station_name', 'station_code') or 'MeteoNetwork', float(g(d, 'latitude', 'lat')), float(g(d, 'longitude', 'lon', 'lng')), g(d, 'altitude', 'elevation'),
                float(g(d, 'temperature', 'temp')), None if gust is None else float(gust), None, 'n', t, maxm=90,
                rain=(lambda r: None if r is None else float(r))(g(d, 'daily_rain', 'rain_daily', 'dailyrain', 'rain_day'))); n += 1
        except Exception: pass
    LOG['n'] = n; log('MeteoNetwork', n)

# ---------- Germany: DWD Climate Data Center, 10-minute "now" values (CC BY 4.0 / GeoNutzV, "Datenbasis: Deutscher Wetterdienst")
def dwd():
    import zipfile
    from concurrent.futures import ThreadPoolExecutor
    B = 'https://opendata.dwd.de/climate_environment/CDC/observations_germany/climate/10_minutes/'
    raw = get(B + 'air_temperature/now/zehn_now_tu_Beschreibung_Stationen.txt', timeout=90)
    if not raw: return
    st = {}
    for line in raw.decode('latin-1').splitlines()[2:]:
        w = line.split()
        try:
            if len(w) < 8 or int(w[2][:4]) < NOW.year - 1: continue
            st[w[0].zfill(5)] = (' '.join(w[6:-2]), float(w[4]), float(w[5]), float(w[3]))
        except Exception: pass
    log('DWD stazioni', len(st))
    def last(url, cols):
        b = get(url, timeout=40, tries=2)
        if not b: return []
        try:
            z = zipfile.ZipFile(io.BytesIO(b)); rows = z.read(z.namelist()[0]).decode('latin-1').splitlines()
        except Exception: return []
        h = [c.strip() for c in rows[0].split(';')]; out = []
        for r in rows[1:]:
            v = [c.strip() for c in r.split(';')]
            try:
                t = dt.datetime.strptime(v[h.index('MESS_DATUM')], '%Y%m%d%H%M').replace(tzinfo=dt.timezone.utc)
                out.append((t, *[float(v[h.index(c)]) for c in cols]))
            except Exception: pass
        return out
    def one(sid):
        T = last(B + f'air_temperature/now/10minutenwerte_TU_{sid}_now.zip', ['TT_10'])
        T = [r for r in T if r[1] > -999]
        if not T: return None
        t, tv = T[-1]
        X = [r for r in last(B + f'extreme_wind/now/10minutenwerte_extrema_wind_{sid}_now.zip', ['FX_10']) if r[1] > -999 and abs((r[0] - t).total_seconds()) < 3600]
        R = [r for r in last(B + f'precipitation/now/10minutenwerte_nieder_{sid}_now.zip', ['RWS_10']) if r[1] > -999 and r[0] > MID]
        return sid, t, tv, (X[-1][1] * 3.6 if X else None), (sum(r[1] for r in R) if R else None)
    t0 = time.time(); res = []
    with ThreadPoolExecutor(24) as ex:
        for r in ex.map(one, list(st)):
            if r: res.append(r)
    n = 0
    for sid, t, tv, g, rr in res:
        nm, la, lo, el = st[sid]; add(nm, la, lo, el, tv, g, None, 'd', t, rain=rr); n += 1
    LOG['d'] = n; log('DWD', n, 'in', round(time.time() - t0), 's')

# ---------- Austria: GeoSphere Austria Data Hub, TAWES stations every 10 minutes (CC BY 4.0, "Datenquelle: GeoSphere Austria")
def geosphere():
    A = 'https://dataset.api.hub.geosphere.at/v1/station/current/tawes-v1-10min'
    meta = json.loads(get(A + '/metadata', timeout=60) or b'{}')
    st = {str(s['id']): s for s in meta.get('stations', []) if s.get('is_active', True)}
    units = {p.get('name'): (p.get('unit') or '') for p in meta.get('parameters', [])}
    ms = lambda k, v: None if v is None else (v if 'km' in units.get(k, '') else v * 3.6)
    log('GeoSphere stazioni', len(st), 'unità', {k: units.get(k) for k in ('TL', 'FF', 'FFX')})
    ids = list(st); n = 0
    for i in range(0, len(ids), 100):
        b = get(A + '?' + urllib.parse.urlencode({'parameters': 'TL,FF,FFX', 'station_ids': ','.join(ids[i:i + 100])}), timeout=60)
        if not b: continue
        j = json.loads(b); ts = j.get('timestamps') or []
        try: t = dt.datetime.fromisoformat(ts[-1].replace('Z', '+00:00'))
        except Exception: continue
        for f in j.get('features', []):
            pr = f.get('properties', {}); s_ = st.get(str(pr.get('station'))); P = pr.get('parameters', {})
            val = lambda k: (lambda d: d[-1] if d else None)((P.get(k) or {}).get('data') or [])
            if not s_ or val('TL') is None: continue
            add(s_['name'].title(), s_['lat'], s_['lon'], s_.get('altitude'), val('TL'), ms('FFX', val('FFX')), ms('FF', val('FF')), 'a', t); n += 1
    LOG['a'] = n; log('GeoSphere', n)

# ---------- Switzerland: MeteoSwiss Open Government Data, SwissMetNet 10-minute values ("Source: MeteoSwiss")
def meteoswiss():
    G = 'https://data.geo.admin.ch/'
    co = {}
    for u in (G + 'ch.meteoschweiz.ogd-smn/ogd-smn_meta_stations.csv', G + 'ch.meteoschweiz.messnetz-automatisch/ch.meteoschweiz.messnetz-automatisch_en.csv'):
        b = get(u, timeout=60, tries=2)
        if not b: continue
        txt = b.decode('utf-8-sig', 'replace') if b[:3] == b'\xef\xbb\xbf' or b'\xc3' in b[:4000] else b.decode('latin-1')
        rd = list(csv.reader(txt.splitlines(), delimiter=';')); h = [x.strip().lower() for x in rd[0]]
        f = lambda *ks: next((i for i, x in enumerate(h) if all(k in x for k in ks)), None)
        ia, iname, iel, ilat, ilon = f('abbr'), f('name') if f('name') is not None else f('station'), f('height'), f('lat'), f('lon')
        log('MeteoSvizzera anagrafica', u.split('/')[-1], h[:12])
        for r in rd[1:]:
            try: co[r[ia].strip().upper()] = (r[iname].strip(), float(r[ilat]), float(r[ilon]), float(r[iel]) if iel is not None and r[iel].strip() else None)
            except Exception: pass
        if len(co) > 100: break
    log('MeteoSvizzera stazioni', len(co))
    if not co: return
    n = 0; b = get(G + 'ch.meteoschweiz.messwerte-aktuell/VQHA80.csv', timeout=60, tries=2)
    if b:
        rd = list(csv.reader(b.decode('latin-1').splitlines(), delimiter=';')); h = [x.strip() for x in rd[0]]
        num = lambda r, k: (lambda v: None if v in ('', '-') else float(v))(r[h.index(k)].strip()) if k in h else None
        for r in rd[1:]:
            try:
                c = co.get(r[0].strip().upper()); T = num(r, 'tre200s0')
                if not c or T is None: continue
                t = dt.datetime.strptime(r[h.index('Date')].strip(), '%Y%m%d%H%M').replace(tzinfo=dt.timezone.utc)
                add(c[0], c[1], c[2], c[3], T, num(r, 'fu3010z1'), num(r, 'fu3010z0'), 'w', t); n += 1
            except Exception: pass
        log('MeteoSvizzera VQHA80', n)
    if n < 20:   # fallback: one "now" file per station on the OGD service
        from concurrent.futures import ThreadPoolExecutor
        def one(a):
            b = get(G + f'ch.meteoschweiz.ogd-smn/{a.lower()}/ogd-smn_{a.lower()}_t_now.csv', timeout=30, tries=1)
            if not b: return None
            rd = list(csv.reader(b.decode('utf-8', 'replace').splitlines(), delimiter=';')); h = [x.strip() for x in rd[0]]
            for r in reversed(rd[1:]):
                try:
                    T = r[h.index('tre200s0')].strip()
                    if not T: continue
                    t = dt.datetime.strptime(r[h.index('reference_timestamp')].strip(), '%d.%m.%Y %H:%M').replace(tzinfo=dt.timezone.utc)
                    g = lambda k: float(r[h.index(k)]) if k in h and r[h.index(k)].strip() else None
                    return a, t, float(T), g('fu3010z1'), g('fu3010z0')
                except Exception: continue
        with ThreadPoolExecutor(16) as ex: res = [x for x in ex.map(one, list(co)) if x]
        for a, t, T, gu, w in res: c = co[a]; add(c[0], c[1], c[2], c[3], T, gu, w, 'w', t); n += 1
        log('MeteoSvizzera OGD', len(res))
    LOG['w'] = n; log('MeteoSvizzera', n)

# ---------- United Kingdom: Met Office UK Land Surface Observations on AWS open data (British Crown copyright, Met Office)
def metoffice():
    from concurrent.futures import ThreadPoolExecutor
    import re
    B = 'https://met-office-land-observations-data.s3.eu-west-2.amazonaws.com/'
    sa = (NOW - dt.timedelta(hours=5)).strftime('%Y%m%d%H')
    t = (get(B + f'?list-type=2&delimiter=/&start-after={sa}&max-keys=1000', timeout=60, tries=2) or b'').decode()
    P = [p for p in re.findall(r'<Prefix>(\d{12})_(\d{12})_(\d{12})/</Prefix>', t) if p[1][-2:] == '00' and p[2][-2:] == '59']
    if not P: log('Met Office: nessuna cartella oraria'); return
    pre = '_'.join(max(P)) + '/'
    K = re.findall(r'<Key>([^<]*)</Key>', (get(B + f'?list-type=2&prefix={pre}&max-keys=1000', timeout=60, tries=2) or b'').decode())
    log('Met Office cartella', pre, 'file', len(K))
    def one(k):
        b = get(B + urllib.parse.quote(k), timeout=40, tries=2)
        if not b: return None
        rd = list(csv.reader(b.decode('utf-8', 'replace').splitlines(), delimiter='|'))
        if len(rd) < 2: return None
        h = rd[0]; ix = {c: i for i, c in enumerate(h)}
        f = lambda r, c: (lambda v: float(v) if v not in ('', None) else None)(r[ix[c]] if c in ix and ix[c] < len(r) else '')
        rows = [r for r in rd[1:] if len(r) > 4]
        last = next((r for r in reversed(rows) if f(r, 'air_temperature_near_surface_1_minute_mean') is not None), None)
        if not last: return None
        W = [f(r, 'wind_speed_near_surface_1_minute_mean') for r in rows[-10:]]; W = [w for w in W if w is not None]
        Wh = [f(r, 'wind_speed_near_surface_1_minute_mean') for r in rows]; Wh = [w for w in Wh if w is not None]
        R = [f(r, 'accumulated_precipitation_1_minute_total') for r in rows]; R = [x for x in R if x is not None]
        name = re.sub(r'\s*(Automatic Weather Station|AWS|SAMOS)\s*$', '', last[ix['name']]).strip()
        return (name, f(last, 'latitude'), f(last, 'longitude'), f(last, 'air_temperature_near_surface_1_minute_mean'),
                max(Wh) * 3.6 if Wh else None, sum(W) / len(W) * 3.6 if W else None,
                dt.datetime.fromisoformat(last[ix['timestep']].replace('Z', '+00:00')), sum(R) if len(R) > 30 else None)
    with ThreadPoolExecutor(16) as ex: res = [x for x in ex.map(one, K) if x]
    n = 0
    for nm, la, lo, T, gu, w, t, r in res:
        if la is None or lo is None: continue
        add(nm.title() if nm.isupper() else nm, la, lo, None, T, gu, w, 'k', t); n += 1
    LOG['k'] = n; log('Met Office', n)

# ---------- more national networks with open data, no key needed
def ipma():   # Portugal, IPMA (hourly, all stations)
    st = {str(f['properties']['idEstacao']): (f['properties']['localEstacao'], f['geometry']['coordinates'][1], f['geometry']['coordinates'][0]) for f in json.loads(get('https://api.ipma.pt/open-data/observation/meteorology/stations/stations.json') or b'[]')}
    O = json.loads(get('https://api.ipma.pt/open-data/observation/meteorology/stations/observations.json', timeout=120) or b'{}'); n = 0
    if not O: return
    for ts in sorted(O)[::-1][:3]:   # the latest hour, filled in from the two before for stations not yet in
        t = dt.datetime.fromisoformat(ts).replace(tzinfo=dt.timezone.utc)
        for k, v in (O[ts] or {}).items():
            if not v or k not in st or st[k] is None: continue
            T = v.get('temperatura'); T = None if T is None or T <= -99 else T
            if T is None: continue
            w = v.get('intensidadeVentoKM'); w = None if w is None or w < 0 else w
            nm, la, lo = st[k]; add(nm, la, lo, None, T, None, w, 'p', t); st[k] = None; n += 1
    LOG['p'] = n; log('IPMA', n)
def fmi():    # Finland, FMI open data (10-minute values)
    from xml.etree import ElementTree as ET
    now = dt.datetime.now(dt.timezone.utc)
    raw = get(f'https://opendata.fmi.fi/wfs?service=WFS&version=2.0.0&request=getFeature&storedquery_id=fmi::observations::weather::multipointcoverage&bbox=19,59,32,71&parameters=t2m,ws_10min,wg_10min&starttime={now - dt.timedelta(minutes=40):%Y-%m-%dT%H:%M:00Z}', timeout=120)
    if not raw: return
    x = raw.decode(); names = re.findall(r'<gml:name codeSpace="http://xml.fmi.fi/namespace/locationcode/name">([^<]+)</gml:name>', x)
    pos = re.search(r'<gmlcov:positions>(.*?)</gmlcov:positions>', x, re.S).group(1).split(); val = re.search(r'<gml:doubleOrNilReasonTupleList>(.*?)</gml:doubleOrNilReasonTupleList>', x, re.S).group(1).split()
    P = [(float(pos[i]), float(pos[i + 1]), int(pos[i + 2])) for i in range(0, len(pos), 3)]; V = [val[i:i + 3] for i in range(0, len(val), 3)]
    # station names in the order of their first appearance among the positions
    order = []; [order.append((la, lo)) for la, lo, _ in P if (la, lo) not in order]; nm = dict(zip(order, names))
    last = {}
    for (la, lo, ts), v in zip(P, V):
        f = [None if q == 'NaN' else float(q) for q in v]
        if f[0] is not None: last[(la, lo)] = (ts, f)
    for (la, lo), (ts, f) in last.items():
        add(nm.get((la, lo), 'FMI'), la, lo, None, f[0], None if f[2] is None else f[2] * 3.6, None if f[1] is None else f[1] * 3.6, 'f', dt.datetime.fromtimestamp(ts, dt.timezone.utc))
    LOG['f'] = len(last); log('FMI', len(last))
def smhi():   # Sweden, SMHI (hourly)
    B = 'https://opendata-download-metobs.smhi.se/api/version/1.0/parameter/{}/station-set/all/period/latest-hour/data.json'
    T = json.loads(get(B.format(1)) or b'{}').get('station', []); W = {s['key']: s for s in json.loads(get(B.format(4)) or b'{}').get('station', [])}
    G = {s['key']: s for s in json.loads(get(B.format(21)) or b'{}').get('station', [])}; n = 0
    v = lambda s: (float(s['value'][-1]['value']), s['value'][-1]['date']) if s and s.get('value') else (None, None)
    for s in T:
        t, ms = v(s)
        if t is None: continue
        w, _ = v(W.get(s['key'])); g, _ = v(G.get(s['key']))
        add(s['name'], s['latitude'], s['longitude'], s.get('height'), t, None if g is None else g * 3.6, None if w is None else w * 3.6, 'h', dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc)); n += 1
    LOG['h'] = n; log('SMHI', n)
def arso():   # Slovenia, ARSO (10-minute values)
    raw = get('https://meteo.arso.gov.si/uploads/probase/www/observ/surface/text/sl/observationAms_si_latest.xml', timeout=90)
    if not raw: return
    n = 0
    for m in re.findall(r'<metData>(.*?)</metData>', raw.decode('utf-8', 'replace'), re.S):
        f = lambda k: (lambda r: r.group(1).strip() if r else '')(re.search(f'<{k}>([^<]*)</{k}>', m))
        num = lambda k: (lambda q: float(q) if re.fullmatch(r'-?\d+(\.\d+)?', q) else None)(f(k))
        if num('t') is None or num('domain_lat') is None: continue
        try: t = dt.datetime.strptime(f('valid_UTC'), '%d.%m.%Y %H:%M UTC').replace(tzinfo=dt.timezone.utc)
        except Exception: continue
        g = num('ffmax_val'); w = num('ffavg_val') or num('ff_val')
        add(f('domain_longTitle') or f('domain_title'), num('domain_lat'), num('domain_lon'), num('domain_altitude'), num('t'), None if g is None else g * 3.6, None if w is None else w * 3.6, 'o', t); n += 1
    LOG['o'] = n; log('ARSO', n)
def dhmz():   # Croatia, DHMZ (hourly)
    raw = get('https://vrijeme.hr/hrvatska_n.xml', timeout=60)
    if not raw: return
    x = raw.decode('utf-8', 'replace'); n = 0
    d = re.search(r'<Datum>([^<]+)</Datum>\s*<Termin>(\d+)</Termin>', x)
    t = (dt.datetime.strptime(d.group(1).strip(), '%d.%m.%Y').replace(hour=int(d.group(2))).replace(tzinfo=ZoneInfo('Europe/Zagreb'))) if d else NOW
    for g in re.findall(r'<Grad[^>]*>(.*?)</Grad>', x, re.S):
        f = lambda k: (lambda r: r.group(1).strip() if r else '')(re.search(f'<{k}>([^<]*)</{k}>', g))
        try: T = float(f('Temp')); la, lo = float(f('Lat')), float(f('Lon'))
        except Exception: continue
        try: w = float(f('VjetarBrzina')) * 3.6
        except Exception: w = None
        add(f('GradIme'), la, lo, None, T, None, w, 'z', t); n += 1
    LOG['z'] = n; log('DHMZ', n)
def imgw():   # Poland, IMGW synoptic stations (hourly); coordinates from the NOAA ISD station history (WMO index -> lat, lon, height)
    S = json.loads(get('https://danepubliczne.imgw.pl/api/data/synop') or b'[]')
    co = {}
    for ln in (get('https://www.ncei.noaa.gov/pub/data/noaa/isd-history.csv', 120) or b'').decode('latin-1').splitlines()[1:]:
        p_ = [x.strip('"') for x in ln.split('","')]
        if len(p_) > 10 and p_[0].startswith('12') and p_[6] and p_[7]:
            try: co[p_[0][:5]] = (float(p_[6]), float(p_[7]), float(p_[8]) if p_[8] else None)
            except Exception: pass
    n = 0
    for s in S:
        c = co.get(str(s.get('id_stacji')))
        if not c or s.get('temperatura') in (None, ''): continue
        t = dt.datetime.strptime(f"{s['data_pomiaru']} {int(s['godzina_pomiaru']):02d}", '%Y-%m-%d %H').replace(tzinfo=dt.timezone.utc)
        w = s.get('predkosc_wiatru'); w = float(w) * 3.6 if w not in (None, '') else None
        add(s['stacja'], c[0], c[1], c[2], float(s['temperatura']), None, w, 'y', t); n += 1
    LOG['y'] = n; log('IMGW', n, 'su', len(S))

# Ireland, Met Éireann observations (CC BY 4.0): one request per synoptic station; an unknown name falls back to Dublin Airport, so the name is checked
IE_ST = {'dublin-airport': (53.428, -6.241, 71), 'athenry': (53.289, -8.786, 40), 'ballyhaise': (54.051, -7.310, 78), 'belmullet': (54.228, -10.007, 9),
         'dunsany': (53.516, -6.660, 83), 'finner': (54.494, -8.243, 33), 'gurteen': (53.052, -8.009, 75), 'johnstown-castle': (52.298, -6.497, 62),
         'mace-head': (53.326, -9.901, 21), 'malin-head': (55.372, -7.339, 20), 'moore-park': (52.164, -8.264, 46), 'mullingar': (53.537, -7.362, 101),
         'oak-park': (52.861, -6.915, 62), 'phoenix-park': (53.364, -6.350, 48), 'roches-point': (51.793, -8.244, 40), 'sherkin-island': (51.476, -9.428, 21),
         'valentia': (51.938, -10.241, 24), 'claremorris': (53.711, -8.993, 68), 'casement': (53.306, -6.439, 91),
         'cork': (51.847, -8.486, 155), 'shannon': (52.690, -8.918, 15), 'knock': (53.906, -8.818, 201)}
def metie():
    from concurrent.futures import ThreadPoolExecutor
    from zoneinfo import ZoneInfo
    def one(k):
        try: return k, json.loads(get(f'https://prodapi.metweb.ie/observations/{k}/today', 30, 2) or b'[]')
        except Exception: return k, []
    with ThreadPoolExecutor(8) as ex: R = list(ex.map(one, IE_ST))
    n = 0
    for k, L in R:
        L = [r for r in L if str(r.get('temperature', '')).strip().lstrip('-').isdigit()]
        if not L: continue
        r = max(L, key=lambda r: r.get('reportTime', ''))
        nm = str(r.get('name', ''))
        if k != 'dublin-airport' and NORM_IE(nm) != NORM_IE(k): continue
        try: t = dt.datetime.strptime(f"{r['date']} {r['reportTime']}", '%d-%m-%Y %H:%M').replace(tzinfo=ZoneInfo('Europe/Dublin')).astimezone(dt.timezone.utc)
        except Exception: continue
        num = lambda v: float(v) if str(v).strip().lstrip('-').replace('.', '', 1).isdigit() else None
        c = IE_ST[k]; add(nm, c[0], c[1], c[2], float(r['temperature']), num(r.get('windGust')), num(r.get('windSpeed')), 'i', t); n += 1
    LOG['i'] = n; log('Met Éireann', n)
NORM_IE = lambda x: re.sub(r"[^a-z]", '', x.lower().replace('airport', ''))

# Japan, JMA AMeDAS (Japan Meteorological Agency, Public Data Licence compatible with CC BY 4.0): about 900 thermometers every 10 minutes
def jma():
    lt = (get('https://www.jma.go.jp/bosai/amedas/data/latest_time.txt') or b'').decode().strip()
    if not lt: return
    t = dt.datetime.fromisoformat(lt); tab = json.loads(get('https://www.jma.go.jp/bosai/amedas/const/amedastable.json') or b'{}')
    M = json.loads(get(f'https://www.jma.go.jp/bosai/amedas/data/map/{t:%Y%m%d%H%M%S}.json') or b'{}')
    ok = lambda v: v[0] if isinstance(v, list) and v and v[0] is not None and (len(v) < 2 or v[1] == 0) else None   # [value, quality flag]: 0 = normal
    n = 0
    for k, v in M.items():
        c = tab.get(k); T = ok(v.get('temp'))
        if not c or T is None: continue
        w = ok(v.get('wind')); g = ok(v.get('gust'))
        add(c.get('enName') or c.get('kjName') or k, c['lat'][0] + c['lat'][1] / 60, c['lon'][0] + c['lon'][1] / 60, c.get('alt'), T, None if g is None else g * 3.6, None if w is None else w * 3.6, 'j', t.astimezone(dt.timezone.utc), 60); n += 1
    LOG['j'] = n; log('JMA AMeDAS', n)

# United States, Iowa Environmental Mesonet (IEM): state networks beyond the airports — road weather (RWIS), hydro-met platforms
# (DCP, with SNOTEL-like mountain sites) and NRCS SCAN; the airports come already from METAR. Positions from the IEM station tables.
US_ST = 'AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY'.split()
def iem():
    from concurrent.futures import ThreadPoolExecutor
    def cur(st):
        try: return json.loads(get(f'https://mesonet.agron.iastate.edu/api/1/currents.json?state={st}&minutes=90', 60, 2) or b'{}').get('data', [])
        except Exception: return []
    with ThreadPoolExecutor(6) as ex: R = [r for L in ex.map(cur, US_ST) for r in L]
    R = [r for r in R if r.get('tmpf') is not None and not str(r.get('network', '')).endswith(('_ASOS', '_COOP', 'AWOS'))]
    nets = sorted({r['network'] for r in R}); pos = {}
    def tab(n):
        try: return [(f['properties'].get('sid') or f.get('id'), f['geometry']['coordinates'], f['properties'].get('elevation')) for f in json.loads(get(f'https://mesonet.agron.iastate.edu/geojson/network/{n}.geojson', 60, 2) or b'{}').get('features', [])]
        except Exception: return []
    if R and not ('lat' in R[0] and 'lon' in R[0]):
        with ThreadPoolExecutor(6) as ex:
            for n, L in zip(nets, ex.map(tab, nets)):
                for sid, c, el in L: pos[(n, sid)] = (c[1], c[0], el)
    n = 0
    for r in R:
        c = (r['lat'], r['lon'], r.get('elevation')) if 'lat' in r else pos.get((r['network'], r['station']))
        if not c: continue
        try: t = dt.datetime.fromisoformat(r['utc_valid'].replace('Z', '+00:00'))
        except Exception: continue
        T = (r['tmpf'] - 32) / 1.8; kn = lambda v: v * 1.852 if v is not None and 0 <= v < 150 else None
        el = c[2] if c[2] is not None and -90 < c[2] < 4500 else None
        add(r.get('name') or r['station'], c[0], c[1], el, T, kn(r.get('gust')), kn(r.get('sknt')), 'q', t, 90); n += 1
    LOG['q'] = n; log('IEM (USA)', n, 'su', len(R), 'reti', len(nets))

# all sources at the same time: a slow regional server (timeouts and retries) must not hold up the others
def eccc():   # Canada, Environment and Climate Change Canada: SWOB real-time observations (MSC GeoMet, Open Government Licence – Canada)
    import subprocess
    W = ['avg_wnd_spd_10m_pst10mts', 'avg_wnd_spd_pst10mts', 'avg_wnd_spd_10m_pst2mts', 'avg_wnd_spd_pst2mts', 'avg_wnd_spd_3m_pst1mt']
    G = ['max_wnd_gst_spd_10m_pst10mts', 'max_wnd_spd_10m_pst1hr', 'max_wnd_spd_pst1hr', 'max_wnd_spd_3m_pst1mt']
    t0 = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=50)).strftime('%Y-%m-%dT%H:%M:00Z')
    def cu(u): return subprocess.run(['curl', '-4', '-s', '-m', '150', '-A', 'Foreclime/1.0', u], capture_output=True)
    ok = lambda k: b'"features"' in cu(f'https://api.weather.gc.ca/collections/swob-realtime/items?f=json&limit=1&properties=stn_nam-value,{k}').stdout   # the index knows only some of the field names
    W = [k for k in W if ok(k)]; G = [k for k in G if ok(k)]; log('Canada campi vento', W, G)
    pr = ','.join(['stn_nam-value', 'msc_id-value', 'date_tm-value', 'air_temp'] + W + G)
    last = {}
    for off in range(0, 50000, 10000):
        u = f'https://api.weather.gc.ca/collections/swob-realtime/items?f=json&limit=10000&offset={off}&sortby=-date_tm-value&datetime={t0}/..&properties={pr}'
        r = cu(u)
        try: F = json.loads(r.stdout)['features']
        except Exception: log('errore Canada', r.returncode, r.stdout[:300]); break
        for f in F:
            q = f.get('properties', {}); c = (f.get('geometry') or {}).get('coordinates') or []
            if len(c) < 2 or q.get('air_temp') is None: continue
            k = (q.get('stn_nam-value'), round(c[0], 3), round(c[1], 3))
            if k not in last or q.get('date_tm-value', '') > last[k][0].get('date_tm-value', ''): last[k] = (q, c)
        if len(F) < 10000: break
    n = 0
    for (nm, _, _), (q, c) in last.items():
        try: t = dt.datetime.fromisoformat(q['date_tm-value'].replace('Z', '+00:00'))
        except Exception: continue
        w = next((q[x] for x in W if q.get(x) is not None), None); g = next((q[x] for x in G if q.get(x) is not None), None)
        add(nm or '?', c[1], c[0], c[2] if len(c) > 2 and c[2] is not None and -50 < c[2] < 6000 else None, q['air_temp'], g, w, 'x', t, 90); n += 1
    LOG['x'] = n; log('Environment Canada', n)

def synop_one(tok, knots):
    """the groups after the station number -> T °C, wind km/h, gust km/h (None where missing)"""
    T = w = g = None; k = 1.852 if knots else 3.6; sec = 1
    if len(tok) > 1 and re.fullmatch(r'[\d/]\d\d\d\d', tok[1]): w = int(tok[1][3:]); w = None if w > 98 else w * k
    for x in tok[2:]:
        if x in ('222//', '333', '444', '555') or x.startswith('222'): sec = 3 if x == '333' else 9 if x in ('444', '555') else 2; continue
        if sec == 1 and T is None and re.fullmatch(r'1[01]\d{3}', x): T = int(x[2:]) / 10 * (-1 if x[1] == '1' else 1)
        if sec == 3 and g is None and re.fullmatch(r'91[01]\d\d', x): g = int(x[3:]) * k
    return T, w, g
def synop_parse(txt, last):
    """all the land reports of a file: {station number: (day, hour, T, wind, gust)}"""
    for b in re.split(r'####\d+####', txt):
        for part in b.split('AAXX')[1:]:
            m = re.match(r'\s*(\d\d)(\d\d)([\d/])\s', part)
            if not m or int(m[1]) > 31 or int(m[2]) > 23: continue
            for rep in part[m.end():].split('BBXX')[0].split('='):
                tok = rep.split()
                if len(tok) < 4 or not re.fullmatch(r'\d{5}', tok[0]) or 'NIL' in tok: continue
                T, w, g = synop_one(tok[1:], m[3] in '34')
                if T is not None: last.append((tok[0], int(m[1]), int(m[2]), T, w, g))
    return last
def gts():
    B = 'https://tgftp.nws.noaa.gov/SL.us008001/DF.an/DC.sflnd/DS.synop/'; L = []
    for n, d in re.findall(r'href="(sn\.\d+\.txt)"[^\n]*?(\d\d-\w{3}-\d{4} \d\d:\d\d)', (get(B, 90) or b'').decode('latin1')):
        t = dt.datetime.strptime(d, '%d-%b-%Y %H:%M').replace(tzinfo=dt.timezone.utc)
        if NOW - t < dt.timedelta(minutes=235): L.append(n)
    if not L: log('SYNOP: elenco vuoto'); return
    from concurrent.futures import ThreadPoolExecutor
    P = []
    with ThreadPoolExecutor(4) as ex:
        for x in ex.map(lambda n: get(B + n, 90, 2), L): P = synop_parse((x or b'').decode('latin1'), P)
    co = {}
    for ln in (get('https://www.ncei.noaa.gov/pub/data/noaa/isd-history.csv', 120) or b'').decode('latin-1').splitlines()[1:]:
        q = [x.strip('"') for x in ln.split('","')]
        if len(q) > 10 and re.fullmatch(r'\d{5}0', q[0]) and q[6] and q[7]:
            try: c = (float(q[6]), float(q[7]), float(q[8]) if q[8] else None, q[2].title(), q[10])
            except Exception: continue
            if (c[0] or c[1]) and (q[0][:5] not in co or c[4] > co[q[0][:5]][4]): co[q[0][:5]] = c      # the entry in use most recently
    B_ = {}
    for i, d, h, T, w, g in P:
        t = NOW.replace(hour=h, minute=0, second=0, microsecond=0)
        for k in range(3):
            if t.day == d and t <= NOW + dt.timedelta(minutes=20): break
            t -= dt.timedelta(days=1)
        else: continue
        if i in co and (i not in B_ or t >= B_[i][0]): B_[i] = (t, T, w, g)
    for i, (t, T, w, g) in B_.items(): c = co[i]; add(c[3] or i, c[0], c[1], c[2], T, g, w, 'w', t, 215)
    LOG['w'] = len(B_); log('SYNOP nel mondo', len(B_), 'da', len(L), 'file ·', {n: sum(k.startswith(p_) for k in B_) for n, p_ in (('Birmania', '480'), ('Mongolia', '44'), ('Cina', '5'), ('India', '42'))}, 'senza posizione', len({p_[0] for p_ in P} - set(co)))
def synop_test():
    x = '####018000108####\nSMMO01 X 251200\r\r\nAAXX 25121\r\r\n44292 32975 63204 11235 21280 38721 333 91112=\r\r\n44231 NIL=\r\r\n48097 32970 52703\r\r\n 10262 20225 40101 333 10310=\r\r\n####018000108####\nSNVD BBXX\r\r\n46204 25171 99514 71287 46/// /2110 11007='
    P = synop_parse(x, []); assert P == [('44292', 25, 12, -23.5, 14.4, 43.2), ('48097', 25, 12, 26.2, 10.8, None)], P; assert synop_parse('AAXX 25124\n72295 32966 02510 10150=', [])[0][4] == 18.52; print('SYNOP: prove riuscite')
import sys
if 'test' in sys.argv: synop_test(); sys.exit(0)
def run(f):
    try: f()
    except Exception as e: log('errore', f.__name__, repr(e))
import threading
TH = [threading.Thread(target=run, args=(f,), name=f.__name__, daemon=True) for f in (gts, jma, iem, metie, metar, arpae, lombardia, bolzano, trentino, liguria, toscana, vda, umbria, campania, meteonetwork, dwd, geosphere, meteoswiss, metoffice, ipma, fmi, smhi, arso, dhmz, imgw, eccc)]
for t in TH: t.start()
END = time.time() + 14 * 60
for t in TH: t.join(max(1, END - time.time()))
log('fonti ancora in corso dopo 14 min:', [t.name for t in TH if t.is_alive()])
S = list(S)
# drop exact duplicates (same place) keeping the regional station
seen, out, near = set(), [], set()
for s in sorted(S, key=lambda s: ({'m': 1, 'w': 2}.get(s[7], 0), s[8])):
    k = (round(s[1], 2), round(s[2], 2))
    if k in seen: continue
    if s[7] == 'w':      # a world report only where nothing fresher is within some 12 km
        c = (round(s[1] * 5), round(s[2] * 5))
        if any((c[0] + a, c[1] + b) in near for a in (-1, 0, 1) for b in (-1, 0, 1)): continue
    else: near.add((round(s[1] * 5), round(s[2] * 5)))
    seen.add(k); out.append(s)
# North America and East Asia in files of their own: Europe does not download 7000 American stations
REG_OF = lambda s: ('na' if s[2] < -50 and s[1] > 15 else 'am' if s[2] < -30 else 'oc' if (s[2] > 100 and s[1] <= -10) or s[2] < -150 else 'as' if s[2] > 60 else '')
for rg, keep in (('', lambda k: k not in 'xqj'), ('na', lambda k: k in 'xqmw'), ('am', lambda k: k in 'mw'), ('as', lambda k: k in 'jmw'), ('oc', lambda k: k in 'mw')):
    json.dump({'t': NOW.strftime('%Y-%m-%dT%H:%MZ'), 'n': {k: v for k, v in LOG.items() if keep(k)}, 's': [s for s in out if REG_OF(s) == rg]},
              open(OUT if not rg else os.path.join(os.path.dirname(os.path.abspath(OUT)), f'obs_{rg}.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
log('scritte', len(out), 'stazioni', LOG, 'con pioggia di oggi', sum(1 for x in out if x[9] is not None))

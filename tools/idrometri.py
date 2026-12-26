"""Readings of the river gauges, every hour, for the map of the page "Fiumi e laghi": open data of the agencies, each station placed on the course of its river (data/geo/fiumi.json).
  python tools/idrometri.py OUT      OUT/ora.json {made, src: {key: credit}, s: [{k key, n name, la, lo, h level m, q discharge m3/s, th [three alert levels, m], z state (low, normal, high) given by the agency, r index of the river, x km from the source, t minutes ago, d change of the level or of the discharge in the last 3 hours}]}; OUT/prec.json = the readings of the last 26 hours
Sources: Arpae Emilia-Romagna (CC BY 4.0; also the stations along the Po), Regione Lombardia / ARPA Lombardia (dati.lombardia.it), Hub'Eau (France, Licence Ouverte), PEGELONLINE (WSV, Germany, DL-DE Zero 2.0), Environment Agency (UK, OGL 3.0), IMGW-PIB (Poland), USGS (USA, public domain).
Raw readings, not validated."""
import json, math, os, re, sys, time, urllib.request, urllib.parse, concurrent.futures as cf
UA = {'User-Agent': 'Foreclime/1.0 (github.com/massimilianovitulli/stagionale)'}; NOW = time.time(); D = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
log = lambda *a: print(time.strftime('%H:%M:%S', time.gmtime()), *a, flush=True)
def get(u, to=60):
    for k in range(3):
        try: return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=to).read())
        except Exception as e: err = e; time.sleep(3 + 6 * k)
    raise err
iso = lambda s: __import__('datetime').datetime.fromisoformat(s.replace('Z', '+00:00')).timestamp()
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
L = json.load(open(f'{D}/data/geo/fiumi.json'))
for r in L:
    r['P'] = P = dec(r['g']); c = [0]
    for i in range(1, len(P)): c.append(c[-1] + 111.2 * math.hypot(P[i][0] - P[i - 1][0], (P[i][1] - P[i - 1][1]) * math.cos(math.radians(P[i][0]))))
    r['c'] = c; r['b'] = (min(p[0] for p in P) - .03, max(p[0] for p in P) + .03, min(p[1] for p in P) - .04, max(p[1] for p in P) + .04)
def place(la, lo, mx=1.):
    """(river, km from the source) of the nearest course within mx km"""
    best = None; cx = math.cos(math.radians(la)) * 111.2
    for n, r in enumerate(L):
        b = r['b']
        if not (b[0] <= la <= b[1] and b[2] <= lo <= b[3]): continue
        P = r['P']
        for i in range(1, len(P)):
            x0, y0, x1, y1 = (P[i - 1][1] - lo) * cx, (P[i - 1][0] - la) * 111.2, (P[i][1] - lo) * cx, (P[i][0] - la) * 111.2
            if min(abs(x0), abs(x1)) > 40 or min(abs(y0), abs(y1)) > 40: continue
            dx, dy = x1 - x0, y1 - y0; q = dx * dx + dy * dy; t = max(0, min(1, -(x0 * dx + y0 * dy) / q)) if q else 0; d = math.hypot(x0 + t * dx, y0 + t * dy)
            if d <= mx and (best is None or d < best[0]): best = (d, n, r['c'][i - 1] + t * (r['c'][i] - r['c'][i - 1]))
    return best and best[1:]
def tit(s): return ' '.join(w if len(w) < 3 and i else w[:1].upper() + w[1:].lower() for i, w in enumerate(s.split())) if s.isupper() else s   # names all in capitals
def arpae():
    for back in (1800, 2700, 3600, 5400):
        j = get(f'https://allertameteo.regione.emilia-romagna.it/o/api/allerta/get-sensor-values-no-time?variabile=254,0,0/1,-,-,-/B13215&time={int((NOW - back) // 900 * 900000)}'); S = [x for x in j if 'idstazione' in x]
        if sum(x['value'] is not None for x in S) > 120: break
    t = next((int(x['time']) / 1000 for x in j if 'time' in x and 'idstazione' not in x), NOW - back)
    return [dict(k='er' + x['idstazione'], n=re.sub(r'\s+(SIAP|idro|Idro|AIPO)\b', '', x['nomestaz']), la=int(x['lat']) / 1e5, lo=int(x['lon']) / 1e5, h=x['value'], th=[x['soglia1'], x['soglia2'], x['soglia3']] if x['soglia2'] else None, at=t) for x in S if x['value'] is not None and not re.search(r'Opera Po|Mandracchio|Boicelli|[Cc]anale|Invaso|Diga|impianto|Navile|Salto|Burana|porto$', x['nomestaz'])]
def lombardia():
    B = 'https://www.dati.lombardia.it/resource/'; S = [x for x in get(B + 'nf78-nj6b.json?$where=' + urllib.parse.quote("tipologia in('Livello Idrometrico','Portata fiume') AND storico='N'") + '&$limit=500')]; I = {x['idsensore']: x for x in S}; O = {}
    since = time.strftime('%Y-%m-%dT%H:%M:%S', time.gmtime(NOW + 3600 - 4 * 3600)); K = list(I)
    for a in range(0, len(K), 60):
        w = f"idsensore in({','.join(repr(k) for k in K[a:a + 60])}) AND data>'{since}'"
        for x in get(B + '647i-nhxk.json?$where=' + urllib.parse.quote(w) + '&$order=data&$limit=5000', 120):
            v = float(x['valore'])
            if v <= -999 or x.get('stato') not in ('VA', None): continue
            s = I[x['idsensore']]; o = O.setdefault(s['nomestazione'], dict(k='lo' + s['idstazione'], n=tit(re.sub(r'\s+S[SP] ?\d+$', '', s['nomestazione'])), la=float(s['lat']), lo=float(s['lng']))); o['q' if s['tipologia'].startswith('Portata') else 'h'] = v if s['tipologia'].startswith('Portata') else v / 100; o['at'] = iso(x['data'][:19] + '+01:00')
    return list(O.values())
def francia():
    J = get('https://hubeau.eaufrance.fr/api/v2/hydrometrie/referentiel/stations?en_service=true&format=json&size=10000&fields=code_station,libelle_station,longitude_station,latitude_station,libelle_cours_eau')['data']; S = {}
    for x in J:
        if x['latitude_station'] and (p := place(x['latitude_station'], x['longitude_station'], .7)): S[x['code_station']] = (x, p)
    O, K = {}, list(S); since = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(NOW - 3 * 3600))
    for a in range(0, len(K), 60):
        for x in get(f'https://hubeau.eaufrance.fr/api/v2/hydrometrie/observations_tr?code_entite={",".join(K[a:a + 60])}&grandeur_hydro=Q&date_debut_obs={since}&size=20000&sort=asc&fields=code_station,date_obs,resultat_obs')['data']:
            if x['resultat_obs'] is None or x['code_station'] not in S: continue
            s, p = S[x['code_station']]; n = s['libelle_station']; n = n.split(' à ', 1)[-1] if ' à ' in n else n; O[x['code_station']] = dict(k='fr' + x['code_station'], n=n.split(' - ')[0].split(' [')[0], la=s['latitude_station'], lo=s['longitude_station'], q=x['resultat_obs'] / 1000, at=iso(x['date_obs']), r=p[0], x=p[1])
    return list(O.values())
def germania():
    O = []
    for x in get('https://www.pegelonline.wsv.de/webservices/rest-api/v2/stations.json?includeTimeseries=true&includeCurrentMeasurement=true'):
        if 'latitude' not in x: continue
        o = dict(k='de' + x['number'], n=tit(x['longname']), la=x['latitude'], lo=x['longitude'])
        for t in x['timeseries']:
            m = t.get('currentMeasurement')
            if not m or m.get('value') is None: continue
            if t['shortname'] == 'W' and t['unit'] == 'cm': o.update(h=m['value'] / 100, at=iso(m['timestamp'])); z = m.get('stateMnwMhw'); o.update({'z': z} if z in ('low', 'normal', 'high') else {})
            if t['shortname'] == 'Q': o.update(q=m['value'], at=iso(m['timestamp']))
        if 'at' in o: O.append(o)
    return O
def regno():
    B = 'https://environment.data.gov.uk/flood-monitoring/'; S = {}
    for x in get(B + 'id/stations?parameter=flow&_limit=4000')['items']:
        if not isinstance(x.get('lat'), (int, float)) or not isinstance(x.get('long'), (int, float)): continue
        p = place(x['lat'], x['long'], .6)
        if p:
            for m in x.get('measures', []):
                if m.get('parameter') == 'flow' and m.get('unitName') == 'm3/s': S[m['@id'].rsplit('/', 1)[-1]] = (x, p)
    O = {}
    for q in get(B + 'data/readings?latest&parameter=flow&_limit=5000')['items']:
        m = (q['measure'] if isinstance(q['measure'], str) else q['measure']['@id']).rsplit('/', 1)[-1]
        if m in S and isinstance(q.get('value'), (int, float)): x, p = S[m]; O[x['@id']] = dict(k='gb' + x['@id'].rsplit('/', 1)[-1], n=x['label'] if isinstance(x['label'], str) else x['label'][0], la=x['lat'], lo=x['long'], q=q['value'], at=iso(q['dateTime']), r=p[0], x=p[1])
    return list(O.values())
def polonia():
    O = []; f = lambda v: float(v) if v not in (None, '') else None; W = lambda s: iso(s.replace(' ', 'T') + '+00:00')
    for x in get('https://danepubliczne.imgw.pl/api/data/hydro'):
        if not x.get('lat') or not x.get('stan_wody') or not x.get('stan_wody_data_pomiaru'): continue
        p = place(float(x['lat']), float(x['lon']), .8)
        if not p: continue
        o = dict(k='pl' + x['id_stacji'], n=x['stacja'], la=float(x['lat']), lo=float(x['lon']), h=f(x['stan_wody']) / 100, at=W(x['stan_wody_data_pomiaru']), r=p[0], x=p[1]); a, b = f(x.get('stan_ostrzegawczy')), f(x.get('stan_alarmowy'))
        if a and b: o['th'] = [a / 100, b / 100, 0]
        if x.get('przeplyw') and x.get('przeplyw_data') and NOW - W(x['przeplyw_data']) < 6 * 3600: o['q'] = f(x['przeplyw'])
        O.append(o)
    return O
def usa():
    O = []
    for t in get('https://waterservices.usgs.gov/nwis/iv/?format=json&parameterCd=00060&sites=07010000,07374000,07032000,07289000,05587450,05420500,06610000,06807000,06893000,06934500,06342500,03294500,03255000,03086000,03381700,14105700,14144700,14246900')['value']['timeSeries']:
        v = t['values'][0]['value'] if t['values'] else []; s = t['sourceInfo']; g = s['geoLocation']['geogLocation']
        if v and float(v[-1]['value']) > 0: O.append(dict(k='us' + s['siteCode'][0]['value'], n=(s['siteName'].split(' AT ', 1)[-1] if ' AT ' in s['siteName'] else s['siteName']).title(), la=g['latitude'], lo=g['longitude'], q=float(v[-1]['value']) * .0283168, at=iso(v[-1]['dateTime'])))
    return O
MH = {'dpcn-basilicata': ('bs', 'Centro Funzionale Regione Basilicata'), 'dpcn-bolzanoboze': ('bz', 'Provincia autonoma di Bolzano'), 'dpcn-calabria': ('cl', 'Arpacal, Centro Funzionale Calabria'), 'dpcn-campania': ('ca', 'Centro Funzionale Regione Campania'), 'dpcn-lazio': ('lz', 'Centro Funzionale Regione Lazio'), 'dpcn-liguria': ('lg', 'Arpal, Regione Liguria'),
      'dpcn-molise': ('ml', 'Centro Funzionale Regione Molise'), 'dpcn-piemonte': ('pm', 'Arpa Piemonte'), 'dpcn-puglia': ('pu', 'Centro Funzionale Regione Puglia'), 'dpcn-sicilia': ('sc', 'Regione Siciliana'), 'dpcn-umbria': ('um', 'Servizio Idrografico Regione Umbria')}
def italia(net):
    """the regional networks on the national platform MeteoHub (Agenzia ItaliaMeteo), CC BY 4.0"""
    f = lambda t: time.strftime('%Y-%m-%d %H:%M', time.gmtime(t)); q = f'reftime: >={f(NOW - 3 * 3600)},<={f(NOW)};product:B13215;license:CCBY_COMPLIANT'; O = {}
    for s in get('https://meteohub.agenziaitaliameteo.it/api/observations?' + urllib.parse.urlencode({'networks': net, 'q': q}), 90)['data']:
        st = s['stat']; nm = next((str(x['val']) for x in st.get('details', []) if x.get('var') == 'B01019'), None) or next((str(x['val']) for x in st.get('details', []) if x.get('val')), '')
        for p in s.get('prod', []):
            V = [v for v in p['val'] if v.get('val') is not None] if p['var'] == 'B13215' else []
            if not V or not nm: continue
            v = max(V, key=lambda v: v['ref']); k = MH[net][0] + format(int((st['lat'] + 90) * 1e4) * 4000000 + int((st['lon'] + 180) * 1e4), 'x')
            if re.search(r'\b(diga|invaso|lago|traversa|freatimetro|mareografo|porto|cassa|canale|galleria)\b', nm, re.I) or abs(v['val']) > 12: continue
            O[k] = dict(k=k, n=tit(re.sub(r'\s+', ' ', nm)).strip(' -'), la=st['lat'], lo=st['lon'], h=v['val'], at=iso(v['ref'] + '+00:00'), it=1)
    if net == 'dpcn-piemonte':      # alert levels of each station, from Arpa Piemonte itself (CC BY 4.0)
        try:
            A = [(x['lat'], x['lng'], [float(x[a]) for a in ('guard_threshold', 'danger_threshold')], x.get('river_name')) for x in get('https://utility.arpa.piemonte.it/api_realtime/pie_anag') if x.get('guard_threshold') and x.get('danger_threshold')]
            for o in O.values():
                b = min(A, key=lambda a: abs(a[0] - o['la']) + abs(a[1] - o['lo']))
                if abs(b[0] - o['la']) + abs(b[1] - o['lo']) < .004 and 0 < b[2][0] < b[2][1]: o['th'] = b[2] + [0]
        except Exception as e: log('soglie Piemonte', repr(e)[:100])
    return list(O.values())
def veneto():
    T = json.load(open(f'{D}/data/geo/soglie_ve.json')) if os.path.exists(f'{D}/data/geo/soglie_ve.json') else {}
    return [dict(k=f"ve{x['codice_stazione']}", n=x['nome_stazione'], la=x['latitudine'], lo=x['longitudine'], h=x['livello'], at=iso(x['dataora'] + '+01:00'), it=1, th=T.get(str(x['codice_stazione']))) for x in get('https://api.arpa.veneto.it/REST/v1/meteo_meteogrammilivello')['data'] if x['livello'] is not None and x['tipo'] == 'LIDRO' and not re.search(r'\b(lago|cassa|invaso|diga)\b', x['nome_stazione'], re.I)]
SRC = {'er': ('Arpae Emilia-Romagna (livelli CC BY 4.0, soglie CC BY-NC-SA 4.0)', arpae), 'lo': ('Regione Lombardia, ARPA Lombardia', lombardia), 'fr': ("Hub'Eau, Eaufrance (Licence Ouverte)", francia), 'de': ('PEGELONLINE, WSV (DL-DE Zero 2.0)', germania), 'gb': ('Environment Agency (Open Government Licence v3.0)', regno), 've': ('ARPAV, CC BY 4.0', veneto), 'pl': ('IMGW-PIB', polonia), 'us': ('USGS', usa)}
SRC.update({c: (n + ', tramite MeteoHub (CC BY 4.0)', lambda net=net: italia(net)) for net, (c, n) in MH.items()})
IT = {'er', 'lo', 've'} | {c for c, _ in MH.values()}
if __name__ == '__main__':
    out = sys.argv[1]; os.makedirs(out, exist_ok=True); H = {}
    try: H = json.load(open(f'{out}/prec.json'))
    except Exception: pass
    O = []
    with cf.ThreadPoolExecutor(4) as ex:
        for f, k in {ex.submit(v[1]): k for k, v in SRC.items()}.items():
            try: R = f.result()
            except Exception as e: log('NO', k, repr(e)[:160]); continue
            n = 0
            for o in R:
                if NOW - o['at'] > 6 * 3600 or o['at'] > NOW + 900: continue
                if 'r' not in o:
                    p = place(o['la'], o['lo'], 1.5 if o['k'][:2] == 'us' else 1.)
                    if p and o.get('it') and not any(a.lower() in o['n'].lower() for a in L[p[0]]['n']) and not place(o['la'], o['lo'], .3): p = None   # a stream near the big river
                    if p: o['r'], o['x'] = p
                    elif not o.get('th') and not o.get('it'): continue
                v = o['q'] if o.get('q') is not None else o.get('h')
                if v is None: continue
                h = [q for q in H.get(o['k'], []) if NOW - q[0] < 26 * 3600 and q[0] < o['at'] - 600]; old = [q for q in h if 2 * 3600 <= o['at'] - q[0] <= 4.5 * 3600]; H[o['k']] = h + [[round(o['at']), round(v, 3), 'q' if o.get('q') is not None else 'h']]
                if old and old[-1][2] == H[o['k']][-1][2]: o['d'] = round((v - old[-1][1]) / (o['at'] - old[-1][0]) * 10800, 3)
                e = {'k': o['k'], 'n': o['n'].strip()[:40], 'la': round(o['la'], 4), 'lo': round(o['lo'], 4), 't': round((NOW - o['at']) / 60)}
                for a, b in (('h', 2), ('q', 2), ('d', 3), ('x', 1)):
                    if o.get(a) is not None: e[a] = round(o[a], b)
                for a in ('th', 'z', 'r'):
                    if o.get(a) is not None: e[a] = o[a]
                O.append(e); n += 1
            log(k, 'stazioni', len(R), 'tenute', n, 'su un fiume disegnato', sum('r' in o for o in O if o['k'].startswith(k)))
    # the same gauge from two networks (borders): the one with alert levels or discharge stays
    C, U = {}, []
    for e in sorted(O, key=lambda e: (e.get('th') is None, e.get('q') is None)):
        c = (round(e['la'] / .003), round(e['lo'] / .004))
        if any((c[0] + a, c[1] + b) in C for a in (-1, 0, 1) for b in (-1, 0, 1)) and e['k'][:2] in IT: continue
        C[c] = 1; U.append(e)
    log('doppioni tolti', len(O) - len(U)); O = U; assert len(O) > 50; H = {k: v for k, v in H.items() if NOW - v[-1][0] < 26 * 3600}
    json.dump({'v': 1, 'made': round(NOW * 1000), 'src': {k: v[0] for k, v in SRC.items()}, 's': O}, open(f'{out}/ora.json', 'w'), ensure_ascii=False, separators=(',', ':')); json.dump(H, open(f'{out}/prec.json', 'w'), separators=(',', ':')); log('fatto', len(O), 'stazioni', os.path.getsize(f'{out}/ora.json') // 1024, 'KB')

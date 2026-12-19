"""Cities for the Città search outside Europe, same format as data/europa.json:
[name_it, country ISO2, lat, lon, elevation_m, population, capital (1/0), name_en]
  data/nordamerica.json   United States, Canada, Mexico: cities from 150,000 inhabitants (Wikidata) plus the capitals
  data/sudestasiatico.json Thailand, Malaysia, Indonesia, Laos, Cambodia, Myanmar, Vietnam, Philippines, Singapore, Brunei,
                          Timor-Leste: cities from 100,000 inhabitants plus capitals and the main tourist places (list below)
Elevations from the Open-Meteo elevation API (Copernicus DEM 90 m)."""
import json, time, urllib.request, urllib.parse
UA = {'User-Agent': 'SeasonWeatherz/1.0 (github.com/massimilianovitulli/stagionale)', 'Accept': 'application/sparql-results+json'}
def log(*a): print('[città]', *a, flush=True)
def sparql(q):
    for k in range(4):
        try:
            u = 'https://query.wikidata.org/sparql?format=json&query=' + urllib.parse.quote(q)
            return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=70).read())['results']['bindings']
        except Exception as e: log('riprovo', str(e)[:80]); time.sleep(10 * (k + 1))
    return []
def cities(iso, minpop):
    q = f'''SELECT ?c ?it ?en ?pop ?coord ?cap WHERE {{
      ?country wdt:P297 "{iso}". ?c wdt:P17 ?country; wdt:P1082 ?pop; wdt:P625 ?coord.
      VALUES ?t {{ wd:Q515 wd:Q486972 wd:Q3957 wd:Q1549591 wd:Q200250 wd:Q1637706 }} ?c wdt:P31/wdt:P279? ?t. FILTER(?pop >= {minpop})
      OPTIONAL {{ ?country wdt:P36 ?cap0. FILTER(?cap0 = ?c) BIND(1 AS ?cap) }}
      OPTIONAL {{ ?c rdfs:label ?it FILTER(lang(?it) = "it") }} OPTIONAL {{ ?c rdfs:label ?en FILTER(lang(?en) = "en") }} }}'''
    out = {}
    for b in sparql(q):
        try:
            lon, lat = map(float, b['coord']['value'].replace('Point(', '').replace(')', '').split())
            en = b.get('en', {}).get('value') or b.get('it', {}).get('value'); it = b.get('it', {}).get('value') or en
            if not en: continue
            pop = int(float(b['pop']['value'])); k = b['c']['value']
            if k not in out or pop > out[k][5]: out[k] = [it, iso, round(lat, 4), round(lon, 4), None, pop, 1 if b.get('cap') else 0, en]
        except Exception: pass
    log(iso, len(out)); return list(out.values())
def extras(names, iso):
    """tourist places below the population threshold, looked up by English name"""
    out = []
    for n in names:
        q = f'''SELECT ?c ?it ?coord ?pop WHERE {{ ?country wdt:P297 "{iso}". ?c rdfs:label "{n}"@en; wdt:P17 ?country; wdt:P625 ?coord.
          OPTIONAL {{ ?c wdt:P1082 ?pop }} OPTIONAL {{ ?c rdfs:label ?it FILTER(lang(?it) = "it") }} }} LIMIT 1'''
        r = sparql(q)
        if not r: log('non trovato', n); continue
        b = r[0]; lon, lat = map(float, b['coord']['value'].replace('Point(', '').replace(')', '').split())
        out.append([b.get('it', {}).get('value') or n, iso, round(lat, 4), round(lon, 4), None, int(float(b.get('pop', {}).get('value', 0) or 0)), 0, n]); time.sleep(1)
    return out
def elevations(L):
    for i in range(0, len(L), 90):
        ch = L[i:i + 90]
        u = 'https://api.open-meteo.com/v1/elevation?latitude=' + ','.join(str(c[2]) for c in ch) + '&longitude=' + ','.join(str(c[3]) for c in ch)
        for k in range(6):
            try:
                for c, e in zip(ch, json.loads(urllib.request.urlopen(u, timeout=60).read())['elevation']): c[4] = int(round(e))
                break
            except Exception as e: log('quote, riprovo', str(e)[:60]); time.sleep(30)
        time.sleep(2)
    for c in L:
        if c[4] is None: c[4] = 0
def dedup(L):
    L.sort(key=lambda c: -c[5]); out = []
    for c in L:
        if not any(abs(c[2] - o[2]) < 0.05 and abs(c[3] - o[3]) < 0.05 for o in out) and not any(c[7] == o[7] and c[1] == o[1] for o in out): out.append(c)
    return out
SEA_EXTRA = {'TH': ['Phuket', 'Krabi', 'Ko Samui', 'Pai', 'Chiang Rai', 'Hua Hin', 'Ayutthaya', 'Kanchanaburi', 'Sukhothai', 'Ko Pha-ngan', 'Ko Lanta', 'Ko Tao', 'Pattaya'],
             'MY': ['Langkawi', 'George Town', 'Malacca City', 'Cameron Highlands', 'Kota Bharu', 'Kuching', 'Kota Kinabalu'],
             'ID': ['Ubud', 'Denpasar', 'Kuta', 'Labuan Bajo', 'Lombok', 'Yogyakarta', 'Gili Trawangan', 'Bukittinggi', 'Raja Ampat'],
             'LA': ['Luang Prabang', 'Vang Vieng', 'Pakse', 'Don Det'], 'KH': ['Siem Reap', 'Kampot', 'Sihanoukville', 'Battambang', 'Kep'],
             'MM': ['Bagan', 'Inle Lake', 'Mandalay', 'Ngapali', 'Hpa-An'], 'VN': ['Hoi An', 'Sa Pa', 'Ha Long', 'Hue', 'Da Lat', 'Phu Quoc', 'Nha Trang'],
             'PH': ['El Nido', 'Coron', 'Boracay', 'Siargao', 'Moalboal']}
NA_EXTRA = {'US': ['Key West', 'Aspen', 'Jackson', 'Moab', 'Flagstaff', 'Anchorage', 'Fairbanks', 'Juneau', 'Lake Tahoe', 'Yellowstone National Park', 'Honolulu'],
            'CA': ['Banff', 'Whistler', 'Jasper', 'Yellowknife', 'Whitehorse', 'Quebec City'], 'MX': ['Tulum', 'Playa del Carmen', 'Cancún', 'Oaxaca de Juárez', 'San Cristóbal de las Casas']}
NA = []
for iso, mp in (('US', 150000), ('CA', 100000), ('MX', 200000)): NA += cities(iso, mp); time.sleep(3)
for iso, L in NA_EXTRA.items(): NA += extras(L, iso)
NA = dedup(NA); elevations(NA); json.dump(NA, open('data/nordamerica.json', 'w'), ensure_ascii=False, separators=(',', ':')); log('Nord America', len(NA))
SEA = []
for iso in ('TH', 'MY', 'ID', 'LA', 'KH', 'MM', 'VN', 'PH', 'SG', 'BN', 'TL'): SEA += cities(iso, 100000 if iso not in ('LA', 'KH', 'BN', 'TL', 'SG') else 20000); time.sleep(3)
for iso, L in SEA_EXTRA.items(): SEA += extras(L, iso)
SEA = dedup(SEA); elevations(SEA); json.dump(SEA, open('data/sudestasiatico.json', 'w'), ensure_ascii=False, separators=(',', ':')); log('Sud-est asiatico', len(SEA))

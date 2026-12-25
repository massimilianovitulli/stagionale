"""Cities for the Città search outside Europe, same format as data/europa.json:
[name_it, country ISO2, lat, lon, elevation_m, population, capital (1/0), name_en]
  data/nordamerica.json   United States, Canada, Mexico: cities from 150,000 inhabitants (GeoNames) plus the capitals
  data/sudestasiatico.json Thailand, Malaysia, Indonesia, Laos, Cambodia, Myanmar, Vietnam, Philippines, Singapore, Brunei,
                          Timor-Leste: cities from 100,000 inhabitants plus capitals and the main tourist places (list below)
Source: GeoNames (CC BY 4.0) cities1000 and per-country dumps; elevation from the GeoNames DEM column."""
import json, time, urllib.request, urllib.parse
UA = {'User-Agent': 'Foreclime/1.0 (github.com/massimilianovitulli/stagionale)', 'Accept': 'application/sparql-results+json'}
def log(*a): print('[città]', *a, flush=True)
import zipfile, io
GN = 'https://download.geonames.org/export/dump/'
def gn_rows(name):
    for k in range(4):
        try:
            b = urllib.request.urlopen(urllib.request.Request(GN + name, headers=UA), timeout=300).read(); break
        except Exception as e: log('riprovo', name, str(e)[:80]); time.sleep(15 * (k + 1))
    else: return []
    z = zipfile.ZipFile(io.BytesIO(b)); f = [n for n in z.namelist() if n.endswith('.txt') and 'readme' not in n.lower()][0]
    return [l.split('\t') for l in z.read(f).decode('utf-8').splitlines()]
IT = {'Seoul': 'Seul', 'Tokyo': 'Tokyo', 'Kyoto': 'Kyoto', 'New York City': 'New York', 'Mexico City': 'Città del Messico', 'Philadelphia': 'Filadelfia', 'Ho Chi Minh City': 'Città di Ho Chi Minh', 'Jakarta': 'Giacarta', 'Hanoi': 'Hanoi', 'Singapore': 'Singapore',
      'Quebec': 'Québec', 'Montreal': 'Montréal', 'Havana': 'L\'Avana', 'Guatemala City': 'Città del Guatemala', 'Panamá': 'Panamá', 'Panama City': 'Panamá', 'Santo Domingo': 'Santo Domingo', 'Port of Spain': 'Port of Spain', 'Malacca': 'Malacca', 'Rangoon': 'Yangon', 'Yangon': 'Yangon', 'Hue': 'Huế', 'Manila': 'Manila'}
def row(r, cap=None):
    en = {'New York City': 'New York'}.get(r[2], r[2]) or r[1]; el = r[16] if r[16] not in ('', '-9999') else (r[15] or '0')
    return [IT.get(r[2], IT.get(en, r[1])), r[8], round(float(r[4]), 4), round(float(r[5]), 4), int(float(el)), int(r[14] or 0), 1 if (cap if cap is not None else r[7] == 'PPLC') else 0, en]
ALL = gn_rows('cities1000.zip'); log('GeoNames cities1000', len(ALL))
GID = {}   # id(row) -> GeoNames id, for the Italian names
def cities(iso, minpop, adm=('PPLC', 'PPLA')):
    out = []
    if 'PPLA2' in adm and iso not in EU and sum(1 for r in ALL if r[8] == iso and r[7] == 'PPLA2') > 120: adm = ('PPLC', 'PPLA')   # second level = municipalities there, not provinces
    for r in ALL:
        if r[8] == iso and r[6] == 'P' and r[7] != 'PPLX' and r[2] not in ('Brooklyn', 'Queens', 'The Bronx', 'Bronx', 'Manhattan', 'Staten Island') and (int(r[14] or 0) >= minpop or r[7] in adm):
            x = row(r); GID[id(x)] = r[0]; out.append(x)
    log(iso, len(out)); return out
def extras(names, iso):
    """tourist places below the population threshold (towns, islands, lakes, parks), looked up by name in the country dump"""
    R = gn_rows(iso + '.zip'); out = []; rank = {'P': 0, 'T': 1, 'L': 2, 'H': 3}
    for n in names:
        lo = n.lower()
        c = [r for r in R if len(r) > 16 and r[6] in rank and (r[1].lower() == lo or r[2].lower() == lo)]
        if not c: c = [r for r in R if len(r) > 16 and r[6] in rank and lo in [a.lower() for a in r[3].split(',')]]
        if not c: log('non trovato', iso, n); continue
        c.sort(key=lambda r: (rank[r[6]], -int(r[14] or 0))); x = row(c[0]); x[7] = n; x[0] = IT.get(n, n); out.append(x)
    return out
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
for iso, mp in (('US', 40000), ('CA', 10000), ('MX', 50000)): NA += cities(iso, mp)        # plus every state / province capital
for iso, L in NA_EXTRA.items(): NA += extras(L, iso)
NA = dedup(NA); json.dump(NA, open('data/nordamerica.json', 'w'), ensure_ascii=False, separators=(',', ':')); log('Nord America', len(NA))
SEA = []
for iso in ('TH', 'MY', 'ID', 'LA', 'KH', 'MM', 'VN', 'PH', 'SG', 'BN', 'TL'): SEA += cities(iso, 40000 if iso not in ('LA', 'KH', 'BN', 'TL', 'SG') else 10000)
for iso, L in SEA_EXTRA.items(): SEA += extras(L, iso)
SEA = dedup(SEA); json.dump(SEA, open('data/sudestasiatico.json', 'w'), ensure_ascii=False, separators=(',', ':')); log('Sud-est asiatico', len(SEA))

JK_EXTRA = {'JP': ['Niseko', 'Hakuba', 'Hakone', 'Nikko', 'Takayama', 'Kanazawa', 'Furano', 'Shirakawa', 'Miyajima', 'Naha', 'Ishigaki'], 'KR': ['Seogwipo', 'Gyeongju', 'Sokcho', 'Pyeongchang']}
JK = []
for iso, mp in (('JP', 50000), ('KR', 50000)): JK += cities(iso, mp)
for iso, L in JK_EXTRA.items(): JK += extras(L, iso)
JK = dedup(JK); json.dump(JK, open('data/giapponecorea.json', 'w'), ensure_ascii=False, separators=(',', ':')); log('Giappone e Corea', len(JK))

# ---- Central America and the Caribbean (data/caraibi.json): southern Mexico (south of 22°N, east of 99°W), Guatemala to Panama, the islands
CA_EXTRA = {'MX': ['Cancún', 'Playa del Carmen', 'Tulum', 'Cozumel', 'Isla Mujeres', 'Holbox', 'Bacalar', 'Mérida', 'Palenque', 'San Cristóbal de las Casas', 'Puerto Escondido', 'Huatulco'],
            'GT': ['Antigua Guatemala', 'Flores', 'Panajachel', 'Tikal'], 'BZ': ['San Pedro', 'Caye Caulker', 'Placencia', 'San Ignacio'],
            'HN': ['Roatán', 'Copán Ruinas', 'La Ceiba', 'Utila'], 'SV': ['El Tunco', 'Suchitoto'], 'NI': ['Granada', 'San Juan del Sur', 'Ometepe'],
            'CR': ['Tamarindo', 'La Fortuna', 'Puerto Viejo de Talamanca', 'Monteverde', 'Manuel Antonio', 'Santa Teresa'], 'PA': ['Bocas del Toro', 'Boquete', 'El Valle de Antón'],
            'CU': ['Varadero', 'Trinidad', 'Viñales', 'Cayo Coco', 'Cayo Largo', 'Baracoa'], 'DO': ['Punta Cana', 'Puerto Plata', 'Samaná', 'La Romana', 'Bayahibe', 'Las Terrenas'],
            'JM': ['Montego Bay', 'Negril', 'Ocho Rios', 'Port Antonio'], 'BS': ['Nassau', 'Freeport', 'George Town'], 'PR': ['Rincón', 'Culebra', 'Vieques'],
            'AW': ['Oranjestad'], 'CW': ['Willemstad'], 'BQ': ['Kralendijk'], 'GP': ['Pointe-à-Pitre', 'Sainte-Anne'], 'MQ': ['Fort-de-France', 'Sainte-Anne'],
            'LC': ['Castries', 'Soufrière'], 'BB': ['Bridgetown'], 'AG': ["Saint John's"], 'TC': ['Providenciales'], 'KY': ['George Town'], 'VG': ['Road Town'],
            'VI': ['Charlotte Amalie'], 'SX': ['Philipsburg'], 'MF': ['Marigot'], 'BL': ['Gustavia'], 'TT': ['Port of Spain', 'Scarborough'], 'GD': ["Saint George's"],
            'VC': ['Kingstown'], 'DM': ['Roseau'], 'KN': ['Basseterre'], 'AI': ['The Valley']}
CA = [c for c in cities('MX', 50000) if c[2] < 22 and c[3] > -99]
for iso in ('GT', 'BZ', 'HN', 'SV', 'NI', 'CR', 'PA', 'CU', 'DO', 'HT', 'JM', 'PR'): CA += cities(iso, 40000 if iso in ('GT', 'HN', 'CU', 'DO', 'HT') else 15000)
for iso in ('BS', 'TC', 'KY', 'VG', 'VI', 'AI', 'KN', 'AG', 'MS', 'GP', 'DM', 'MQ', 'LC', 'VC', 'BB', 'GD', 'TT', 'AW', 'CW', 'BQ', 'SX', 'MF', 'BL'): CA += cities(iso, 5000)
for iso, L in CA_EXTRA.items(): CA += extras(L, iso)
CA.append(['Roatán', 'HN', 16.3167, -86.5333, 10, 0, 0, 'Roatan'])    # the island town is not a populated place in GeoNames
CA = dedup(CA); json.dump(CA, open('data/caraibi.json', 'w'), ensure_ascii=False, separators=(',', ':')); log('America centrale e Caraibi', len(CA))

# ---- one search for the whole world (data/mondo.json): the zone files above, Europe with every province / county capital,
#      and the other countries with their capitals, region capitals and main cities. Italy stays in data/comuni.json.
EU = {'AL': 10000, 'AD': 1000, 'AT': 15000, 'BY': 50000, 'BE': 20000, 'BA': 20000, 'BG': 20000, 'HR': 15000, 'CY': 10000, 'CZ': 20000, 'DK': 15000, 'EE': 10000,
      'FO': 2000, 'FI': 15000, 'FR': 30000, 'DE': 50000, 'GI': 1000, 'GR': 20000, 'HU': 20000, 'IS': 2000, 'IE': 10000, 'IM': 5000, 'JE': 5000, 'GG': 5000, 'XK': 20000,
      'LV': 10000, 'LI': 1000, 'LT': 15000, 'LU': 5000, 'MT': 5000, 'MD': 20000, 'MC': 1000, 'ME': 5000, 'NL': 30000, 'MK': 15000, 'NO': 10000, 'PL': 40000,
      'PT': 20000, 'RO': 30000, 'RU': 150000, 'SM': 1000, 'RS': 20000, 'SK': 20000, 'SI': 10000, 'ES': 40000, 'SE': 15000, 'CH': 15000, 'TR': 80000, 'UA': 60000,
      'GB': 50000, 'VA': 0, 'AX': 2000, 'SJ': 500}
WORLD_C = {'AU': 20000, 'NZ': 10000, 'CN': 700000, 'BR': 200000, 'AR': 80000, 'MA': 60000, 'EG': 150000, 'JO': 40000, 'SA': 150000, 'QA': 10000, 'AE': 20000,
           'TN': 60000, 'IL': 60000, 'ZA': 150000, 'IN': 800000, 'CL': 100000, 'PE': 200000, 'KE': 300000, 'MV': 3000, 'OM': 50000, 'BH': 30000, 'KW': 50000,
           'CO': 300000, 'UY': 50000, 'TZ': 300000, 'MU': 20000, 'SC': 2000, 'LK': 100000, 'NP': 100000, 'HK': 100000, 'MO': 0, 'TW': 200000, 'MN': 100000,
           'GE': 30000, 'AM': 30000, 'AZ': 50000, 'KZ': 150000, 'UZ': 200000, 'IR': 400000, 'LB': 50000, 'CV': 5000}
WORLD_EXTRA = {'EG': ['Sharm el-Sheikh', 'Hurghada', 'Marsa Alam', 'Luxor', 'Aswan', 'Dahab', 'El Gouna'], 'JO': ['Petra', 'Aqaba', 'Wadi Musa', 'Madaba'],
               'MA': ['Essaouira', 'Chefchaouen', 'Merzouga', 'Ouarzazate', 'Agadir', 'Ifrane'], 'TN': ['Djerba', 'Hammamet', 'Tozeur', 'Sousse', 'Monastir'],
               'GR': ['Fira', 'Mykonos', 'Chania', 'Rhodes', 'Corfu', 'Zakynthos', 'Kos', 'Naxos', 'Paros', 'Lindos'], 'ES': ['Ibiza', 'Formentera', 'Marbella', 'Benidorm', 'Sitges', 'Lloret de Mar', 'Maspalomas', 'Corralejo', 'Puerto de la Cruz'],
               'PT': ['Lagos', 'Sintra', 'Albufeira', 'Funchal', 'Ponta Delgada'], 'FR': ['Chamonix', "Val d'Isère", 'Courchevel', 'Saint-Tropez', 'Biarritz', 'Ajaccio', 'Bastia', 'Calvi', 'Porto-Vecchio', 'Bonifacio', 'Annecy', 'Menton'],
               'CH': ['Zermatt', 'St. Moritz', 'Davos', 'Grindelwald', 'Interlaken', 'Verbier'], 'AT': ['Kitzbühel', 'Ischgl', 'Sölden', 'Hallstatt', 'Zell am See', 'Lech'],
               'DE': ['Garmisch-Partenkirchen', 'Berchtesgaden', 'Füssen', 'Sylt', 'Rothenburg ob der Tauber'], 'NO': ['Tromsø', 'Svolvær', 'Reine', 'Geiranger', 'Flåm', 'Alta', 'Hammerfest', 'Honningsvåg', 'Longyearbyen'],
               'SE': ['Kiruna', 'Abisko', 'Visby', 'Åre'], 'FI': ['Rovaniemi', 'Saariselkä', 'Levi', 'Ivalo'], 'IS': ['Vík', 'Höfn', 'Húsavík', 'Akureyri'],
               'HR': ['Dubrovnik', 'Hvar', 'Rovinj', 'Makarska', 'Bol', 'Korčula'], 'ME': ['Kotor', 'Budva'], 'SI': ['Bled', 'Bovec', 'Kranjska Gora', 'Piran', 'Portorož'],
               'CY': ['Ayia Napa', 'Paphos'], 'MT': ['Valletta', 'Mellieħa', 'Victoria'], 'TR': ['Bodrum', 'Fethiye', 'Göreme', 'Kaş', 'Marmaris', 'Alanya', 'Pamukkale'],
               'BG': ['Bansko', 'Nesebar', 'Sozopol', 'Borovets'], 'GB': ['Fort William', 'Aviemore', 'Portree', 'Inverness', 'Penzance', 'Keswick', 'Lerwick', 'Kirkwall'],
               'IE': ['Galway', 'Killarney', 'Dingle'], 'AU': ['Cairns', 'Byron Bay', 'Alice Springs', 'Yulara', 'Broome', 'Port Douglas', 'Airlie Beach', 'Margaret River', 'Thredbo'],
               'NZ': ['Queenstown', 'Rotorua', 'Wanaka', 'Franz Josef', 'Te Anau', 'Taupo', 'Kaikoura', 'Milford Sound'], 'BR': ['Florianópolis', 'Foz do Iguaçu', 'Armação dos Búzios', 'Paraty', 'Jericoacoara', 'Fernando de Noronha', 'Gramado', 'Porto Seguro'],
               'AR': ['Ushuaia', 'San Carlos de Bariloche', 'El Calafate', 'El Chaltén', 'Puerto Iguazú', 'Puerto Madryn', 'Salta', 'Mendoza'], 'CL': ['San Pedro de Atacama', 'Puerto Natales', 'Valparaíso', 'Hanga Roa'],
               'AE': ['Abu Dhabi', 'Dubai', 'Ras al-Khaimah', 'Fujairah'], 'CN': ['Guilin', 'Yangshuo', 'Lijiang', 'Zhangjiajie', 'Sanya', 'Lhasa', 'Dali'],
               'MV': ['Male', 'Maafushi'], 'ZA': ['Stellenbosch', 'Knysna', 'Hermanus', 'Skukuza'], 'KE': ['Mombasa', 'Malindi', 'Diani Beach'], 'TZ': ['Zanzibar', 'Arusha', 'Moshi', 'Nungwi'],
               'PE': ['Cusco', 'Aguas Calientes', 'Puno', 'Arequipa'], 'MU': ['Grand Baie', 'Flic en Flac'], 'SC': ['Victoria', 'Beau Vallon'], 'LK': ['Kandy', 'Galle', 'Ella', 'Sigiriya', 'Mirissa'],
               'NP': ['Pokhara', 'Lukla', 'Namche Bazaar'], 'OM': ['Muscat', 'Salalah', 'Nizwa'], 'SA': ['AlUla', 'Abha'], 'IN': ['Goa', 'Udaipur', 'Jaipur', 'Agra', 'Varanasi', 'Leh', 'Manali', 'Darjeeling', 'Rishikesh', 'Kochi'],
               'CV': ['Santa Maria', 'Mindelo'], 'GE': ['Gudauri', 'Batumi', 'Kazbegi'], 'UY': ['Punta del Este', 'Colonia del Sacramento']}
NEW = []
for iso, mp in EU.items():      # Europe down to the small towns: every place from 5,000 inhabitants and every second-level seat (provinces, counties, communes)
    NEW += [c for c in cities(iso, min(mp, 5000), ('PPLC', 'PPLA', 'PPLA2')) if iso != 'RU' or c[3] < 60 or c[5] >= 150000 or c[6]]
for iso, mp in WORLD_C.items(): NEW += cities(iso, mp)
for iso, L in WORLD_EXTRA.items():
    for x in extras(L, iso): NEW.append(x)
# Italian names from the GeoNames alternate names (language 'it', preferred name first)
want = {GID[id(x)]: x for x in NEW if id(x) in GID}
try:
    b = None
    for k in range(4):
        try: b = urllib.request.urlopen(urllib.request.Request(GN + 'alternateNamesV2.zip', headers=UA), timeout=900).read(); break
        except Exception as e: log('riprovo nomi', str(e)[:80]); time.sleep(20)
    if b:
        z = zipfile.ZipFile(io.BytesIO(b)); best = {}
        with z.open('alternateNamesV2.txt') as f:
            for l in io.TextIOWrapper(f, encoding='utf-8'):
                a = l.split('\t')
                if len(a) > 4 and a[2] == 'it' and a[1] in want and (a[7].strip() if len(a) > 7 else '') != '1':
                    if a[1] not in best or a[4] == '1': best[a[1]] = a[3]
        for g, n in best.items(): want[g][0] = n
        log('nomi italiani', len(best))
except Exception as e: log('nomi italiani non disponibili', e)
for x in NEW:
    if x[7] in IT: x[0] = IT[x[7]]
CUR = []
for f in ('europa', 'nordamerica', 'caraibi', 'sudestasiatico', 'giapponecorea'): CUR += json.load(open(f'data/{f}.json'))
MANUAL = [["Longyearbyen", "SJ", 78.2232, 15.6267, 10, 2400, 1, "Longyearbyen"], ["Fernando de Noronha", "BR", -3.8547, -32.4247, 45, 3000, 0, "Fernando de Noronha"], ["AlUla", "SA", 26.6085, 37.9232, 660, 5000, 0, "AlUla"]]   # not populated places in GeoNames
QT = {(q[0], q[1], q[2], q[3]): q for q in json.load(open('data/quote.json'))}   # towns whose point or height is wrong in GeoNames (tools/city_elev.py)
W, BY = [], {}
for c in CUR + MANUAL + sorted(NEW, key=lambda c: -c[5]):
    if c[1] == 'IT': continue
    q = QT.get((c[0], c[1], c[2], c[3]))
    if q: c[2:5] = q[4:]
    L = BY.setdefault(c[1], [])
    if any((abs(c[2] - o[2]) < 0.04 and abs(c[3] - o[3]) < 0.04) or (o[7] == c[7] and abs(c[2] - o[2]) < 0.4 and abs(c[3] - o[3]) < 0.4) for o in L): continue
    L.append(c); W.append(c)
EUW = [c for c in W if c[1] in EU]; WW = [c for c in W if c[1] not in EU]
json.dump(EUW, open('data/citta_eu.json', 'w'), ensure_ascii=False, separators=(',', ':')); log('Europa', len(EUW))
json.dump(WW, open('data/mondo.json', 'w'), ensure_ascii=False, separators=(',', ':')); log('Mondo', len(WW))

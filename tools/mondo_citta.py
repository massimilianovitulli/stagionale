"""Cities for the Città search outside Europe, same format as data/europa.json:
[name_it, country ISO2, lat, lon, elevation_m, population, capital (1/0), name_en]
  data/nordamerica.json   United States, Canada, Mexico: cities from 150,000 inhabitants (GeoNames) plus the capitals
  data/sudestasiatico.json Thailand, Malaysia, Indonesia, Laos, Cambodia, Myanmar, Vietnam, Philippines, Singapore, Brunei,
                          Timor-Leste: cities from 100,000 inhabitants plus capitals and the main tourist places (list below)
Source: GeoNames (CC BY 4.0) cities1000 and per-country dumps; elevation from the GeoNames DEM column."""
import json, time, urllib.request, urllib.parse
UA = {'User-Agent': 'SeasonWeatherz/1.0 (github.com/massimilianovitulli/stagionale)', 'Accept': 'application/sparql-results+json'}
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
def cities(iso, minpop):
    out = [row(r) for r in ALL if r[8] == iso and r[6] == 'P' and r[7] != 'PPLX' and r[2] not in ('Brooklyn', 'Queens', 'The Bronx', 'Bronx', 'Manhattan', 'Staten Island') and (int(r[14] or 0) >= minpop or r[7] in ('PPLC', 'PPLA'))]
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

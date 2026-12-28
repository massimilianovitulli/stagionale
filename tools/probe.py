import json, urllib.request
g = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=120).read()
E = 'ALB AND AUT BEL BGR BIH BLR CHE CYP CZE DEU DNK ESP EST FIN FRA GBR GRC HRV HUN IRL ISL ITA LIE LTU LUX LVA MCO MDA MKD MLT MNE NLD NOR POL PRT ROU SMR SRB SVK SVN SWE TUR UKR XKX'.split()
try:
    J = json.loads(g('https://www.geoboundaries.org/api/current/gbOpen/ALL/ALL/')); print(len(J), J[0])
    for c in E:
        print(c, [(j['boundaryType'], j['admUnitCount'], j['boundaryYearRepresented'], (j['boundaryLicense'] or '')[:38], j['boundaryCanonical'][:24], (j['boundarySource'] or '')[:40]) for j in J if j['boundaryISO'] == c and j['boundaryType'] in ('ADM2', 'ADM3', 'ADM4', 'ADM5')])
except Exception as e: print('geoB', e)
for u in ('https://gisco-services.ec.europa.eu/distribution/v2/lau/datasets.json', 'https://gisco-services.ec.europa.eu/distribution/v2/lau/lau-2024-files.json', 'https://gisco-services.ec.europa.eu/distribution/v2/lau/lau-2023-files.json'):
    try: print(u, g(u)[:3000].decode())
    except Exception as e: print(u, e)

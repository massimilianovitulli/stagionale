"""One-off: MeteoHub MOLOCH / WRF / ICON-2I-RUC layout, and DWD ICON-EU / ICON-D2 total precipitation."""
import urllib.request, re, json
def get(u): return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'SeasonWeatherz/1.0'}), timeout=60).read().decode('utf8', 'replace')
B = 'https://meteohub.agenziaitaliameteo.it/nwp/'
for d in ['MOLOCH_AIM/', 'WRF/', 'ICON_2I_RUC/']:
    try:
        t = get(B + d); L = re.findall(r'href="([^"]+)"', t); print('DIR', d, L[:12])
        sub = [x for x in L if x.endswith('/') and x != '../']
        if sub:
            t2 = get(B + d + sub[-1]); L2 = re.findall(r'href="([^"]+)"', t2); print('  ', sub[-1], len(L2), L2[:70])
            s2 = [x for x in L2 if x.endswith('/') and x != '../']
            for v in [x for x in s2 if re.search(r'(?i)prec|rain|snow|tp|apcp', x)][:4] or s2[:1]:
                t3 = get(B + d + sub[-1] + v); print('    ', v, re.findall(r'href="([^"]+)"', t3)[:6], re.findall(r'(\d{6,})\s*$', t3, re.M)[:3])
    except Exception as e: print('ERR', d, str(e)[:120])
try:
    J = json.loads(get('https://meteohub.agenziaitaliameteo.it/api/datasets'))
    for x in J: print('DS', x['id'], '|', x['description'][:170], '| public', x.get('is_public'))
except Exception as e: print('ERR api', e)
for u in ['https://opendata.dwd.de/weather/nwp/icon-eu/grib/00/tot_prec/', 'https://opendata.dwd.de/weather/nwp/icon-d2/grib/00/tot_prec/']:
    try: t = get(u); L = re.findall(r'href="([^"]+)"', t); print('DWD', u, len(L), L[1:4], L[-2:])
    except Exception as e: print('ERR', u, str(e)[:100])

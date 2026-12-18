"""One-off: where ICON-2I-EPS files are; DWD ICON-EU tot_prec; freshness of WRF / MOLOCH."""
import urllib.request, re, json
def get(u): return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'SeasonWeatherz/1.0'}), timeout=60).read().decode('utf8', 'replace')
for u in ['https://meteohub.agenziaitaliameteo.it/nwp/ICON_2I_EPS/', 'https://meteohub.agenziaitaliameteo.it/nwp/ICON-2I_EPS/', 'https://meteohub.agenziaitaliameteo.it/nwp/WRF/', 'https://meteohub.agenziaitaliameteo.it/nwp/MOLOCH_AIM/',
          'https://opendata.dwd.de/weather/nwp/icon-eu/grib/00/tot_prec/', 'https://opendata.dwd.de/weather/nwp/icon-eu-eps/grib/00/tot_prec/']:
    try: t = get(u); L = re.findall(r'href="([^"]+)"', t); print('OK', u, len(L), L[1:5], L[-3:])
    except Exception as e: print('ERR', u, str(e)[:100])
try:
    t = get('https://meteohub.agenziaitaliameteo.it/api/datasets/ICON_2I_EPS'); print('EPSAPI', t[:1500])
except Exception as e: print('ERR epsapi', str(e)[:100])
for u in ['https://meteohub.agenziaitaliameteo.it/api/datasets/ICON_2I_EPS/opendata', 'https://meteohub.agenziaitaliameteo.it/api/opendata/ICON_2I_EPS', 'https://meteohub.agenziaitaliameteo.it/api/datasets/WRF/opendata']:
    try: print('API', u, get(u)[:800])
    except Exception as e: print('ERR', u, str(e)[:100])

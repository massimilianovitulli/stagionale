import urllib.request, re
def g(u, t=60):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Foreclime/1.0'}), timeout=t) as r: return r.read()
    except Exception as e: print('ERR', u[-80:], e); return None
x = (g('https://opendata.dwd.de/weather/nwp/v1/m/icon-eu/p/') or b'').decode()
P = re.findall(r'href="([^"/]+)/"', x); print('PARAMS', len(P), [p for p in P if p.upper() in ('T','FI','T_2M','CLCL','CLCM','CLCH','CLCT','TOT_PREC','SNOW_GSP','SNOW_CON','RELHUM','U','V','HSURF','PMSL','CAPE_ML','VMAX_10M','H_SNOW','WW')])
for p in ('T', 'FI'):
    y = (g(f'https://opendata.dwd.de/weather/nwp/v1/m/icon-eu/p/{p}/') or b'').decode(); print(p, re.findall(r'href="([^"]+)"', y)[:12])
    y2 = (g(f'https://opendata.dwd.de/weather/nwp/v1/m/icon-eu/p/{p}/lv/') or b'').decode(); print(p, 'lv', re.findall(r'href="([^"]+)"', y2)[:20])
y = (g('https://opendata.dwd.de/weather/nwp/v1/m/icon-eu/p/T/lv/PL/') or b'').decode(); print('PL', re.findall(r'href="([^"]+)"', y)[:20])
y = (g('https://opendata.dwd.de/weather/nwp/v1/m/icon-eu/p/T/lv/PL/lv/85000/') or b'').decode(); print('850', re.findall(r'href="([^"]+)"', y)[:10])

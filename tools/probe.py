"""One-off: NSIDC sea ice index paths."""
import urllib.request, re
def get(u): return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'SeasonWeatherz/1.0'}), timeout=60).read()
B = 'https://noaadata.apps.nsidc.org/NOAA/G02135/'
for p in ('', 'north/', 'north/daily/', 'north/daily/data/', 'north/daily/geotiff/', 'south/daily/data/'):
    try: t = get(B + p).decode('utf8', 'replace'); print(p, re.findall(r'href="([^"?]+)"', t)[:40])
    except Exception as e: print(p, 'ERR', e)
try:
    t = get(B + 'north/daily/geotiff/').decode(); ys = re.findall(r'href="(\d{4}/)"', t); y = ys[-1]
    t = get(B + 'north/daily/geotiff/' + y).decode(); ms = re.findall(r'href="([^"?]+/)"', t); print(y, ms[-3:])
    t = get(B + 'north/daily/geotiff/' + y + ms[-1]).decode(); print(re.findall(r'href="([^"?]+)"', t)[-8:])
except Exception as e: print('geotiff ERR', e)
for f in ('north/daily/data/N_seaice_extent_daily_v4.0.csv', 'north/daily/data/N_seaice_extent_daily_v3.0.csv'):
    try: t = get(B + f).decode(); L = t.splitlines(); print(f, len(L), L[:3], L[-3:])
    except Exception as e: print(f, 'ERR', e)

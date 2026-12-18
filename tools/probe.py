"""One-off: NOAA IMS snow cover files (NSIDC G02156)."""
import urllib.request, re
def get(u): return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'SeasonWeatherz/1.0'}), timeout=60).read()
for u in ['https://noaadata.apps.nsidc.org/NOAA/G02156/GIS/1km/2026/', 'https://noaadata.apps.nsidc.org/NOAA/G02156/GIS/4km/2026/', 'https://noaadata.apps.nsidc.org/NOAA/G02156/']:
    try: t = get(u).decode('utf8', 'replace'); L = re.findall(r'href="([^"]+)"', t); print('OK', u, len(L), L[-6:])
    except Exception as e: print('ERR', u, str(e)[:120])

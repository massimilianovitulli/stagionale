"""One-off: ItaliaMeteo MeteoHub open data, ICON-2I layout."""
import urllib.request, re, json
def get(u, n=None):
    r = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'SeasonWeatherz/1.0'}), timeout=60)
    return r.read() if n is None else r.read(n)
for u in ['https://meteohub.agenziaitaliameteo.it/nwp/', 'https://meteohub.agenziaitaliameteo.it/nwp/ICON-2I_SURFACE_PRESSURE_LEVELS/',
          'https://meteohub.agenziaitaliameteo.it/nwp/ICON-2I_all2km/', 'https://meteohub.agenziaitaliameteo.it/api/datasets']:
    try: t = get(u).decode('utf8', 'replace'); L = re.findall(r'href="([^"]+)"', t); print('OK', u, len(t), L[:40] if L else t[:600])
    except Exception as e: print('ERR', u, str(e)[:150])

"""One-off: variables in an ICON-2I run folder."""
import urllib.request, re
def get(u): return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'SeasonWeatherz/1.0'}), timeout=60).read().decode('utf8', 'replace')
B = 'https://meteohub.agenziaitaliameteo.it/nwp/ICON-2I_SURFACE_PRESSURE_LEVELS/'
runs = sorted(re.findall(r'href="(\d{10})/"', get(B))); r = runs[-1]
print('VARS', r, ' '.join(x.strip('/') for x in re.findall(r'href="([^"]+/)"', get(B + r + '/')) if x != '../'))
t = get(B + r + '/CLCL/'); print('CLCL', re.findall(r'href="([^"]+)"', t)[:3], re.findall(r'(\d+[KMG])\s*$', t, re.M)[:3])

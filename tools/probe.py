"""One-off: ICON-2I run folder and parameter index."""
import urllib.request, re
B = 'https://meteohub.agenziaitaliameteo.it/nwp/ICON-2I_SURFACE_PRESSURE_LEVELS/'
def get(u): return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'SeasonWeatherz/1.0'}), timeout=60).read().decode('utf8', 'replace')
ix = get(B + 'ICON_2I_shortname_parameter_index.txt'); print('INDEX', '\n'.join(l for l in ix.split('\n') if re.search(r'(?i)tot_prec|snow|rain|h_snow|t_2m|grau|w_snow|prec', l))[:2500])
t = get(B); runs = re.findall(r'href="(\d{10})/"', t); r = runs[-1]; print('RUN', r)
t = get(B + r + '/'); L = re.findall(r'href="([^"]+)"', t); print('IN RUN', len(L), L[:60])
sub = [x for x in L if x.endswith('/') and x != '../']
if sub:
    t2 = get(B + r + '/' + sub[0]); L2 = re.findall(r'href="([^"]+)"', t2); print('SUB', sub[0], len(L2), L2[:40])
    for m in re.finditer(r'href="([^"]+)"[^\n]*?(\d+[KMG]?)\s*$', t2, re.M): pass
    print(t2[:1500])

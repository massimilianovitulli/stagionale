"""One-off: Campania REST, Umbria data server, Friuli VG pages."""
import urllib.request, re, json
UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36'
def get(u, data=None, hdr=None):
    h = {'User-Agent': UA}; h.update(hdr or {})
    try:
        with urllib.request.urlopen(urllib.request.Request(u, data=data, headers=h), timeout=40) as r: b = r.read(); print('OK', len(b), u[:150]); return b.decode('utf8', 'replace')
    except Exception as e: print('ERR', str(e)[:80], u[:150]); return ''
C = 'https://centrofunzionale.regione.campania.it/CentroFunzionalePortaleRest/rest/'
for p in ('utils/getAllTermometri', 'utils/getAllStazioni', 'recuperodati/temporeale/', 'recuperodati/temporeale/TERMOMETRO', 'utils/getAllVentoRaffica'):
    t = get(C + p); print('   CAM', t[:500].replace('\n', ' '))
U = 'https://cfumbria.regione.umbria.it/o/allerta-frontend-js/js/'
for js in ('am.map-data-server-new.js?v=0.73g', 'am.map-data-scenario-temperature.js?v=1.1', 'am.map-data-scenario-sensore.js?v=2.09'):
    t = get(U + js)
    for m in sorted(set(re.findall(r'["\'`]([^"\'`\s]{3,}(?:/o/|/api|\.json|realtime|sensor|termo|stazion|Url|URL)[^"\'`\s]*)["\'`]', t)))[:30]: print('   UMB', js[:25], m)
    for m in re.findall(r'.{0,80}(?:url\s*[:=]|\$\.(?:get|ajax|getJSON)|fetch\().{0,140}', t)[:12]: print('   UMBc', js[:25], re.sub(r'\s+', ' ', m))
t = get('https://www.meteo.fvg.it/index.php')
for m in sorted(set(re.findall(r'(?:href|src)=["\']([^"\']*(?:osserv|stazion|dati|json|xml|termo|temp)[^"\']*)["\']', t, re.I)))[:40]: print('   FVG', m)

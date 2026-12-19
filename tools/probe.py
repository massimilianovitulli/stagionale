"""One-off: API URLs inside the Umbria and Campania web apps."""
import urllib.request, re
UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36'
def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA}), timeout=40) as r: b = r.read(); print('OK', len(b), u[:150]); return b.decode('utf8', 'replace')
    except Exception as e: print('ERR', str(e)[:80], u[:150]); return ''
U = 'https://cfumbria.regione.umbria.it'
for js in ('/o/allerta-frontend-js/js/am.data-map.js?v=0.93', '/o/allerta-frontend-js/js/am.map-data-render.js', '/o/allerta-frontend-js/js/am.map-config-new.js?v=1.7'):
    t = get(U + js)
    for m in sorted(set(re.findall(r'["\'`]([^"\'`\s]*(?:/o/|api|\.json|getJSON|realtime|sensor|termo|stazion)[^"\'`\s]*)["\'`]', t, re.I)))[:40]: print('   UMB', js[25:45], m)
t = get(U + '/dati-in-tempo-reale')
for m in sorted(set(re.findall(r'["\']([^"\'\s]*(?:/o/|api|\.json|realtime|sensor|termo|stazion)[^"\'\s]*)["\']', t, re.I)))[:40]: print('   UMBPAGE', m)
C = 'https://centrofunzionale.regione.campania.it/'
t = get(C + 'main.9f31e015e9f49c16.js')
for m in sorted(set(re.findall(r'["\'`](https?://[^"\'`\s]+|/[A-Za-z0-9_./-]*(?:api|rest|sensor|dati|json|stazion)[^"\'`\s]*)["\'`]', t, re.I)))[:60]: print('   CAM', m)
for m in re.findall(r'.{0,60}(?:apiUrl|baseUrl|API_URL|environment).{0,120}', t)[:10]: print('   CAMenv', m)

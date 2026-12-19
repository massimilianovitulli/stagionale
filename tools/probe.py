"""One-off: values endpoints for Umbria (allerta platform) and Campania; FVG landing."""
import urllib.request, re, json, datetime as dt
UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36'
def get(u, data=None, hdr=None):
    h = {'User-Agent': UA}; h.update(hdr or {})
    try:
        with urllib.request.urlopen(urllib.request.Request(u, data=data, headers=h), timeout=40) as r: b = r.read(); print('OK', len(b), u[:170]); return b.decode('utf8', 'replace')
    except Exception as e: print('ERR', str(e)[:80], u[:170]); return ''
U = 'https://cfumbria.regione.umbria.it'
for q in ('/o/api/allerta/get-sensor-values-no-time?variabile=254,0,0/103,2000,-,-/B12101', '/o/api/allerta/get-sensor-values?variabile=254,0,0/103,2000,-,-/B12101', '/api/allerta/get-sensor-values-no-time?variabile=254,0,0/103,2000,-,-/B12101'):
    t = get(U + q); print('   UMB', t[:600])
t = get(U + '/o/allerta-frontend-js/js/am.map-data-server-new.js?v=0.73g'); i = t.find('get-sensor-values'); print('   UMBsrc', re.sub(r'\s+', ' ', t[max(0, i - 900):i + 600]))
m = get('https://centrofunzionale.regione.campania.it/main.9f31e015e9f49c16.js')
for k in ('temporeale/', 'getSensoreByIdAndTipo/', 'sensoriByFilters', 'valoriSensoriList'):
    for x in [x.start() for x in re.finditer(re.escape(k), m)][:3]: print('   CAMsrc', k, re.sub(r'\s+', ' ', m[max(0, x - 250):x + 250]))
x = get('https://www.meteo.fvg.it/index.php'); print('   FVG', x[:819])

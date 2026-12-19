"""One-off: ajax endpoints in Abruzzo Allarmeteo scripts."""
import urllib.request, re, ssl
UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36'
def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA}), timeout=40) as r:
            b = r.read(); print('OK', r.status, len(b), u[:140]); return b.decode('utf8', 'replace')
    except Exception as e: print('ERR', str(e)[:80], u[:140]); return ''
B = 'https://allarmeteo.regione.abruzzo.it/'
for js in ('js/map.js', 'js/scripts.js', 'js/controls/controlFunctions.js', 'js/utils/myUtils.js'):
    t = get(B + js)
    for m in re.findall(r'.{0,80}(?:url\s*:|\$\.(?:get|post|ajax|getJSON)\(|fetch\(|\.php|\.json|\.kml|\.kmz).{0,160}', t)[:25]: print('   ', js, re.sub(r'\s+', ' ', m))
h = get(B)
for m in re.findall(r'.{0,100}(?:\.php|\.json|\.kml|\.kmz|ajax|getJSON).{0,140}', h)[:30]: print('   HOME', re.sub(r'\s+', ' ', m))

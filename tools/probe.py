"""One-off: Piemonte ArcGIS real-time temperature; FVG via turismofvg."""
import urllib.request, re, json
UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36'
def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA}), timeout=60) as r: b = r.read(); print('OK', len(b), u[:170]); return b.decode('utf8', 'replace')
    except Exception as e: print('ERR', str(e)[:80], u[:170]); return ''
for base in ('https://webgis.arpa.piemonte.it/ags/rest/services/meteorologia_clima/TR_Temperatura/MapServer', 'https://webgis.arpa.piemonte.it/server/rest/services/meteorologia_clima/TR_Temperatura/MapServer'):
    t = get(base + '?f=json'); print('   PIE', t[:400])
    t = get(base + '/0/query?where=1%3D1&outFields=*&returnGeometry=true&outSR=4326&f=json'); print('   PIEq', t[:1200])
t = get('https://webgis.arpa.piemonte.it/ags/rest/services/meteorologia_clima?f=json'); print('   PIEsvc', t[:1500])
t = get('https://www.turismofvg.it/info-utili/meteo'); i = t.find('dati OSMER'); print('   FVG', re.sub(r'\s+', ' ', t[max(0, i - 1500):i + 300]))
for m in sorted(set(re.findall(r'["\']([^"\']*(?:osmer|meteo\.fvg|api|json)[^"\']*)["\']', t, re.I)))[:30]: print('   FVGl', m)

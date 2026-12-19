"""One-off: look inside candidate regional real-time station pages."""
import urllib.request, re, ssl
CTX = ssl.create_default_context(); CTX.check_hostname = False; CTX.verify_mode = ssl.CERT_NONE
def get(u, ua='Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36', insecure=False):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': ua}), timeout=40, context=CTX if insecure else None) as r:
            b = r.read(); print('OK', r.status, len(b), u[:120]); return b.decode('utf8', 'replace')
    except Exception as e: print('ERR', str(e)[:90], u[:120]); return ''
t = get('https://www.cfr.toscana.it/monitoraggio/stazioni.php?type=termo')
for m in re.finditer(r'(VALUES|Values|var\s+\w+\s*=|\.push\(|new Array)', t): print('  TOS', t[max(0, m.start() - 80):m.start() + 220].replace('\n', ' ')); break
print('  TOS sample', re.sub(r'\s+', ' ', t[20000:21500]))
for u in ['https://omirl.regione.liguria.it/Omirl/rest/stations/sensorvalues/Pluvio', 'https://omirl.regione.liguria.it/Omirl/rest/stations/Termo', 'https://omirl.regione.liguria.it/Omirl/rest/stations/temperatura', 'https://omirl.regione.liguria.it/Omirl/rest/maps/sensors/Termo']:
    x = get(u); print('  LIG', x[:300])
x = get('https://utility.arpa.piemonte.it/meteoidro/'); print('  PIE', x[:600])
for u in ['https://www.arpa.piemonte.it/rischi_naturali/snippets_arpa_graphs/dati_stazioni/', 'https://utility.arpa.piemonte.it/meteoidro/stazione_meteorologica/', 'https://aria.ambiente.piemonte.it/']:
    x = get(u); print('  PIE2', x[:300].replace('\n', ' '))
for u in ['https://meteo.arpa.veneto.it/meteo/dati_meteo/xml/', 'https://www.arpa.veneto.it/dati-ambientali/open-data/clima/meteo', 'https://www.arpa.veneto.it/bollettini/meteo/h24/img07/']:
    x = get(u); print('  VEN', x[:300].replace('\n', ' '))
x = get('https://presidi2.regione.vda.it/'); print('  VDA', re.sub(r'\s+', ' ', x[:800]))
x = get('https://allarmeteo.regione.abruzzo.it/'); i = x.find('emperatur'); print('  ABR', re.sub(r'\s+', ' ', x[max(0, i - 300):i + 500]))
x = get('https://www.meteo.fvg.it/'); print('  FVG', x[:315])
x = get('https://www.meteo.fvg.it/osservazioni.php'); print('  FVG2', re.sub(r'\s+', ' ', x[:500]))
x = get('https://www.sias.regione.sicilia.it/', insecure=True); print('  SIC', re.sub(r'\s+', ' ', x[:300]))
x = get('https://centrofunzionale.regione.basilicata.it/'); i = x.find('emperat'); print('  BAS', re.sub(r'\s+', ' ', x[max(0, i - 200):i + 300]))
x = get('https://www.arpacal.it/'); i = x.find('emperat'); print('  CAL', re.sub(r'\s+', ' ', x[max(0, i - 200):i + 300]))
for u in ['https://dati.toscana.it/api/3/action/package_search?q=stazioni+meteo&rows=5', 'https://www.dati.gov.it/opendata/api/3/action/package_search?q=temperatura+stazioni+tempo+reale&rows=10']:
    x = get(u); print('  CKAN', re.findall(r'"title": ?"([^"]+)"', x)[:12])

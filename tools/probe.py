"""One-off: Toscana SIR station registry and CFR page with our user agent."""
import urllib.request, re
def get(u, ua):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': ua}), timeout=60) as r: b = r.read(); print('OK', len(b), u[:100]); return b.decode('utf8', 'replace')
    except Exception as e: print('ERR', e, u[:100]); return ''
t = get('https://www.cfr.toscana.it/monitoraggio/stazioni.php?type=termo', 'SeasonWeatherz/1.0 (github.com/massimilianovitulli/stagionale)'); print('  righe', len(re.findall(r'new Array\(', t)), t[:200])
x = get('http://www.sir.toscana.it/archivio/dati.php?D=json_stations', 'Mozilla/5.0'); print('  SIR', x[:1500])
x = get('https://www.sir.toscana.it/archivio/dati.php?D=json_stations', 'Mozilla/5.0'); print('  SIRs', x[:300])

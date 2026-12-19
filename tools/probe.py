"""One-off: Valle d'Aosta Centro Funzionale real-time temperature PDFs."""
import urllib.request, subprocess, re
UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36'
def get(u, ua=UA):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': ua}), timeout=60) as r: b = r.read(); print('OK', len(b), u); return b
    except Exception as e: print('ERR', e, u); return b''
for z in 'ABCD':
    b = get(f'https://cf.regione.vda.it/allegati/bollettini/dettaglio/temperature_Zona_{z}.pdf')
    if b:
        open('/tmp/t.pdf', 'wb').write(b); t = subprocess.run(['pdftotext', '-layout', '/tmp/t.pdf', '-'], capture_output=True, text=True).stdout
        print('   pagine', t.count('DETTAGLIO DATI'), re.sub(r'[ \t]+', ' ', t[:1500]))
get('https://cf.regione.vda.it/allegati/bollettini/dettaglio/temperature_Zona_A.pdf', 'SeasonWeatherz/1.0 (github.com/massimilianovitulli/stagionale)')
t = get('https://cf.regione.vda.it/portale_dati.php').decode('utf8', 'replace'); print(re.findall(r'(?:src|href|url)\s*[=:]\s*["\']([^"\']+)', t)[:60])

"""One-off: find the data services behind Valle d'Aosta and Abruzzo station maps."""
import urllib.request, re, ssl
CTX = ssl.create_default_context(); CTX.check_hostname = False; CTX.verify_mode = ssl.CERT_NONE
UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36'
def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA}), timeout=40, context=CTX) as r:
            b = r.read(); print('OK', r.status, len(b), u[:140]); return b.decode('utf8', 'replace')
    except Exception as e: print('ERR', str(e)[:80], u[:140]); return ''
def scan(u, depth=1):
    t = get(u)
    links = set(re.findall(r'(?:src|href)=["\']([^"\']+)["\']', t)) | set(re.findall(r'["\'](https?://[^"\']+|/[A-Za-z0-9_./-]*(?:api|json|rest|dati|stazion|sensor|meteo|termo|ajax|service)[^"\']*)["\']', t, re.I))
    hits = [l for l in links if re.search(r'api|json|rest|dati|stazion|sensor|termo|ajax|service|\.js', l, re.I)]
    print('   link utili', sorted(hits)[:60])
    return t, hits
for base in ['https://cf.regione.vda.it/', 'https://presidi2.regione.vda.it/', 'https://presidi2.regione.vda.it/str_dativ', 'https://www.regione.vda.it/territorio/centrofunzionale/', 'https://cf.regione.vda.it/stazioni.php', 'https://cf.regione.vda.it/dati_stazioni.php']:
    scan(base)
for base in ['https://allarmeteo.regione.abruzzo.it/', 'https://allarmeteo.regione.abruzzo.it/stazioni', 'https://allarmeteo.regione.abruzzo.it/dati-in-tempo-reale', 'https://allarmeteo.regione.abruzzo.it/temperature', 'https://centrofunzionale.regione.abruzzo.it/']:
    t, h = scan(base)
for t in re.findall(r'.{0,120}(?:temperatur|termometr).{0,200}', get('https://allarmeteo.regione.abruzzo.it/'), re.I)[:8]: print('   ABR ctx', re.sub(r'\s+', ' ', t))

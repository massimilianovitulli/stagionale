"""One-off: data endpoints of Marche, Umbria, Campania, Sardegna, Sicilia real-time stations."""
import urllib.request, re, ssl, json
CTX = ssl.create_default_context(); CTX.check_hostname = False; CTX.verify_mode = ssl.CERT_NONE
try: CTX.set_ciphers('DEFAULT:@SECLEVEL=0')
except Exception: pass
UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36'
def get(u, data=None):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, data=data, headers={'User-Agent': UA}), timeout=40, context=CTX) as r:
            b = r.read(); print('OK', r.status, len(b), u[:150]); return b.decode('utf8', 'replace')
    except Exception as e: print('ERR', str(e)[:80], u[:150]); return ''
def links(t, pat=r'api|json|rest|dati|stazion|sensor|termo|ajax|service|realtime|tempo|\.js|\.php|\.aspx'):
    L = set(re.findall(r'(?:src|href|url|action)\s*[=:]\s*["\']([^"\']+)["\']', t, re.I)) | set(re.findall(r'["\']((?:https?:)?/[^"\'\s]*(?:api|json|rest|dati|sensor|termo|realtime|ajax)[^"\'\s]*)["\']', t, re.I))
    return sorted(l for l in L if re.search(pat, l, re.I))[:50]
for u in ['https://app.protezionecivile.marche.it/sol/', 'https://app.protezionecivile.marche.it/sol/indexjs.sol?lang=it', 'https://www.protezionecivile.marche.it/', 'https://meteo.regione.marche.it/', 'https://meteo.regione.marche.it/stazioni']:
    t = get(u); print('   MAR', links(t))
for u in ['https://cfumbria.regione.umbria.it/', 'https://cfumbria.regione.umbria.it/dati-in-tempo-reale', 'https://odn.regione.umbria.it/api/3/action/package_search?q=tempo+reale&rows=20']:
    t = get(u); print('   UMB', links(t) if 'api/3' not in u else re.findall(r'"name": ?"([^"]+)"', t)[:30])
for u in ['https://centrofunzionale.regione.campania.it/', 'https://centrofunzionale.regione.campania.it/#/pages/sensori/elenco', 'https://centrofunzionale.regione.campania.it/assets/data/sensori.json']:
    t = get(u); print('   CAM', links(t))
for u in ['https://www.sardegnaambiente.it/arpas/', 'https://sira.sardegnaambiente.it/', 'https://portal.sardegnasira.it/', 'https://www.sardegnaambiente.it/index.php?xsl=612&s=21&v=9&c=93749&na=1&n=10&tb=4401', 'https://www.sar.sardegna.it/']:
    t = get(u); print('   SAR', links(t))
for u in ['https://www.sias.regione.sicilia.it/', 'http://www.sias.regione.sicilia.it/', 'https://www.sias.regione.sicilia.it/frameset_dati.htm', 'http://www.sias.regione.sicilia.it/frameset_dati.htm']:
    t = get(u); print('   SIC', links(t))

import urllib.request, re, html
def g(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Foreclime/1.0'}), timeout=60) as r: return r.read()
    except Exception as e: print('ERR', u[:100], e); return None
t = (g('https://alerts.kde.org/sources/status') or b'').decode('utf-8', 'replace')
rows = re.findall(r'<tr.*?</tr>', t, re.S)
for r in rows:
    txt = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', r))).strip()
    if re.search(r'South Africa|Saudi|Kenya|Iraq|Australia|Brazil|Korea|India|Mexico|Chile|Argentin|Japan|China|Iran|Nigeria|Tanzania|New Zealand|Colombia|Peru|Philipp|Indonesia', txt):
        urls = re.findall(r'href="([^"]+)"', r)
        print('ROW', txt[:160], urls[:3])
x = g('https://ssl.smn.gob.ar/CAP/AR.php') or b''
its = re.findall(rb'<item>(.*?)</item>', x, re.S); print('SMN items', len(its))
for it in its[:2]:
    lk = re.findall(rb'<link>([^<]+)</link>', it); print(' ', lk[:1])
    if lk:
        c = g(lk[0].decode().strip()) or b''
        print('   CAP', len(c), 'poly' if b'polygon>' in c else '-', 'geocode' if b'geocode>' in c else '-', re.findall(rb'severity>([^<]+)', c)[:1], re.findall(rb'event>([^<]+)', c)[:1], re.findall(rb'expires>([^<]+)', c)[:1], re.findall(rb'areaDesc>([^<]+)', c)[:2], re.findall(rb'valueName>([^<]+)', c)[:3])

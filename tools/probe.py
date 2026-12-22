import urllib.request, re
def g(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Foreclime/1.0'}), timeout=60) as r: return r.read()
    except Exception as e: print('ERR', u[:100], e); return None
for sid, url in (('au', 'https://severeweather.wmo.int/v2/cap-alerts/au-bom-en/rss.xml'), ('nz', 'https://alerts.metservice.com/cap/rss'), ('ke', 'https://meteo.go.ke/api/cap/rss.xml'), ('za', 'https://caps.weathersa.co.za/Home/RssFeed')):
    x = g(url) or b''; print('FEED', sid, len(x), x[:400].replace(b'\n', b' '))
    its = re.findall(rb'<(?:item|entry)[ >].*?</(?:item|entry)>', x, re.S); print('  items', len(its), its[:1][0][:400] if its else '')
    lk = re.findall(rb'<link[^>]*href="([^"]+)"', its[0]) + re.findall(rb'<link>\s*([^<\s]+)', its[0]) if its else []
    if lk:
        u = lk[0].decode().replace('&amp;', '&').replace('http://www.weathersa', 'https://www.weathersa'); c = g(u) or b''
        print('  CAP', u, len(c), b'polygon>' in c, b'geocode>' in c, re.findall(rb'severity>([^<]+)', c)[:1], re.findall(rb'expires>([^<]+)', c)[:1], re.findall(rb'valueName>([^<]+)', c)[:4], c[:200] if len(c) < 400 else b'')

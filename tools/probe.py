import urllib.request, re, html
def g(u, t=60):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Foreclime/1.0'}), timeout=t) as r: return r.read()
    except Exception as e: print('ERR', u[:90], e); return None
t = html.unescape(g('https://alerts.kde.org/sources/status').decode('utf-8', 'replace'))
for r in re.findall(r'<tr.*?</tr>', t, re.S):
    w = re.sub(r'<[^>]+>', ' ', r).split()
    if w and (w[0].startswith('au-') or w[0].startswith('nz-') or 'fire' in r.lower()):
        urls = [u for u in re.findall(r'https?://[^\s"<>\']+', r) if '/images/' not in u]
        u = urls[0] if urls else ''
        x = g(u) if u else None
        its = re.findall(rb'<(?:item|entry)[ >].*?</(?:item|entry)>', x or b'', re.S)
        c = b''
        if its:
            lk = re.findall(rb'<link[^>]*href="([^"]+)"', its[0]) or re.findall(rb'<link>\s*([^<\s]+)', its[0])
            if lk: c = g(lk[0].decode().replace('&amp;', '&')) or b''
        print('FEED', w[0], u, len(its), 'poly' if b'polygon>' in c else '-', 'circle' if b'circle>' in c else '-', re.findall(rb'event>([^<]+)', c)[:1], re.findall(rb'severity>([^<]+)', c)[:1])

import json, urllib.request, re
def g(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Foreclime/1.0'}), timeout=60) as r: return r.read()
    except Exception as e: print('ERR', u[:100], e); return None
for sid in ('ng-nimet-en', 'ir-irimo-fa', 'tz-tma-en', 'ke-kmd-en', 'in-imd-en', 'eg-ema-ar'):
    x = g(f'https://cap-sources.s3.amazonaws.com/{sid}/rss.xml') or b''
    its = re.findall(rb'<item>(.*?)</item>', x, re.S); print('FEED', sid, len(its))
    for it in its[:2]:
        lk = re.findall(rb'<link>([^<]+)</link>', it); print('  item', lk[:1], re.findall(rb'<pubDate>([^<]+)', it)[:1])
        if lk:
            c = g(lk[0].decode().strip()) or b''
            print('   CAP', len(c), 'poly' if b'polygon>' in c else '-', 'geocode' if b'geocode>' in c else '-', re.findall(rb'severity>([^<]+)', c)[:1], re.findall(rb'event>([^<]+)', c)[:1], re.findall(rb'expires>([^<]+)', c)[:1], re.findall(rb'areaDesc>([^<]+)', c)[:2])
for u in ('https://ssl.smn.gob.ar/CAP/AR.php', 'https://ssl.smn.gob.ar/feeds/CAP/avisos.xml', 'https://www.smn.gob.ar/alertas', 'https://alerts.kde.org/sources/status', 'https://ncm.gov.sa/Ar/alert/Pages/feedalerts.aspx', 'https://www.weathersa.co.za/home/warnings'):
    x = g(u); print('URL', u, len(x or b''), (x or b'')[:200])

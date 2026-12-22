import re, urllib.request
def g(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Foreclime/1.0'}), timeout=90) as r: return r.read()
    except Exception as e: print('ERR', u, e); return None
h = (g('https://www.data.jma.go.jp/developer/gis.html') or b'').decode('utf-8', 'replace')
for m in re.findall(r'href="([^"]+\.zip)"', h): print('ZIP', m)
print('TXT', re.sub(r'<[^>]+>', ' ', h)[:1500].replace('\n', ' '))

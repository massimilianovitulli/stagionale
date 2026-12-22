import urllib.request, re, html, json, subprocess
from concurrent.futures import ThreadPoolExecutor
def g(u, t=40):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Foreclime/1.0'}), timeout=t) as r: return r.read()
    except Exception as e: return None
t = html.unescape((g('https://alerts.kde.org/sources/status') or b'').decode('utf-8', 'replace'))
rows = []
for r in re.findall(r'<tr.*?</tr>', t, re.S):
    txt = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', r)).strip()
    m = re.match(r'(\S+) (.+?) ([a-z]{2}) (True|False) Feed operating (.+?) (\d+\.\d+s)', txt)
    urls = [u for u in re.findall(r'https?://[^\s"<>\']+', r) if '/images/' not in u]
    if m: rows.append((m.group(1), m.group(2)[:60], m.group(3), m.group(5), urls[:1]))
print('KDE', len(rows))
def chk(row):
    sid, name, cc, last, urls = row
    if not urls or '2026' not in last: return (row, 'vecchio', '')
    x = g(urls[0]) or b''
    its = re.findall(rb'<(?:item|entry)[ >].*?</(?:item|entry)>', x, re.S)
    if not its: return (row, 'vuoto', len(x))
    lk = re.findall(rb'<link[^>]*href="([^"]+)"', its[0]) or re.findall(rb'<link>\s*([^<\s]+)', its[0])
    c = g(lk[0].decode().replace('&amp;', '&')) if lk else b''
    c = c or b''
    return (row, 'ok', f"items={len(its)} poly={b'polygon>' in c} geocode={b'geocode>' in c} vn={re.findall(rb'valueName>([^<]+)', c)[:2]}")
with ThreadPoolExecutor(16) as ex:
    for row, st, info in ex.map(chk, rows): print('SRC', row[2], row[0], '|', row[1], '|', row[3], '|', st, info, row[4][:1])
# BoM: area codes in recent CAPs and the spatial data folder
x = g('https://severeweather.wmo.int/v2/cap-alerts/au-bom-en/rss.xml') or b''
lk = re.findall(rb'<link>([^<]+\.xml)</link>', x)[:60]; codes = {}
for u in lk:
    c = g(u.decode()) or b''
    for v in re.findall(rb'<valueName>AMOC-AreaCode</valueName>\s*<value>([^<]+)</value>', c): codes[v.decode()[:6]] = codes.get(v.decode()[:6], 0) + 1
print('BOMCODES', codes)
r = subprocess.run(['curl', '-s', '-m', '60', 'ftp://ftp.bom.gov.au/anon/home/adfd/spatial/'], capture_output=True); print('FTP', r.returncode, r.stdout[:3000].decode('latin-1'))

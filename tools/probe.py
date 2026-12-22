import urllib.request, re, html
def g(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Foreclime/1.0'}), timeout=60) as r: return r.read()
    except Exception as e: print('ERR', u[:100], e); return None
t = html.unescape((g('https://alerts.kde.org/sources/status') or b'').decode('utf-8', 'replace'))
rows = re.findall(r'<tr.*?</tr>', t, re.S)
W = ('za-saws-en', 'sa-ncm-en', 'au-bom-en', 'br-inmet-pt', 'kr-kma-weather-en', 'ke-kmd-en', 'cl-meteo-es', 'id-bmkg-en', 'nz-nms-en', 'cn-cma-xx', 'iq-imos-en', 'ir-irimo-fa', 'tz-tma-en', 'ng-nimet-en', 'ar-smn-es', 'co-ungrd-es', 'ph-pagasa-en', 'hk-hko-xx')
for r in rows:
    sid = next((w for w in W if w in r), None)
    if not sid: continue
    print('ROW', sid, sorted(set(re.findall(r'https?://[^\s"<>\']+', r)))[:4])

import json, urllib.request, re
def g(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Foreclime/1.0'}), timeout=60) as r: return r.read()
    except Exception as e: print('ERR', u[:100], e); return None
S = json.loads(g('https://severeweather.wmo.int/json/sources.json') or b'{}')
L = S.get('sources', S if isinstance(S, list) else [])
ids = [x['source']['sourceId'] for x in L if 'source' in x]
print('SRC', len(ids))
for pre in ('ar-', 'za-', 'ke-', 'ng-', 'ir-', 'iq-', 'sa-', 'tz-', 'au-', 'br-', 'kr-', 'in-', 'cn-', 'jp-', 'mx-', 'cl-', 'eg-', 'ae-'):
    for sid in [i for i in ids if i.startswith(pre)]:
        x = g(f'https://cap-sources.s3.amazonaws.com/{sid}/rss.xml')
        items = re.findall(rb'<link>([^<]+)</link>', x or b'')[1:]
        dates = re.findall(rb'<pubDate>([^<]+)</pubDate>', x or b'')[:2]
        print('FEED', sid, len(items), dates)
        if items:
            c = g(items[0].decode().strip()) or b''
            print('   CAP', items[0][:120], 'poly' if b'<polygon>' in c else '', 'geocode' if b'<geocode>' in c else '', 'circle' if b'<circle>' in c else '', re.findall(rb'<severity>([^<]+)', c)[:1], re.findall(rb'<event>([^<]+)', c)[:1], re.findall(rb'<expires>([^<]+)', c)[:1])

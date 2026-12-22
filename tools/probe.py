import json, urllib.request, collections
def g(u, h=None):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=h or {'User-Agent': 'Foreclime/1.0'}), timeout=60) as r: return r.read()
    except Exception as e: print('ERR', u[:90], e); return None
S = json.loads(g('https://danepubliczne.imgw.pl/api/data/synop')); ids = [s['id_stacji'] for s in S]; print('IMGW', len(S), ids[:8])
isd = g('https://www.ncei.noaa.gov/pub/data/noaa/isd-history.csv')
if isd:
    L = isd.decode('latin-1').splitlines(); m = {}
    for l in L[1:]:
        p = [x.strip('"') for x in l.split('","')]
        if len(p) > 9 and p[0][:5] in ids and p[0].endswith('0') and p[6]: m[p[0][:5]] = (p[6], p[7], p[9], p[2])
    print('ISD trovate', len(m), 'di', len(ids), list(m.items())[:3])
for st in ('dublin-airport', 'shannon-airport', 'valentia', 'malin-head'):
    x = g(f'https://prodapi.metweb.ie/observations/{st}/today'); print('MET IE', st, (x or b'')[:200])
x = g('https://prodapi.metweb.ie/observations/'); print('MET IE lista', (x or b'')[:300])
for c in ('poland', 'spain', 'denmark'):
    d = json.loads(g(f'https://feeds.meteoalarm.org/api/v1/warnings/feeds-{c}') or b'{}'); W = d.get('warnings', [])
    geo = collections.Counter(); ex = None
    for w in W:
        for inf in (w.get('alert', {}).get('info', []) or [])[:1]:
            for a in inf.get('area', []):
                k = ('poly' if a.get('polygon') else '') + ','.join(sorted({gc.get('valueName') for gc in a.get('geocode', [])})); geo[k] += 1; ex = ex or a
    print('MA', c, len(W), geo.most_common(5), json.dumps(ex)[:300] if ex else '')

import json, urllib.request
for c in ('turkey', 'israel', 'serbia', 'bosnia-herzegovina', 'montenegro', 'republic-of-north-macedonia', 'north-macedonia', 'moldova', 'iceland', 'ukraine', 'albania', 'kosovo', 'morocco'):
    try:
        d = json.loads(urllib.request.urlopen(urllib.request.Request(f'https://feeds.meteoalarm.org/api/v1/warnings/feeds-{c}', headers={'User-Agent': 'Foreclime/1.0'}), timeout=60).read())
        W = d.get('warnings', []); g = set()
        for w in W[:50]:
            for i in w['alert'].get('info', [])[:1]:
                for a in i.get('area', []): g |= {x.get('valueName') for x in a.get('geocode', [])} | ({'poly'} if a.get('polygon') else set())
        print('MA', c, len(W), g)
    except Exception as e: print('MA', c, 'ERR', e)

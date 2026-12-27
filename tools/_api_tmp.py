import json, urllib.request
print('PROBE-SCI')
d=json.loads(urllib.request.urlopen(urllib.request.Request('https://tiles.openskimap.org/geojson/ski_areas.geojson',headers={'User-Agent':'foreclime.com (weather app)'}),timeout=900).read())
for f in d['features']:
    p=f.get('properties') or {}; st=p.get('statistics') or {}; km=0
    for a,q in ((st.get('runs') or {}).get('byActivity') or {}).items():
        if a=='downhill': km+=sum((x or {}).get('lengthInKm') or 0 for x in (q.get('byDifficulty') or {}).values())
    if km>=1 and p.get('name') and (p.get('status') or 'operating')=='operating': print('%s|%s|%.1f'%(p['name'].strip(),st.get('maxElevation') and int(st['maxElevation']),km))

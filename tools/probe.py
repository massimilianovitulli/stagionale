import json, urllib.request
def g(u, h=None):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=h or {'User-Agent': 'Foreclime/1.0'}), timeout=90) as r: return r.read()
    except Exception as e: print('ERR', u[:100], e); return None
for u in ('https://feeds.meteoalarm.org/api/v1/geocodes', 'https://feeds.meteoalarm.org/geocodes.json'):
    x = g(u); print('GC', u, (x or b'')[:200])
isd = g('https://www.ncei.noaa.gov/pub/data/noaa/isd-history.csv')
for l in isd.decode('latin-1').splitlines()[1:]:
    p = [x.strip('"') for x in l.split('","')]
    if len(p) > 10 and p[3] == 'EI' and p[10] >= '20251201' and p[6]: print('ISDIE', p[0], p[2], p[6], p[7], p[9])
for st in ('athenry','ballyhaise','belmullet','cork-airport','dublin-airport','dunsany','finner','gurteen','johnstown-castle','knock-airport','mace-head','malin-head','markree','moore-park','mullingar','newport','oak-park','phoenix-park','roches-point','shannon-airport','sherkin-island','valentia','claremorris','casement','casement-aerodrome','mount-dillon','carlow','clones','birr','kilkenny','rosslare','fermoy','ballinamore'):
    x = g(f'https://prodapi.metweb.ie/observations/{st}/today')
    try: j = json.loads(x); print('IE', st, len(j), j[-1].get('name'), j[-1].get('temperature'), j[-1].get('reportTime'), j[-1].get('date'))
    except Exception as e: print('IE', st, 'no', (x or b'')[:60])

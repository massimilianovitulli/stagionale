import urllib.request, json, collections
W = {('sfc','msl',''),('sfc','2t',''),('sfc','tp',''),('pl','t','850')}
for f in (6, 24, 240, 246, 360):
    u = f'https://data.ecmwf.int/forecasts/20261219/12z/aifs-ens/0p25/enfo/20261219120000-{f}h-enfo-pf.index'
    try:
        L = [json.loads(l) for l in urllib.request.urlopen(u, timeout=30).read().decode().strip().split('\n')]
        P = collections.Counter((x.get('levtype'), x.get('param'), x.get('levelist', '')) for x in L)
        print(f, 'msg', len(L), 'membri', len({x.get('number') for x in L}), 'tipi', {x.get('type') for x in L}, 'voluti', {k: P[k] for k in W}, 'MB', round(sum(x['_length'] for x in L if (x.get('levtype'), x.get('param'), x.get('levelist', '')) in W) / 1e6, 1), 'stepunits', L[0].get('step'))
    except Exception as e: print(f, 'ERR', e)

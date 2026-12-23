import urllib.request, json
H = {'User-Agent': 'Mozilla/5.0 Foreclime probe'}
def g(u, t=60):
    try: return urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=t).read().decode('utf8', 'replace')
    except Exception as e: return 'ERR ' + str(e)
A = 'https://dataset.api.hub.geosphere.at/v1/station/current/tawes-v1-10min'
m = g(A + '/metadata'); print('meta', m[:300])
try:
    d = json.loads(m); print('keys', list(d.keys()))
    print('params', [(p.get('name'), p.get('unit'), p.get('long_name')) for p in d.get('parameters', []) if p.get('name') in ('TL', 'FF', 'FFX', 'FFAM', 'FFX', 'DD', 'RR', 'P', 'RF', 'TLMIN')][:20])
    print('nparams', len(d.get('parameters', [])), [p.get('name') for p in d.get('parameters', [])][:60])
    st = d.get('stations', []); print('stations', len(st), st[:2])
    ids = [str(s['id']) for s in st if s.get('is_active', True)][:5]; print('active', sum(1 for s in st if s.get('is_active', True)))
    print(g(A + '?parameters=TL,FF,FFX&station_ids=' + ','.join(ids))[:1500])
except Exception as e: print('ERR', e)

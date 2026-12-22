import json, urllib.request, collections, time
def g(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Foreclime/1.0'}), timeout=120) as r: return r.read()
    except Exception as e: print('ERR', u[:100], e); return None
for st in ('CO', 'NY', 'CA', 'OK', 'UT'):
    t = time.time(); x = g(f'https://mesonet.agron.iastate.edu/api/1/currents.json?state={st}&minutes=90')
    if not x: continue
    d = json.loads(x).get('data', []); c = collections.Counter(r.get('network') for r in d)
    print('IEM', st, len(d), round(time.time() - t, 1), 's', c.most_common(12)); print('  campi', {k: d[0][k] for k in list(d[0])[:40]} if d else '')

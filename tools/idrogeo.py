"""One-off: ISPRA IdroGEO risk indicators per comune (CC BY 4.0) -> pipeline/static/idrogeo_raw.json"""
import json, sys, time, urllib.request, os
UA = {'User-Agent': 'season-weatherz/1.0 (https://massimilianovitulli.github.io/stagionale/)', 'Accept': 'application/json'}
def get(u, t=60):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t) as r: return json.loads(r.read())
topo = json.load(open(sys.argv[1]))
obj = next(iter(topo['objects'].values()))
codes = sorted({g['properties']['com_istat_code'] for g in obj['geometries']})
print('comuni', len(codes))
out = {}
try:
    allc = get('https://idrogeo.isprambiente.it/api/pir/comuni', 120)
    print('elenco completo:', type(allc).__name__, str(allc)[:600])
except Exception as e: print('elenco completo non disponibile', e)
t0 = time.time(); err = 0
for i, c in enumerate(codes):
    for k in range(3):
        try: out[c] = get(f'https://idrogeo.isprambiente.it/api/pir/comuni/{c}'); break
        except Exception as e:
            if k == 2: err += 1; print('errore', c, e)
            time.sleep(2 * (k + 1))
    if i == 0: print('esempio', c, json.dumps(out.get(c))[:1500])
    if i % 500 == 0: print(i, f'{time.time() - t0:.0f}s', flush=True)
    time.sleep(0.08)
print('scaricati', len(out), 'errori', err)
json.dump(out, open('pipeline/static/idrogeo_raw.json', 'w'), separators=(',', ':'))

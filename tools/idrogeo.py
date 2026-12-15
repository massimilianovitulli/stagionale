"""One-off: ISPRA IdroGEO risk indicators per comune (CC BY 4.0) -> pipeline/static/idrogeo_raw.json"""
import json, sys, time, urllib.request, urllib.error, os
from concurrent.futures import ThreadPoolExecutor
UA = {'User-Agent': 'season-weatherz/1.0 (https://massimilianovitulli.github.io/stagionale/)', 'Accept': 'application/json'}
def get(u, t=60):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t) as r: return json.loads(r.read())
P = 'pipeline/static/idrogeo_raw.json'
out = json.load(open(P)) if os.path.exists(P) else {}
lst = get('https://idrogeo.isprambiente.it/api/pir/comuni', 180)
print('comuni IdroGEO', len(lst), 'già scaricati', len(out))
t0 = time.time(); err = [0]
def one(c):
    for k in range(3):
        try: return c, get(f'https://idrogeo.isprambiente.it/api/pir/comuni/{c["pro_com"]}')
        except urllib.error.HTTPError as e:
            if e.code == 404: break
            time.sleep(2 * (k + 1))
        except Exception: time.sleep(2 * (k + 1))
    err[0] += 1; return c, None
todo = [c for c in lst if str(c['pro_com']) not in out]
with ThreadPoolExecutor(6) as ex:
    for i, (c, d) in enumerate(ex.map(one, todo)):
        if d is not None:
            prov = next((b['name'] for b in c.get('breadcrumb', []) if b.get('t') == 'p'), '')
            keep = {k: v for k, v in d.items() if isinstance(v, (int, float)) and (k.startswith('ar') or k.startswith('pop'))}
            keep['nome'] = c['nome']; keep['prov'] = prov; out[str(c['pro_com'])] = keep
        if i == 0: print('campi', sorted(d.keys()) if d else None)
        if i % 500 == 0: print(i, f'{time.time() - t0:.0f}s', flush=True); json.dump(out, open(P, 'w'), separators=(',', ':'))
        if time.time() - t0 > 6000: print('tempo esaurito: salvo i dati parziali'); break
print('scaricati', len(out), 'errori', err[0])
json.dump(out, open(P, 'w'), separators=(',', ':'))

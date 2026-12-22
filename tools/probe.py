import subprocess, zipfile, glob, json, os, sys
sys.path.insert(0, 'tools')
subprocess.run(['pip', 'download', '--no-deps', '-d', '/tmp/ma', 'meteoalarm'], check=False)
for f in glob.glob('/tmp/ma/*'):
    print('PKG', f)
    if f.endswith('.whl'):
        z = zipfile.ZipFile(f)
        for i in z.infolist(): print('FILE', i.filename, i.file_size)
        for i in z.infolist():
            if 'LICENSE' in i.filename.upper() or i.filename.endswith('METADATA'): print('LIC', z.read(i)[:600])
            if i.filename.endswith(('.json', '.geojson')) and i.file_size > 100000:
                d = json.loads(z.read(i)); fs = d.get('features', d if isinstance(d, list) else [])
                print('GEO', i.filename, type(d).__name__, len(fs), json.dumps(fs[0])[:300] if fs else list(d)[:5])
                ids = [str(f_.get('properties', {})) for f_ in fs]
                for pre in ('PL', 'ES', 'DK'): print('CNT', pre, sum(1 for x in ids if f"'{pre}" in x or f'"{pre}' in x))
import allerte
allerte.MA_C = {k: v for k, v in allerte.MA_C.items() if k in ('poland',)}
import json as J, re
raw = allerte.get('https://feeds.meteoalarm.org/api/v1/warnings/feeds-poland', 120)
W = J.loads(raw)['warnings']; A = allerte.admin1('POL'); print('A1 keys', list(A)[:20])
for w in W[:3]:
    for inf in w['alert']['info']: print('PLINFO', inf.get('language'), inf.get('expires'), [a.get('areaDesc') for a in inf.get('area', [])][:2], [p for p in inf.get('parameter', [])][:2])

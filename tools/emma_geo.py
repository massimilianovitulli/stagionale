"""MeteoAlarm EMMA_ID area outlines -> data/geo/emma.json {code: [rings]} (rings simplified, coordinates rounded to 0.001°).
Source: the geocodes file shipped with the 'meteoalarm' Python library (PyPI, MIT licence), built from the MeteoAlarm geocodes.
Run once (workflow emma_geo.yml): the warnings themselves still come from the MeteoAlarm feeds."""
import subprocess, zipfile, glob, json, os
from shapely.geometry import shape
subprocess.run(['pip', 'download', '--no-deps', '-q', '-d', '/tmp/ma', 'meteoalarm'], check=True)
z = zipfile.ZipFile(glob.glob('/tmp/ma/*.whl')[0])
d = json.loads(z.read('meteoalarm/assets/geocodes.json'))
F = d['features']; print('proprietà', F[0]['properties'])
out = {}
for f in F:
    p = f['properties']; code = p.get('code') or p.get('EMMA_ID') or p.get('id')
    if not code or not f.get('geometry'): continue
    if p.get('type') not in (None, 'EMMA_ID'): continue
    g = shape(f['geometry']).simplify(0.01, preserve_topology=True)
    G = [g] if g.geom_type == 'Polygon' else list(getattr(g, 'geoms', []))
    R = [[[round(x, 3), round(y, 3)] for x, y in q.exterior.coords] for q in G if q.area > 1e-4 or len(G) == 1]
    if R: out[code] = R
dst = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'geo', 'emma.json')
json.dump(out, open(dst, 'w'), separators=(',', ':'))
print('aree', len(out), 'kB', os.path.getsize(dst) // 1024, sorted({k[:2] for k in out}))

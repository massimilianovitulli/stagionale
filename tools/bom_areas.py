"""Australian warning areas of the Bureau of Meteorology (AMOC area codes, e.g. NSW_PW001) -> data/geo/bom_areas.json {code: [rings]}.
Source: BoM spatial data (ftp.bom.gov.au/anon/home/adfd/spatial/), the outlines that the BoM CAP warnings refer to.
Marine areas (_MW, _CW…) are left out: the app warns about land. Run once (workflow bom_areas.yml)."""
import subprocess, re, os, io, json, collections
import shapefile
from shapely.geometry import shape
FTP = 'ftp://ftp.bom.gov.au/anon/home/adfd/spatial/'
def get(n):
    r = subprocess.run(['curl', '-s', '-f', '-m', '300', '--retry', '3', FTP + n], capture_output=True); return r.stdout if r.returncode == 0 else None
ls = (get('') or b'').decode('latin-1')
ids = sorted(set(re.findall(r'(IDM\d{5})\.dbf', ls))); print('file', ids)
CODE = re.compile(r'^([A-Z]{2,3})_([A-Z]{2})\d{3}$'); out = {}; seen = collections.Counter()
for i in ids:
    d = get(i + '.dbf')
    if not d: continue
    try: R = shapefile.Reader(dbf=io.BytesIO(d))
    except Exception as e: print(i, 'dbf illeggibile', e); continue
    recs = R.records(); fld = None
    for k, f in enumerate(R.fields[1:]):
        if recs and sum(1 for r in recs[:50] if CODE.match(str(r[k]))) > len(recs[:50]) // 2: fld = k; break
    if fld is None: print(i, 'nessun codice AMOC', [f[0] for f in R.fields[1:]][:8]); continue
    kinds = collections.Counter(CODE.match(str(r[fld])).group(2) for r in recs if CODE.match(str(r[fld])))
    print(i, R.fields[fld + 1][0], len(recs), dict(kinds))
    if not (set(kinds) - {'MW', 'CW', 'OW', 'HW', 'LW', 'MZ'}): continue
    shp, shx = get(i + '.shp'), get(i + '.shx')
    if not shp: continue
    S = shapefile.Reader(shp=io.BytesIO(shp), shx=io.BytesIO(shx) if shx else None, dbf=io.BytesIO(d))
    for sr in S.iterShapeRecords():
        c = str(sr.record[fld]); m = CODE.match(c)
        if not m or m.group(2) in ('MW', 'CW', 'OW', 'HW', 'LW', 'MZ') or c in out: continue
        try: g = shape(sr.shape.__geo_interface__).simplify(0.01, preserve_topology=True)
        except Exception: continue
        P = [g] if g.geom_type == 'Polygon' else list(getattr(g, 'geoms', []))
        R_ = [[[round(x, 3), round(y, 3)] for x, y in q.exterior.coords] for q in P if q.area > 1e-4 or len(P) == 1]
        if R_: out[c] = R_; seen[m.group(2)] += 1
dst = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'geo', 'bom_areas.json')
json.dump(out, open(dst, 'w'), separators=(',', ':')); print('aree', len(out), dict(seen), 'kB', os.path.getsize(dst) // 1024)

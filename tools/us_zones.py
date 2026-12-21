"""Outlines of the NWS public forecast zones and counties (UGC codes such as CAZ041 and CAC001), for the official US alerts
(tools/allerte.py): most NWS alerts name their areas only by these codes. Source: NWS GIS shapefiles (public domain).
Writes data/geo/us_ugc.json {UGC: [[lon, lat], ...] rings}, simplified to ~1 km. Run once in a while (the zones change rarely)."""
import io, os, re, json, zipfile, subprocess
import shapefile
from shapely.geometry import shape
from shapely.ops import unary_union
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUT = os.path.join(ROOT, 'data', 'geo', 'us_ugc.json')
def cu(u, a='Mozilla/5.0'): return subprocess.run(['curl', '-4', '-s', '-L', '-m', '600', '-A', a, u], capture_output=True).stdout
def latest(page, pre):
    t = cu(page).decode('utf8', 'ignore'); L = re.findall(r'href="([^"]*/' + pre + r'_?\d\d[a-z][a-z]\d\d\.zip)"', t)
    return 'https://www.weather.gov' + L[-1] if L else None
U = {}
for page, pre, key in (('https://www.weather.gov/gis/PublicZones', 'z', lambda r: r['STATE'] + 'Z' + r['ZONE']), ('https://www.weather.gov/gis/Counties', 'c', lambda r: r['STATE'] + 'C' + r['FIPS'][-3:])):
    u = latest(page, pre); print('scarico', u, flush=True)
    z = zipfile.ZipFile(io.BytesIO(cu(u))); n = next(x[:-4] for x in z.namelist() if x.endswith('.shp'))
    sf = shapefile.Reader(shp=io.BytesIO(z.read(n + '.shp')), dbf=io.BytesIO(z.read(n + '.dbf')), shx=io.BytesIO(z.read(n + '.shx')))
    G = {}
    for sr in sf.iterShapeRecords():
        r = sr.record.as_dict()
        try: k = key(r); g = shape(sr.shape.__geo_interface__)
        except Exception: continue
        G.setdefault(k, []).append(g)
    for k, gs in G.items():
        g = unary_union(gs).simplify(0.008); P = [g] if g.geom_type == 'Polygon' else list(getattr(g, 'geoms', []))
        R = []
        for p in P:
            if p.area < 0.0004: continue   # specks: small islands drawn by the other rings anyway
            ring = []
            for x, y in p.exterior.coords:
                q = [round(x, 3), round(y, 3)]
                if not ring or ring[-1] != q: ring.append(q)
            if len(ring) >= 4: R.append(ring)
        if not R and P: c = max(P, key=lambda p: p.area); R = [[[round(x, 3), round(y, 3)] for x, y in c.exterior.coords]]
        if R: U[k] = R
    print(pre, len(G), 'aree', flush=True)
json.dump(U, open(OUT, 'w'), separators=(',', ':')); print('scritto', OUT, len(U), os.path.getsize(OUT) // 1024, 'kB')

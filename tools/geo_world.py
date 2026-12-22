"""Coast and borders of the world areas of the MV 10-day charts (Natural Earth 1:50m, public domain), added to tools/synop_geo.json.
Run once (workflow geo_world.yml); AREAS from tools/synop.py."""
import io, os, sys, json, zipfile, subprocess
import shapefile
from shapely.geometry import shape, box
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
def cu(u): return subprocess.run(['curl', '-s', '-L', '-m', '300', '-A', 'Mozilla/5.0', u], capture_output=True).stdout
def lines(name):
    z = zipfile.ZipFile(io.BytesIO(cu(f'https://naciscdn.org/naturalearth/50m/{name}.zip'))); n = next(x[:-4] for x in z.namelist() if x.endswith('.shp'))
    sf = shapefile.Reader(shp=io.BytesIO(z.read(n + '.shp')), dbf=io.BytesIO(z.read(n + '.dbf')), shx=io.BytesIO(z.read(n + '.shx')))
    return [shape(s.__geo_interface__) for s in sf.shapes()]
coast = lines('physical/ne_50m_coastline'); border = lines('cultural/ne_50m_admin_0_boundary_lines_land')
import importlib.util
spec = importlib.util.spec_from_file_location('syn_areas', os.path.join(HERE, 'synop.py'))
src = open(os.path.join(HERE, 'synop.py')).read(); ns = {}
exec(src[src.index('AREAS = {'):src.index('DL = {')], ns); AREAS = ns['AREAS']
G = json.load(open(os.path.join(HERE, 'synop_geo.json')))
from shapely.affinity import translate
def clip(L, b):
    bb = box(b[0] - 1, b[2] - 1, b[1] + 1, b[3] + 1); out = []
    if b[1] > 180: L = L + [translate(g, 360) for g in L]   # across the date line: western lines shifted by 360°
    for g in L:
        g = g.intersection(bb)
        if g.is_empty: continue
        for part in (getattr(g, 'geoms', None) or [g]):
            if part.geom_type != 'LineString': continue
            c = [[round(x, 2), round(y, 2)] for x, y in part.simplify(0.02).coords]
            if len(c) >= 2: out.append(c)
    return out
for a, A in AREAS.items():
    if a in ('eu', 'it', 'na', 'med', 'naf') or A.get('polar'): continue
    G[a] = {'coast': clip(coast, A['b']), 'border': clip(border, A['b'])}; print(a, len(G[a]['coast']), len(G[a]['border']))
json.dump(G, open(os.path.join(HERE, 'synop_geo.json'), 'w'), separators=(',', ':')); print('scritto', os.path.getsize(os.path.join(HERE, 'synop_geo.json')) // 1024, 'kB')

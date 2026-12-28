"""The municipalities of Europe as vector tiles, for the map of the risks (branch 'comuni', one build now and then).
Shapes: LAU 2024 (Eurostat GISCO, © EuroGeographics for the administrative boundaries; free for non commercial use: with adverts in the app they need a licence or the open EBM of EuroGeographics),
and geoBoundaries (gbOpen) for the countries that are not in it. Every shape keeps: i number, n name, c country, r code (the ISTAT code in Italy), x y its middle, z height of the inhabited part (m).
python tools/comuni_eu.py OUT"""
import sys, os, json, re, subprocess, urllib.request, numpy as np
from osgeo import ogr, gdal
from PIL import Image
ogr.UseExceptions(); OUT = sys.argv[1]; HERE = os.path.dirname(os.path.abspath(__file__)); D = os.path.join(HERE, '..'); BOX = (-25, 33.5, 45, 72)
def log(*a): print('[comuni]', *a, flush=True)
def dl(u, f): open(f, 'wb').write(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0 (foreclime.com)'}), timeout=600).read()); log(f, os.path.getsize(f) // 1000, 'kB'); return f
dl('https://gisco-services.ec.europa.eu/distribution/v2/lau/gpkg/LAU_RG_01M_2024_4326.gpkg', '/tmp/lau.gpkg')
G = json.loads(urllib.request.urlopen(urllib.request.Request('https://www.geoboundaries.org/api/current/gbOpen/ALL/ALL/', headers={'User-Agent': 'Mozilla/5.0'}), timeout=120).read())
q = json.load(open(f'{D}/grid/quote_eu.json')) if os.path.exists(f'{D}/grid/quote_eu.json') else None
Image.MAX_IMAGE_PIXELS = None; H = np.array(Image.open(f'{D}/grid/quote_eu.webp').convert('RGB')); log('quote', H.shape, q)
import rasterio, rasterio.windows, rasterio.features
IT = {str(c[-1]): c for c in ()}      # filled below from data/comuni.json by name and province
CI = json.load(open(f'{D}/data/comuni.json')); byn = {}
nz = lambda s: re.sub(r'[^a-z]', '', __import__('unicodedata').normalize('NFD', s.lower()).encode('ascii', 'ignore').decode())
for c in CI: byn.setdefault(nz(c[0]), []).append(c)
EU = [c for c in json.load(open(f'{D}/data/citta_eu.json'))]; log('citta', len(EU), EU[0]); bye = {}
for c in EU: bye.setdefault((c[1], nz(c[0])), []).append(c); bye.setdefault((c[1], nz(c[7] or '')), []).append(c)
from osgeo import osr
DEM = '/vsicurl/https://copernicus-dem-90m.s3.amazonaws.com'      # one read per 1 degree square, at 900 m
_T = {}
def dem(la, lo):
    k = (int(np.floor(la)), int(np.floor(lo)))
    if k not in _T:
        s = f'Copernicus_DSM_COG_30_{"N" if k[0] >= 0 else "S"}{abs(k[0]):02d}_00_{"E" if k[1] >= 0 else "W"}{abs(k[1]):03d}_00_DEM'
        try:
            with rasterio.open(f'{DEM}/{s}/{s}.tif') as d: _T[k] = d.read(1, out_shape=(150, 150), resampling=rasterio.enums.Resampling.average)
        except Exception: _T[k] = None
    return _T[k], k
def height(g, x, y, env):
    """the lower quarter of the heights inside the shape: the villages are in the valleys"""
    a, b, c, d = env; pts = []
    n = 7
    for i in range(n):
        for j in range(n):
            lo, la = a + (b - a) * (i + .5) / n, c + (d - c) * (j + .5) / n; p = ogr.Geometry(ogr.wkbPoint); p.AddPoint_2D(lo, la)
            if g.Contains(p): pts.append((la, lo))
    pts = pts or [(y, x)]; V = []
    for la, lo in pts:
        A, k = dem(la, lo)
        if A is not None: V.append(float(A[min(149, int((k[0] + 1 - la) * 150)), min(149, int((lo - k[1]) * 150))]))
    return int(np.percentile(V, 25)) if V else 0
def feats():
    ds = ogr.Open('/tmp/lau.gpkg'); L = ds.GetLayer(0); names = [L.GetLayerDefn().GetFieldDefn(i).GetName() for i in range(L.GetLayerDefn().GetFieldCount())]; log('campi', names, L.GetFeatureCount()); seen = {}
    for f in L:
        c = f.GetField('CNTR_CODE'); seen[c] = seen.get(c, 0) + 1; yield c, f.GetField('LAU_NAME') or '', (f.GetField('GISCO_ID') or '_').split('_', 1)[1], f.GetGeometryRef()
    log('paesi LAU', seen)
    try:      # the United Kingdom is in the older editions only
        dl('https://gisco-services.ec.europa.eu/distribution/v2/lau/gpkg/LAU_RG_01M_2020_4326.gpkg', '/tmp/lau20.gpkg'); d3 = ogr.Open('/tmp/lau20.gpkg'); l3 = d3.GetLayer(0); l3.SetAttributeFilter("CNTR_CODE = 'UK'"); log('Regno Unito 2020', l3.GetFeatureCount())
        for f in l3: seen['UK'] = 1; yield 'UK', f.GetField('LAU_NAME') or '', '', f.GetGeometryRef()
    except Exception as e: log('LAU 2020', e)
    I2 = dict(ALB='AL', BIH='BA', BLR='BY', GBR='UK', UKR='UA', XKX='XK', MKD='MK', SRB='RS', TUR='TR', MCO='MC', CHE='CH', NOR='NO', ISL='IS', IRL='IE', PRT='PT', GRC='EL', MNE='ME', MDA='MD', LTU='LT', LVA='LV', EST='EE', SVN='SI', HRV='HR')
    for iso, cc in I2.items():
        if seen.get(cc): continue
        C = [j for j in G if j['boundaryISO'] == iso and j['boundaryType'] in (('ADM1', 'ADM2', 'ADM3', 'ADM4') if iso in ('MNE', 'MDA', 'MCO') else ('ADM2', 'ADM3', 'ADM4')) and int(j['admUnitCount'] or 0) < 15000]
        if not C: log('manca', iso); continue
        j = max(C, key=lambda j: int(j['admUnitCount'])); log(iso, j['boundaryType'], j['admUnitCount'], j['boundaryLicense'])
        try: u = j.get('simplifiedGeometryGeoJSON') or j['gjDownloadURL']; dl(u, f'/tmp/{iso}.geojson'); d2 = ogr.Open(f'/tmp/{iso}.geojson'); l2 = d2.GetLayer(0)
        except Exception as e: log(iso, 'errore', e); continue
        for f in l2: g = f.GetGeometryRef(); g and (yield cc, f.GetField('shapeName') or '', '', g)
n = 1; per = {}; M = []
with open('/tmp/all.geojsonl', 'w') as o:
    for c, nm, r, g in feats():
        if g is None: continue
        e = g.GetEnvelope()
        if e[1] < BOX[0] or e[0] > BOX[2] or e[3] < BOX[1] or e[2] > BOX[3] or e[1] - e[0] > 60: continue
        try: p = g.PointOnSurface()
        except Exception: p = g.Centroid()
        x, y = p.GetX(), p.GetY(); w = [k for k in (byn.get(nz(nm.split('/')[0]), []) if c == 'IT' else bye.get((dict(EL='GR', UK='GB').get(c, c), nz(re.split(r'[/(,]', nm)[0])), [])) if abs(k[2] - y) < .25 and abs(k[3] - x) < .35]
        z = w[0][4] if w and w[0][4] is not None else height(g, x, y, e)
        if w and e[0] <= w[0][3] <= e[1] and e[2] <= w[0][2] <= e[3]: x, y = w[0][3], w[0][2]
        o.write(json.dumps({'type': 'Feature', 'id': n, 'properties': {'i': n, 'n': nm, 'c': c, 'x': round(x, 2), 'y': round(y, 2), 'z': int(z), **({'r': r, 'p': w[0][1]} if c == 'IT' and w else {'r': r} if c == 'IT' else {})}, 'geometry': json.loads(g.ExportToJson())}, ensure_ascii=False, separators=(',', ':')) + '\n'); per[c] = per.get(c, 0) + 1; n += 1
        if n % 10000 == 0: log(n)
log(n, 'comuni', per); os.makedirs(OUT, exist_ok=True)
C = ['-l', 'c', '-P', '--detect-shared-borders', '--no-tiny-polygon-reduction', '--no-feature-limit', '--no-tile-size-limit', '--use-attribute-for-id=i', '-b', '1', '/tmp/all.geojsonl']      # the tiles are gzip: the app opens them by itself (GitHub sends them as they are)
subprocess.run(['tippecanoe', '-q', '--force', '-e', f'{OUT}/t', '-Z5', '-z8', '--simplification=6'] + C, check=True); subprocess.run(['tippecanoe', '-q', '--force', '-e', '/tmp/t4', '-Z4', '-z4', '--simplification=16', '-x', 'n'] + C, check=True); subprocess.run(['cp', '-r', '/tmp/t4/4', f'{OUT}/t/'], check=True)      # the far view without the names
S = {}; big = []
for a, _, F in os.walk(f'{OUT}/t'):
    for f in F:
        if f.endswith('.pbf'): z = os.path.relpath(a, f'{OUT}/t').split('/')[0]; s = os.path.getsize(f'{a}/{f}'); S.setdefault(z, []).append(s)
for z, L in sorted(S.items()): log('zoom', z, len(L), 'file', round(sum(L) / 1e6, 1), 'MB, il maggiore', max(L) // 1000, 'kB')
json.dump({'v': 1, 'n': n, 'paesi': per, 'z': [4, 8]}, open(f'{OUT}/index.json', 'w'), separators=(',', ':'))

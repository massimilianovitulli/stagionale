"""Outlines for the official-warning areas that the MeteoAlarm feeds give only as a code or a name, kept IN THE REPO so that the
alerts round (tools/allerte.py, every few minutes) downloads none of them:
  data/geo/nuts.json        {NUTS code: [rings]}  levels 0-3, Eurostat NUTS 2021 1:20M, countries of the MeteoAlarm feeds
                            (source: Eurostat's own repository github.com/eurostat/Nuts2json, the same data as GISCO; © EuroGeographics)
  data/geo/admin1_ma.json   {ISO a3: [[names], [rings]]}  Natural Earth 1:10m regions (public domain) of those countries, every name they carry
  data/geo/emma_names.json  {country: {normalised area name: EMMA_ID}}  the names of the MeteoAlarm areas of data/geo/emma.json
                            (from the 'meteoalarm' package, MIT, as tools/emma_geo.py), to match a warning that gives a name and no code
Rings are [lon, lat], simplified to about 0.02° and rounded to 0.001°. Run by hand when a source changes (once a year at most):
  python tools/alert_geo.py [folder with nuts_0.json..nuts_3.json, ne_admin1.geojson and the meteoalarm wheel; missing files are downloaded]"""
import os, re, sys, json, glob, zipfile, subprocess, unicodedata, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); GEO = os.path.join(ROOT, 'data', 'geo'); SRC = sys.argv[1] if len(sys.argv) > 1 else '/tmp/alert_geo'; os.makedirs(SRC, exist_ok=True)
NORM = lambda t: re.sub(r'[^a-z]', '', unicodedata.normalize('NFD', t or '').encode('ascii', 'ignore').decode().lower())
# country of the feed -> (ISO2, ISO3), as MA_C in tools/allerte.py; NUTS uses EL for Greece and UK for the United Kingdom
MA = {'IT': 'ITA', 'NL': 'NLD', 'BE': 'BEL', 'FR': 'FRA', 'HU': 'HUN', 'BG': 'BGR', 'HR': 'HRV', 'PL': 'POL', 'LT': 'LTU', 'LV': 'LVA', 'EE': 'EST', 'SI': 'SVN', 'CZ': 'CZE', 'SK': 'SVK', 'LU': 'LUX', 'RO': 'ROU', 'GR': 'GRC',
      'CY': 'CYP', 'MT': 'MLT', 'DK': 'DNK', 'CH': 'CHE', 'GB': 'GBR', 'ES': 'ESP', 'RS': 'SRB', 'BA': 'BIH', 'ME': 'MNE', 'MD': 'MDA', 'IS': 'ISL', 'UA': 'UKR', 'IL': 'ISR', 'DE': 'DEU', 'AT': 'AUT', 'IE': 'IRL', 'PT': 'PRT', 'NO': 'NOR', 'SE': 'SWE', 'FI': 'FIN', 'MK': 'MKD'}
NUTS_CC = {('EL' if k == 'GR' else 'UK' if k == 'GB' else k) for k in MA}
def have(name, url):
    p = os.path.join(SRC, name)
    if not os.path.exists(p): print('scarico', url); urllib.request.urlretrieve(url, p)
    return p
def simp(ring, step=0.02):
    """drop points closer than step to the last kept one; None for a ring smaller than a cell"""
    out = [ring[0]]
    for q in ring[1:-1]:
        if abs(q[0] - out[-1][0]) + abs(q[1] - out[-1][1]) >= step: out.append(q)
    out.append(ring[-1])
    if len(out) < 4: return None
    return [[round(x, 3), round(y, 3)] for x, y in out]
def topo_rings(T, obj):
    """{id: [outer rings]} of a TopoJSON object"""
    sc, tr = T['transform']['scale'], T['transform']['translate']; A = []
    for a in T['arcs']:
        x = y = 0; L = []
        for dx, dy in a: x += dx; y += dy; L.append([x * sc[0] + tr[0], y * sc[1] + tr[1]])
        A.append(L)
    def ring(ix):
        R = []
        for i in ix:
            seg = A[i] if i >= 0 else A[~i][::-1]; R += seg if not R else seg[1:]
        return R
    out = {}
    for g in T['objects'][obj]['geometries']:
        polys = [g['arcs']] if g['type'] == 'Polygon' else g['arcs'] if g['type'] == 'MultiPolygon' else []
        out[g['properties']['id']] = [ring(p[0]) for p in polys if p]
    return out
def main():
    # NUTS
    N = {}
    for lv in range(4):
        T = json.load(open(have(f'nuts_{lv}.json', f'https://raw.githubusercontent.com/eurostat/Nuts2json/master/pub/v2/2021/4326/20M/{lv}.json')))
        for code, R in topo_rings(T, 'nutsrg').items():
            if code[:2] in NUTS_CC:
                rr = [r for r in (simp(x) for x in R) if r] or [[[round(x, 3), round(y, 3)] for x, y in max(R, key=len)]] if R else []
                if rr: N[code] = rr
    json.dump(N, open(os.path.join(GEO, 'nuts.json'), 'w'), separators=(',', ':'))
    # Natural Earth regions
    G = json.load(open(have('ne_admin1.geojson', 'https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_admin_1_states_provinces.geojson'))); A1 = {}
    for f in G['features']:
        pr = f['properties']; a3 = pr.get('adm0_a3')
        if a3 not in MA.values() or not f.get('geometry'): continue
        g = f['geometry']; P = [g['coordinates']] if g['type'] == 'Polygon' else g['coordinates']; rings = [r for r in (simp(p[0]) for p in P) if r]
        names = sorted({part for nm in (pr.get('name'), pr.get('name_en'), pr.get('name_alt'), pr.get('name_local'), pr.get('gn_name'), pr.get('woe_name'), pr.get('name_it'), pr.get('region')) for part in str(nm or '').split('|') if part})
        if rings and names: A1.setdefault(a3, []).append([names, rings])
    json.dump(A1, open(os.path.join(GEO, 'admin1_ma.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
    # names of the EMMA areas
    wh = glob.glob(os.path.join(SRC, 'meteoalarm-*.whl'))
    if not wh: subprocess.run([sys.executable, '-m', 'pip', 'download', '--no-deps', '-q', '-d', SRC, 'meteoalarm'], check=True); wh = glob.glob(os.path.join(SRC, 'meteoalarm-*.whl'))
    F = json.loads(zipfile.ZipFile(wh[0]).read('meteoalarm/assets/geocodes.json'))['features']; E = json.load(open(os.path.join(GEO, 'emma.json'))); NM = {}
    for f in F:
        p = f['properties']; code = p.get('code')
        if code in E and p.get('name'): NM.setdefault(code[:2], {})[NORM(p['name'])] = code
    json.dump(NM, open(os.path.join(GEO, 'emma_names.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
    for n in ('nuts.json', 'admin1_ma.json', 'emma_names.json'): print(n, os.path.getsize(os.path.join(GEO, n)) // 1024, 'kB')
    print('NUTS', len(N), 'codici ·', 'regioni Natural Earth', sum(len(v) for v in A1.values()), 'in', len(A1), 'paesi · nomi EMMA', sum(len(v) for v in NM.values()))
if __name__ == '__main__': main()

"""Country groups for the 'rain fallen' maps (Mappe > Passato): borders from Natural Earth 1:10m admin-0 (public domain),
simplified (Douglas-Peucker, ~1 km) and kept only inside the European rain grid. Writes data/geo/ry_countries.json.
Usage: python tools/ry_countries.py ne_10m_admin_0_countries.geojson"""
import sys, json, numpy as np
G = {'fr': ('Francia', ['FRA']), 'ib': ('Spagna e Portogallo', ['ESP', 'PRT', 'AND', 'GIB']), 'de': ('Germania', ['DEU']), 'uk': ('Isole britanniche', ['GBR', 'IRL', 'IMN']),
     'bnl': ('Benelux', ['BEL', 'NLD', 'LUX']), 'alp': ('Alpi: Svizzera, Austria, Liechtenstein, Slovenia', ['CHE', 'AUT', 'LIE', 'SVN']),
     'ce': ('Europa centrale: Polonia, Cechia, Slovacchia, Ungheria', ['POL', 'CZE', 'SVK', 'HUN']),
     'bal': ('Balcani', ['HRV', 'BIH', 'SRB', 'MNE', 'KOS', 'MKD', 'ALB']), 'rbm': ('Romania, Bulgaria e Moldavia', ['ROU', 'BGR', 'MDA']),
     'gr': ('Grecia e Cipro', ['GRC', 'CYP', 'CYN']), 'sc': ('Scandinavia', ['NOR', 'SWE', 'DNK', 'FIN', 'ALD']), 'blt': ('Paesi baltici', ['EST', 'LVA', 'LTU'])}
BOX = (-25, 45, 34, 72)
def dp(P, tol):
    if len(P) < 4: return P
    keep = np.zeros(len(P), bool); keep[0] = keep[-1] = True; st = [(0, len(P) - 1)]
    while st:
        a, b = st.pop(); A, B = P[a], P[b]; seg = P[a + 1:b]
        if not len(seg): continue
        u = B - A; v = seg - A; d = np.abs(u[0] * v[:, 1] - u[1] * v[:, 0]) / (np.hypot(*u) + 1e-12)
        k = int(np.argmax(d))
        if d[k] > tol: m = a + 1 + k; keep[m] = True; st += [(a, m), (m, b)]
    return P[keep]
F = json.load(open(sys.argv[1]))['features']; out = {}
for k, (name, codes) in G.items():
    rings = []
    for f in F:
        p = f['properties']
        if (p.get('ADM0_A3') or p.get('adm0_a3')) not in codes: continue
        g = f['geometry']; polys = [g['coordinates']] if g['type'] == 'Polygon' else g['coordinates']
        for poly in polys:
            r = np.array(poly[0], float); cx, cy = r[:, 0].mean(), r[:, 1].mean()
            if not (BOX[0] <= cx <= BOX[1] and BOX[2] <= cy <= BOX[3]): continue   # overseas lands, Svalbard, Canaries, Azores
            if cy > 71.3 or (k == 'sc' and cx < 4): continue                  # Faroe Islands out of the Scandinavian map
            area = 0.5 * abs(np.dot(r[:, 0], np.roll(r[:, 1], 1)) - np.dot(r[:, 1], np.roll(r[:, 0], 1)))
            if area < 0.004: continue                                    # islets under ~30 km²
            h = len(r) // 2; s = np.vstack([dp(r[:h + 1], 0.008)[:-1], dp(r[h:], 0.008)])   # a closed ring: simplified in two halves
            if len(s) >= 4: rings.append([[round(x, 3), round(y, 3)] for x, y in s])
    A = np.concatenate([np.array(r) for r in rings]); pad = 0.3
    out[k] = {'n': name, 'b': [round(float(A[:, 0].min()) - pad, 1), round(float(A[:, 0].max()) + pad, 1), round(float(A[:, 1].min()) - pad, 1), round(float(A[:, 1].max()) + pad, 1)], 'p': rings}
    print(k, len(rings), 'anelli', sum(len(r) for r in rings), 'punti', out[k]['b'])
json.dump(out, open('data/geo/ry_countries.json', 'w'), separators=(',', ':'))

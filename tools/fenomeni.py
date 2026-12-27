"""Deep Dive: the phenomena of every country (tools/fenomeni.txt).
python tools/fenomeni.py cat           writes data/fenomeni.json (texts, places, seasons) for the app
python tools/fenomeni.py state DIR     reads the world maps of tools/fcw.py in DIR and writes DIR/fen.json: for every phenomenon its strength 0-3 at every moment of the 15 days
Rule: layer:SECTOR>weak>strong@lon,lat;lon,lat&other condition. The strength is that of the best point where the other conditions hold too; SECTOR = where the wind comes from, 67 degrees on both sides"""
import os, sys, re, json, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); DIR8 = {k: i * 45 for i, k in enumerate(['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'])}
def rows(): return [l.rstrip('\n').split('|') for l in open(f'{HERE}/fenomeni.txt', encoding='utf8') if l.strip() and l[0] != '#']
def months(s):
    o = []
    for p in filter(None, s.split(',')):
        a, b = map(int, p.split('-')); o += [(a - 1 + i) % 12 + 1 for i in range((b - a) % 12 + 1)]
    return sorted(set(o))
def cat():
    J = []
    for k, c, cc, at, box, mo, lay, rule, ni, ne, ti, te in rows():
        q = {'k': k, 'c': c, 'cc': cc.split(','), 'at': [float(x) for x in at.split(',')], 'b': [float(x) for x in box.split(',')], 'mo': months(mo), 'l': lay, 'n': ni, 'd': ti}
        if lay == 'sat': q['sat'] = rule.split(' ')
        if '@' in rule: q['r'] = 1
        J.append(q)
    json.dump(J, open(f'{HERE}/../data/fenomeni.json', 'w', encoding='utf8'), ensure_ascii=False, separators=(',', ':')); print(len(J), 'fenomeni')
def parse(r):
    A, conds = r.split('&'), []; main, pts = A[0].split('@'); m = re.match(r'(\w):(\w+)>([\d.]+)>([\d.]+)$', main)
    M = (m[1], DIR8[m[2]], '>', float(m[3]), float(m[4])) if m else None
    if M is None: q = re.match(r'(\w)([<>])(-?[\d.]+)[<>](-?[\d.]+)$', main); M = (q[1], None, q[2], float(q[3]), float(q[4]))
    for c in A[1:]: q = re.match(r'(\w)([<>])(-?[\d.]+)$', c); conds.append((q[1], q[2], float(q[3])))
    return M, [tuple(map(float, p.split(','))) for p in pts.split(';')], conds
FILE = {'r': 'R', 'n': 'N'}; DEC = {'t': lambda c: c / 2 - 59.75, 'g': lambda c: c, 'r': lambda c: np.where(c > 0, np.expm1((c - 1) / 253 * np.log1p(150)), 0), 'n': lambda c: np.where(c > 0, np.expm1((c - 1) / 253 * np.log1p(150)), 0), 'o': lambda c: c / 15, 'f': lambda c: c / 2.54, 'x': lambda c: c / 2, 'l': lambda c: c / 2.54, 'h': lambda c: c / 2 - 79.75}
def state(d):
    from PIL import Image
    I = json.load(open(f'{d}/index.json')); T = I['t10']; g = I['w']['g']; W, H = I['w']['w'], I['w']['h']; R = {k[0]: parse(k[7]) for k in rows() if '@' in k[7]}; ON = {k[0]: set(months(k[5])) for k in rows()};      # out of its season a phenomenon is never called by its name
    S = {k: '' for k in R}; X = {k: None for k in R}
    for n in T:
        C = {}
        def F(l):
            if l not in C:
                p = f'{d}/w{FILE.get(l, l)}{n}.webp'; p = p if os.path.exists(p) else f'{d}/w{l}{n}.webp' if l not in FILE else p; C[l] = None
                if os.path.exists(p):
                    a = np.asarray(Image.open(p).convert('RGB'))[..., 0].astype(np.float32)
                    C[l] = np.stack([(a[:H] - 128) / 2 * 3.6, (a[H:2 * H] - 128) / 2 * 3.6]) if l == 'v' else DEC[l](a)
            return C[l]
        def at(l, lo, la, how):
            A = F(l)
            if A is None: return None
            i, j = int((g[2] - la) / g[3] * H), int((lo - g[0]) / g[1] * W) % W; B = A[..., max(0, i - 1):i + 2, [(j - 1) % W, j, (j + 1) % W]]
            if l == 'v': s = np.hypot(B[0], B[1]); k = np.unravel_index(np.argmax(s), s.shape); return float(s[k]), float(np.degrees(np.arctan2(-B[0][k], -B[1][k])) % 360)
            if l == 'o': B = B[B > 0]
            return float({'>': np.max, '<': np.min, 'm': np.mean}[how](B)) if B.size else None
        for k, (M, P, Q) in R.items():
            l, sec, op, a, b = M; best = 0; dry = False
            if int(n[4:6]) not in ON[k]: S[k] += '0'; continue
            for lo, la in P:
                v = at(l, lo, la, op)
                if v is None: dry = True; continue
                if l == 'v':
                    v, dr = v
                    if abs((dr - sec + 180) % 360 - 180) > 67: continue
                if not all(c is not None and (c > z if o == '>' else c < z) for c, o, z in ((at(f, lo, la, 'm'), o, z) for f, o, z in Q)): continue
                z = (v - a) / (b - a); s = 0 if z < 0 else 1 if z < .4 else 2 if z < 1 else 3; best = max(best, s)
                if s and (X[k] is None or (v > X[k] if op == '>' else v < X[k])): X[k] = round(v, 1)
            S[k] += '-' if dry and not best else str(best)
    json.dump({'v': 1, 'made': int(time.time() * 1000), 't': T, 's': S, 'x': {k: v for k, v in X.items() if v is not None}}, open(f'{d}/fen.json', 'w'), separators=(',', ':'))
    print('[fenomeni]', len(T), 'momenti; attivi', {k: (max(s), X[k]) for k, s in S.items() if max(s) in '123'})
if __name__ == '__main__': cat() if sys.argv[1] == 'cat' else state(sys.argv[2])

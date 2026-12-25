"""Small summary of data/premium.json for the Home list "Da tenere d'occhio": for every Premium map only what that list reads,
that is the time steps, the grid, the towns and, step by step, the cells where the phenomenon is moderate or strong (level 2 or 3).
Home then downloads a few tens of kB instead of the whole file of the maps (16 MB). Written next to it as data/premium_hot.json.
Usage: python tools/premium_hot.py [data/premium.json]"""
import os, sys, json
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'premium.json')
SNOW = {'ase': 'asn', 'les': 'snow', 'jpsnow': 'snow'}
def summary(d):
    out = {'v': 1, 'updated': d.get('updated'), 'times': d.get('times'), 'maps': {}}
    for k, M in (d.get('maps') or {}).items():
        dq = (3000, 1000) if k == 'sabbia' else (400, 100)
        L = M.get('lev') or ([[0 if v is None else 3 if v >= dq[0] else 2 if v >= dq[1] else 0 for v in r] for r in M['dust']] if M.get('dust') else None)
        if k in SNOW and M.get(SNOW[k]): L = [[0 if not v else 3 if v >= 4 else 2 if v >= 1 else 1 if v >= 0.3 else 0 for v in r] for r in M[SNOW[k]]]   # snow maps without a level of their own: cm in 3 hours on land
        if k in ('tornado', 'tornado_n', 'tornado_us') and M.get('tl'): L = [[max(a, b) for a, b in zip(x, y)] for x, y in zip(M['tl'], M.get('wl') or M['tl'])]   # risk on land or at sea
        if not L: continue
        hot = [[[c, l] for c, l in enumerate(row) if l and l >= 2] for row in L]
        weak = [i for i, row in enumerate(L) if any(l == 1 for l in row)]   # steps with something weak: the list of the local phenomena says it, Home does not
        o = {'hot': hot, 'weak': weak, 'towns': [t[:3] for t in (M.get('towns') or [])]}
        if M.get('times'): o['times'] = M['times']
        if M.get('pts'):                       # scattered points: only those ever used
            used = sorted({c for row in hot for c, _ in row}); ix = {c: i for i, c in enumerate(used)}
            o['pts'] = [M['pts'][c] for c in used]; o['hot'] = [[[ix[c], l] for c, l in row] for row in hot]
        elif M.get('box'): o['box'] = M['box']
        else: continue
        out['maps'][k] = o
    return out
if __name__ == '__main__':
    d = json.load(open(SRC)); o = summary(d); dst = os.path.join(os.path.dirname(SRC), 'premium_hot.json')
    json.dump(o, open(dst, 'w'), ensure_ascii=False, separators=(',', ':'))
    print(f"[premium_hot] {len(o['maps'])} mappe, {os.path.getsize(dst) / 1024:.0f} kB (da {os.path.getsize(SRC) / 1e6:.1f} MB)")

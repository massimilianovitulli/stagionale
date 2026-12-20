import sys, os, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'pipeline'))
import numpy as np, fetch as F
b = F.blocking()
for m in ('gfs', 'ecmwf'):
    if m in b: print(m, b[m]['days'][:3], [''.join('X' if v else '.' for v in r) for r in b[m]['b']])
import sea
t, xs, ys, an = sea.oisst()
box = lambda a0, a1, o0, o1, ex=lambda x, y: False: [a for x, y, a in zip(xs, ys, an) if a0 <= y <= a1 and o0 <= x <= o1 and not ex(x, y)]
med = box(30, 46, -5.5, 36.5, lambda x, y: (x < 0 and y > 41) or (x > 27 and y > 40.5)); atl = box(40, 65, -25, -5)
print('SST', t, len(med), np.mean(med), len(atl), np.mean(atl))
txt = F.cpc()['tele']; print([l for l in txt.splitlines() if l.strip()[:4].isdigit()][-2:])

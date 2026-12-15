"""Export scenario fields as compact PNG grids (R = scenario A, G = scenario B, B = norm/extra) + base maps + colour scales + comuni."""
import os, sys, json, numpy as np
os.chdir('/home/claude/work/hr'); sys.path.insert(0, '/home/claude/work/hr')
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from PIL import Image
from scipy.stats import norm
import hr_fields as F
import hr_maps as M
OUT = '/home/claude/work/app/'
REG = {'it': dict(ext=M.EXT['it'], step=1), 'eu': dict(ext=M.EXT['eu'], step=3)}
ENC = {'t': (-12, 12, 'lin'), 'n': (-12, 12, 'lin'), 'p': (-100, 200, 'lin'), 's': (0, 300, 'sqrt'), 'z': (-160, 160, 'lin'), 'j': (-40, 40, 'lin')}
def enc(v, k):
    lo, hi, m = ENC[k]
    if m == 'sqrt': x = np.sqrt(np.clip(v, 0, hi)) / np.sqrt(hi)
    else: x = (np.clip(v, lo, hi) - lo) / (hi - lo)
    return np.round(x * 254).astype(np.uint8)
def crop(a, r):
    x0, x1, y0, y1 = REG[r]['ext']; st = REG[r]['step']
    jx = np.nonzero((F.lon >= x0) & (F.lon <= x1))[0]; iy = np.nonzero((F.lat >= y0) & (F.lat <= y1))[0]
    a = a[iy[0]:iy[-1] + 1, jx[0]:jx[-1] + 1]
    if st > 1:
        ny, nx = a.shape[0] // st * st, a.shape[1] // st * st
        a = a[:ny, :nx].reshape(ny // st, st, nx // st, st).mean(axis=(1, 3))
    return a
def bounds(r):
    x0, x1, y0, y1 = REG[r]['ext']; st = REG[r]['step']
    jx = np.nonzero((F.lon >= x0) & (F.lon <= x1))[0]; iy = np.nonzero((F.lat >= y0) & (F.lat <= y1))[0]
    n_y = (len(iy) // st); n_x = (len(jx) // st)
    lon0 = F.lon[jx[0]] - F.DLON / 2 if hasattr(F, 'DLON') else F.lon[jx[0]] - 0.03
    dlon, dlat = 0.06 * st, 0.045 * st
    return dict(lon0=float(F.lon[jx[0]] - 0.03), lat0=float(F.lat[iy[0]] + 0.0225), dlon=dlon, dlat=dlat, nx=n_x, ny=n_y)
meta = {'enc': ENC, 'regions': {r: bounds(r) for r in REG}}
for per in range(6):
    A = F.downscale(per, 'A'); B = F.downscale(per, 'B')
    sclim = F.PJAN_OR * F.DAYS[per] / 30.5 * norm.cdf((0.8 - (F.tclim(F.ELEV) + F.TCLIM_OFF[per])) / 3.5)
    for k, key in (('t', 'tmax'), ('n', 'tmin'), ('p', 'panom'), ('s', 'snow'), ('z', 'z'), ('j', 'uj')):
        fa, fb = A[key], B[key]
        if k == 'j': fa, fb = 2.5 * fa, 2.5 * fb
        for r in REG:
            ra, rb = crop(fa, r), crop(fb, r)
            third = enc(crop(sclim, r), 's') if k == 's' else np.zeros_like(enc(ra, k))
            im = np.dstack([enc(ra, k), enc(rb, k), third])
            Image.fromarray(im, 'RGB').save(f'{OUT}grid/{k}_{r}_{per}.png', optimize=True)
    print('period', per)
# static layer: land mask + elevation
for r in REG:
    land = crop(F.LAND.astype(float), r); el = crop(np.clip(F.ELEV, 0, 4080), r)
    im = np.dstack([(land > 0.5).astype(np.uint8) * 255, np.round(el / 16).astype(np.uint8), np.zeros_like(el, dtype=np.uint8)])
    Image.fromarray(im, 'RGB').save(f'{OUT}grid/static_{r}.png', optimize=True)
# base maps (shaded relief) and transparent line overlay, exactly on grid bounds
for r, W in (('it', 1100), ('eu', 1300)):
    b = meta['regions'][r]
    x0, y1 = b['lon0'], b['lat0']; x1 = x0 + b['nx'] * b['dlon']; y0 = y1 - b['ny'] * b['dlat']
    asp = (x1 - x0) * np.cos(np.radians((y0 + y1) / 2)) / (y1 - y0)
    H = int(W / asp); b['w'], b['h'] = W, H
    for kind in ('base', 'lines'):
        fig = plt.figure(figsize=(W / 100, H / 100), dpi=100); ax = fig.add_axes([0, 0, 1, 1]); ax.axis('off')
        if kind == 'base':
            M.base(ax, r)
        else:
            ax.add_collection(LineCollection(M.COAST[r], colors='#3d4752', linewidths=0.6 if r == 'it' else 0.45))
            ax.add_collection(LineCollection(M.BORD[r], colors='#6d737b', linewidths=0.45))
            ax.add_collection(LineCollection(M.LAKES[r], colors='#3d4752', linewidths=0.4))
        ax.set_xlim(x0, x1); ax.set_ylim(y0, y1); ax.set_aspect('auto')
        if kind == 'base':
            fig.savefig(f'{OUT}grid/base_{r}.png', dpi=100); plt.close(fig)
            Image.open(f'{OUT}grid/base_{r}.png').convert('RGB').save(f'{OUT}grid/base_{r}.jpg', quality=84); os.remove(f'{OUT}grid/base_{r}.png')
        else:
            fig.savefig(f'{OUT}grid/lines_{r}.png', dpi=100, transparent=True); plt.close(fig)
# colour scales
def hexes(cols): return [matplotlib.colors.to_hex(c) for c in cols]
sc = {}
for k in ('t', 'n', 'p', 'z', 'j', 'u'):
    K = M.KIND[k]; sc[k] = dict(lev=K['lev'], col=hexes(M.colors_of(K)), label=K['label'], land=bool(K['land_only']))
sc['s'] = dict(lev=M.SNOW_LEV, col=hexes(M.SNOW_COLS), label='Neve fresca cumulata nella quindicina (cm)', land=True)
meta['scales'] = sc
meta['cities'] = {r: {n: [x, y] for n, (x, y) in M.CITIES[r].items()} for r in M.CITIES}
meta['slead'] = F.SLEAD
json.dump(meta, open(f'{OUT}grid/meta.json', 'w'), ensure_ascii=False)
# comuni with ETOPO elevation
dem = np.load('/home/claude/work/hr/dem.npy')
src = '/tmp/dl/c1/r/'
geo = {g['istat']: g for g in json.load(open(src + 'italy_geo.json'))}
info = json.load(open(src + 'italy_cities.json'))
rows = []
for c in info:
    g = geo.get(c['istat'])
    if not g or not g.get('lat') or not g.get('lng'): continue
    la, lo = float(g['lat']), float(g['lng'])
    i = int(round((72 - la) * 60)); j = int(round((lo + 25) * 60))
    e = int(max(0, dem[i, j])) if 0 <= i < dem.shape[0] and 0 <= j < dem.shape[1] else 0
    rows.append([c['comune'], c['provincia'], round(la, 4), round(lo, 4), e, int(c['num_residenti'] or 0)])
rows.sort(key=lambda r: -r[5])
json.dump(rows, open(f'{OUT}data/comuni.json', 'w'), ensure_ascii=False, separators=(',', ':'))
print('comuni', len(rows), 'regions', meta['regions'])

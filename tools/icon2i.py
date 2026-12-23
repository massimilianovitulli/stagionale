"""High-resolution Italy maps from ICON-2I (ItaliaMeteo-ARPAE, 2.2 km, open data on MeteoHub, CC BY 4.0):
accumulated precipitation (mm) and fresh snow (cm) per day (UTC days, as the model output) and over the whole run (+72 h),
for Italy and six zoomed areas, with regional borders and towns.
Writes OUT/{var}_{area}_{period}.png and OUT/index.json; published on the branch 'icon2i'.
Usage: python tools/icon2i.py OUTDIR [--test]"""
import os, sys, json, time, re, datetime as dt, urllib.request
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patheffects
from matplotlib.colors import ListedColormap, BoundaryNorm
OUT = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('--') else '/tmp/icon2i'; TEST = '--test' in sys.argv
HERE = os.path.dirname(os.path.abspath(__file__))
GEO = json.load(open(os.path.join(HERE, 'icon2i_geo.json'))); LAND = json.load(open(os.path.join(HERE, '..', 'data', 'geo', 'land10_med.json'))); COAST = json.load(open(os.path.join(HERE, 'synop_geo.json')))['it']
def _drop_near(lines, ref, tol=0.04):
    """national borders (1:10 m) drawn on top of the Italian regions (ISTAT) made a double, jagged line: where a border runs along a region edge, keep only the region edge"""
    cells = {(round(x / tol), round(y / tol)) for l in ref for x, y in l}
    near = lambda x, y: any((round(x / tol) + i, round(y / tol) + j) in cells for i in (-1, 0, 1) for j in (-1, 0, 1))
    out = []
    for l in lines:
        seg = []
        for p in l:
            if near(p[0], p[1]):
                if len(seg) > 1: out.append(seg)
                seg = []
            else: seg.append(p)
        if len(seg) > 1: out.append(seg)
    return out
COAST = dict(COAST, border=_drop_near(COAST['border'], GEO['reg']))
BASE = 'https://meteohub.agenziaitaliameteo.it/nwp/ICON-2I_SURFACE_PRESSURE_LEVELS/'
UA = {'User-Agent': 'Foreclime/1.0 (github.com/massimilianovitulli/stagionale)'}
def log(*a): print('[icon2i]', *a, flush=True)
GEO_CREDIT = 'ICON-2I · ItaliaMeteo-ARPAE (CC BY 4.0)'
AREAS = {'italia': ('Italia', (6.3, 19.0, 36.4, 47.2)), 'nordovest': ('Nord-Ovest', (6.5, 11.6, 43.7, 46.7)), 'nordest': ('Nord-Est', (10.3, 14.2, 44.0, 47.1)),
         'centro': ('Centro', (9.6, 15.6, 41.0, 44.6)), 'sud': ('Sud', (13.4, 18.6, 37.8, 42.3)), 'sicilia': ('Sicilia', (12.2, 15.8, 36.5, 38.4)), 'sardegna': ('Sardegna', (7.9, 10.0, 38.7, 41.4))}
P_LEV = [0.1, 0.5, 1, 2, 3, 5, 7, 10, 15, 20, 25, 30, 35, 40, 45, 50, 60, 70, 80, 90, 100, 125, 150, 200, 300, 1e9]
P_COL = ['#e6f3fc', '#c8e2f8', '#a6cdf4', '#7fb5ee', '#4e98e8', '#2b78dd', '#1557c0', '#3cbf62', '#2c9e48', '#1d7a33', '#a8d22a', '#d6e01e', '#f8e81a', '#fcc712',
         '#fca10e', '#fb7b0c', '#f5500e', '#ee1d12', '#c9101a', '#9b0a1e', '#740a3a', '#b20fb5', '#e8e8f0', '#a6a6ae', '#5c5c66']
S_LEV = [0.5, 1, 2, 5, 10, 15, 20, 30, 40, 50, 75, 100, 150, 1e9]
S_COL = ['#e3f4ff', '#bfe4fd', '#94cdf8', '#64aef0', '#3a86e0', '#2a5fc8', '#3a3fb0', '#6b37b8', '#9a33bd', '#c536b5', '#e0479a', '#f27bb3', '#fbc4dc']
VARS = {'pioggia': ('Precipitazione cumulata', 'mm', P_LEV, P_COL), 'neve': ('Neve fresca', 'cm', S_LEV, S_COL)}

def get(u, tries=4):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=300) as r: return r.read()
        except Exception as e:
            if k == tries - 1: raise
            log('riprovo', u.rsplit('/', 2)[-2], str(e)[:80]); time.sleep(10 * (k + 1))
def fields(path, want):
    """{step_hour: 2-D field} for the steps in want, plus lat/lon of a regular grid"""
    import eccodes
    out, grid = {}, None
    with open(path, 'rb') as fh:
        while True:
            g = eccodes.codes_grib_new_from_file(fh)
            if g is None: break
            try:
                k = lambda n: eccodes.codes_get(g, n)
                st = k('endStep')
                if st not in want: continue
                if grid is None:
                    gt = k('gridType'); ni, nj = k('Ni'), k('Nj')
                    if gt != 'regular_ll': raise SystemExit(f'griglia {gt} non gestita')
                    la0, la1, lo0, lo1 = k('latitudeOfFirstGridPointInDegrees'), k('latitudeOfLastGridPointInDegrees'), k('longitudeOfFirstGridPointInDegrees'), k('longitudeOfLastGridPointInDegrees')
                    grid = (np.linspace(la0, la1, nj), np.linspace(lo0, lo1, ni), ni, nj); log('griglia', gt, ni, nj, la0, la1, lo0, lo1)
                v = eccodes.codes_get_values(g).reshape(grid[3], grid[2]).astype(np.float32)
                v[v > 1e19] = np.nan; out[st] = out.get(st, 0) + v
            finally: eccodes.codes_release(g)
    lat, lon = grid[0], grid[1]
    if lat[0] > lat[-1]: lat = lat[::-1]; out = {s: a[::-1] for s, a in out.items()}
    return lat, ((lon + 180) % 360) - 180, out

def periods(run):
    """UTC days covered by the run (the first can be partial) + the whole run"""
    P, t, end = [], run, run + dt.timedelta(hours=72)
    while t < end:
        nxt = min(end, (t + dt.timedelta(days=1)).replace(hour=0))
        if (nxt - t).total_seconds() >= 6 * 3600: P.append((int((t - run).total_seconds() // 3600), int((nxt - run).total_seconds() // 3600)))
        t = nxt
    return P + [(0, 72)]

_DEM = None
def dem():
    """Copernicus GLO-90 averaged to 0.005° (file from the release static-data), or None"""
    global _DEM
    if _DEM is None:
        p = os.environ.get('DEM', '/tmp/dem_it.npz')
        _DEM = dict(np.load(p)) if os.path.exists(p) else False
    return _DEM or None
def draw(lat, lon, F, var, area, fn, title, paint=None, arrows=None, contour=None, k=None, relief=True):
    lab, (lo0, lo1, la0, la1) = AREAS[area]; name, unit, lev, col = VARS[var]
    i0, i1 = np.searchsorted(lat, la0 - .1), np.searchsorted(lat, la1 + .1); j0, j1 = np.searchsorted(lon, lo0 - .1), np.searchsorted(lon, lo1 + .1)
    from scipy import ndimage   # smoother band edges: the 2.2 km cells interpolated 3x (bilinear), then the same discrete colours
    k = k or (3 if area != 'italia' else 2); la, lo = lat[i0:i1], lon[j0:j1]
    zm = (lambda a, order: a) if k == 1 else (lambda a, order: ndimage.zoom(a, k, order=order))
    if isinstance(F, dict):     # several fields painted together (precipitation type, cloud layers, wind)
        Z = {n: zm(np.nan_to_num(a[i0:i1, j0:j1], nan=-9999.0), 0 if n == 'typ' else 1) for n, a in F.items() if isinstance(a, np.ndarray)}
        Z = {n: (np.where(a < -1000, np.nan, a) if n == (contour or ('',))[0] else np.where(a < -1000, 0, a)) for n, a in Z.items()}
        A = next(iter(Z.values()))
    else: A = zm(np.nan_to_num(F[i0:i1, j0:j1]), 1)
    la = np.linspace(la[0], la[-1], A.shape[0]); lo = np.linspace(lo[0], lo[-1], A.shape[1])
    asp = 1 / np.cos(np.radians((la0 + la1) / 2)); W = 9.6; H = W * (la1 - la0) * asp / (lo1 - lo0)
    if H < 6.4: W = min(19.2, W * 6.4 / H); H = W * (la1 - la0) * asp / (lo1 - lo0)   # wide areas: a bigger picture, so the names stay small next to the map
    fig = plt.figure(figsize=(W, H), dpi=100); ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(lo0, lo1); ax.set_ylim(la0, la1); ax.set_aspect(asp); ax.axis('off')
    ax.add_patch(plt.Rectangle((lo0, la0), lo1 - lo0, la1 - la0, color='#dfe9f1', zorder=0))
    for r in LAND:
        if any(lo0 - 2 <= q[0] <= lo1 + 2 and la0 - 2 <= q[1] <= la1 + 2 for q in r[::4]): a = np.array(r); ax.fill(a[:, 0], a[:, 1], color='#f4f3ef', lw=0, zorder=0.5)
    if paint is not None: ax.imshow(paint(Z), origin='lower', extent=(lo[0], lo[-1], la[0], la[-1]), interpolation='nearest', aspect='auto', zorder=1)
    else:
        cm = ListedColormap(col); cm.set_under((0, 0, 0, 0)); nm = BoundaryNorm(lev, cm.N)
        M = np.ma.masked_less(np.nan_to_num(A), lev[0])
        ax.pcolormesh(lo, la, M, cmap=cm, norm=nm, shading='nearest', zorder=1, rasterized=True)
    ax.set_xlim(lo0, lo1); ax.set_ylim(la0, la1); ax.set_aspect(asp)
    if arrows is not None:      # wind arrows on a regular screen grid
        U, V = Z['u'], Z['v']; n = 22 if area == 'italia' else 18; si, sj = max(1, U.shape[0] // n), max(1, U.shape[1] // n)
        sp = np.hypot(U, V)[::si, ::sj]; ok = sp > 1.5
        LO_, LA_ = np.meshgrid(lo[::sj], la[::si])
        ax.quiver(LO_[ok], LA_[ok], (U[::si, ::sj] / np.maximum(np.hypot(U, V)[::si, ::sj], .1))[ok], (V[::si, ::sj] / np.maximum(np.hypot(U, V)[::si, ::sj], .1))[ok],
                  color='#1b2430', scale=34, width=0.0022, headwidth=4, headlength=4.5, zorder=4, alpha=.85)
    D_ = dem() if relief else None
    if D_ is not None:          # shaded relief (Copernicus DEM) over the colours: valleys and ridges readable on every map
        a0, a1 = np.searchsorted(D_['lat'], la0), np.searchsorted(D_['lat'], la1); b0, b1 = np.searchsorted(D_['lon'], lo0), np.searchsorted(D_['lon'], lo1)
        st = max(1, int((b1 - b0) / 1400)); hs = D_['hs'][a0:a1:st, b0:b1:st].astype(np.float32) / 255; zz = D_['z'][a0:a1:st, b0:b1:st]
        sh = np.zeros(hs.shape + (4,), np.float32); d = hs - 0.62
        sh[..., 3] = np.where(zz > 30, np.clip(np.abs(d) * (0.9 if d.mean() < 0 else 0.8), 0, 0.42), 0); sh[d > 0, :3] = 1.0
        ax.imshow(sh, origin='lower', extent=(D_['lon'][b0], D_['lon'][b1 - 1], D_['lat'][a0], D_['lat'][a1 - 1]), interpolation='bilinear', aspect='auto', zorder=2.4)
    if contour is not None:     # thin isolines with their value (e.g. freezing level every 100 m)
        cn, levs, step_lab = contour[:3]; lw = contour[3] if len(contour) > 3 else 0.32; C_ = np.ma.masked_invalid(Z[cn])
        cs = ax.contour(lo, la, C_, levels=levs, colors='#1a1a1a' if lw > 0.5 else '#3a2a1a', linewidths=lw, alpha=.9 if lw > 0.5 else .8, zorder=2.6)
        lab = [l for l in cs.levels if l % step_lab == 0]
        if lab: ax.clabel(cs, levels=lab, fmt=lambda v: f'{int(v)}', fontsize=8 if lw > 0.5 else 6.2, inline=True, inline_spacing=2, colors='#2a1d10')
    # a lighter, modern line work: slate coasts, soft borders, faint regions (the colours of the field stay the protagonists)
    for l in COAST['coast']: a = np.array(l); ax.plot(a[:, 0], a[:, 1], color='#2f3a48', lw=0.85, zorder=3, solid_capstyle='round')
    for l in COAST['border']: a = np.array(l); ax.plot(a[:, 0], a[:, 1], color='#5b6675', lw=0.75, alpha=.85, zorder=3, solid_capstyle='round')
    for l in GEO['reg']: a = np.array(l); ax.plot(a[:, 0], a[:, 1], color='#4b5563', lw=0.45, alpha=.55, zorder=3)
    # towns: biggest first, skipped when they would overlap an earlier label
    big = area == 'italia'; used = []; sx = W * 100 / (lo1 - lo0); sy = H * 100 / (la1 - la0)
    cities = sorted([c for c in GEO['cities'] if lo0 + .08 < c[2] < lo1 - .08 and la0 + .06 < c[1] < la1 - .06 and (c[4] == 1 or not big) and (not big or c[3] > 60000)], key=lambda c: -c[3])
    for n, y, x, pop, cap in cities:
        w, h = (len(n) * 7.2 + 10) / sx, 15 / sy; box = (x + 0.004 * (lo1 - lo0), y - h * .3, x + w, y + h * .7)
        if any(box[0] < u[2] and box[2] > u[0] and box[1] < u[3] and box[3] > u[1] for u in used): continue
        used.append(box); ax.plot(x, y, 'o', ms=4.2 if cap else 3.4, mfc='white', mec='#1f2937', mew=1.1, zorder=5)
        ax.text(box[0] + 0.004 * (lo1 - lo0), y, n, fontsize=10 if cap else 9, fontweight='bold' if cap else 'normal', color='#1f2937', va='center', ha='left', zorder=6,
                path_effects=[matplotlib.patheffects.withStroke(linewidth=2.8, foreground=(1, 1, 1, .92))])
    ax.text(lo1 - (lo1 - lo0) * .01, la0 + (la1 - la0) * .012, GEO_CREDIT, fontsize=7.5, ha='right', va='bottom', color='#4b5563', zorder=7,
            bbox=dict(boxstyle='round,pad=0.3', fc='white', ec='none', alpha=.78))
    ax.text(lo0 + (lo1 - lo0) * .01, la1 - (la1 - la0) * .01, title, fontsize=9, fontweight='bold', color='#1f2937', ha='left', va='top', zorder=7, bbox=dict(boxstyle='round,pad=0.4', fc='white', ec='#d6dde6', lw=0.6, alpha=.9))
    fig.savefig(fn + '.tmp.png', dpi=100); plt.close(fig)
    from PIL import Image
    Image.open(fn + '.tmp.png').convert('RGB').quantize(colors=220, method=Image.FASTOCTREE).save(fn); os.remove(fn + '.tmp.png')

def build(lat, lon, acc, run):
    """acc = {'pioggia': {step: accumulated mm}, 'neve': {step: accumulated cm}}"""
    os.makedirs(OUT, exist_ok=True); per = []
    for a, b in periods(run):
        t0, t1 = run + dt.timedelta(hours=a), run + dt.timedelta(hours=b); key = f'{a:02d}_{b:02d}'; mx = {}
        for var in VARS:
            if a not in acc[var] or b not in acc[var]: continue
            F = np.maximum(acc[var][b] - acc[var][a], 0); mx[var] = round(float(np.nanmax(F)), 1)
            ttl = f'{VARS[var][0]} ({VARS[var][1]}) · {t0:%d/%m %H}:00 → {t1:%d/%m %H}:00 UTC · corsa {run:%d/%m %H}Z'
            for ar in AREAS: draw(lat, lon, F, var, ar, os.path.join(OUT, f'{var}_{ar}_{key}.png'), ttl)
        per.append({'k': key, 'from': t0.strftime('%Y-%m-%dT%H:00Z'), 'to': t1.strftime('%Y-%m-%dT%H:00Z'), 'max': mx, 'all': (a, b) == (0, 72)}); log('periodo', key, mx)
    json.dump({'run': run.strftime('%Y-%m-%dT%HZ'), 'model': 'ICON-2I · ItaliaMeteo-ARPAE', 'periods': per, 'areas': {k: v[0] for k, v in AREAS.items()},
               'legend': {v: [VARS[v][2][:-1], VARS[v][3]] for v in VARS}}, open(os.path.join(OUT, 'index.json'), 'w'))

def main():
    import matplotlib.patheffects  # noqa: F401 (used in draw)
    if TEST:   # synthetic: a rain band over Campania, snow on the Apennines
        lat = np.arange(33, 49, 0.025); lon = np.arange(3, 22, 0.025); LO, LA = np.meshgrid(lon, lat)
        run = dt.datetime(2026, 12, 18, 12); acc = {'pioggia': {}, 'neve': {}}
        for s in range(0, 73):
            f = min(1, s / 48)
            acc['pioggia'][s] = (f * (120 * np.exp(-((LO - 14.6) ** 2 / .3 + (LA - 41.2) ** 2 / .15)) + 25 * np.exp(-((LO - 13.5) ** 2 / 2 + (LA - 41.8) ** 2 / .8)))).astype(np.float32)
            acc['neve'][s] = (f * 40 * np.exp(-((LO - 13.6) ** 2 / .2 + (LA - 42.3) ** 2 / .1))).astype(np.float32)
        build(lat, lon, acc, run); return
    t = get(BASE).decode('utf8', 'replace'); runs = sorted(re.findall(r'href="(\d{10})/"', t))
    old = json.load(open(os.path.join(OUT, 'index.json'))) if os.path.exists(os.path.join(OUT, 'index.json')) else {}
    for r in reversed(runs[-3:]):
        run = dt.datetime.strptime(r, '%Y%m%d%H')
        if old.get('run') == run.strftime('%Y-%m-%dT%HZ'): log('già aggiornata alla corsa', r); return
        want = sorted({x for p in periods(run) for x in p}); acc = {'pioggia': {}, 'neve': {}}
        try:
            for var, names in (('pioggia', ['TOT_PREC']), ('neve', ['SNOW_GSP', 'SNOW_CON'])):
                for nm in names:
                    d = get(f'{BASE}{r}/{nm}/').decode('utf8', 'replace'); f = re.findall(r'href="([^"]+\.grib)"', d)[0]
                    p = f'/tmp/{nm}.grib'; open(p, 'wb').write(get(f'{BASE}{r}/{nm}/{f}')); lat, lon, F = fields(p, set(want)); os.remove(p)
                    for s, a in F.items(): acc[var][s] = acc[var].get(s, 0) + a
            if max(acc['pioggia']) < 72: log('corsa', r, 'non ancora completa'); continue
            acc['pioggia'].setdefault(0, np.zeros_like(acc['pioggia'][72])); acc['neve'].setdefault(0, np.zeros_like(acc['pioggia'][72]))
            log('corsa', r, 'passi', sorted(acc['pioggia'])); build(lat, lon, acc, run); return
        except SystemExit as e: log(str(e)); return
        except Exception as e: log('corsa', r, 'non leggibile:', str(e)[:150])
    log('nessuna corsa disponibile')
if __name__ == '__main__': main()

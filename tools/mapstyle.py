"""Shared look of the Foreclime map images (tools/icon2i.py, tools/synop.py, tools/synop_mv.py and the scripts built on them),
so that every map reads as one family: slate coasts and soft borders, white-dot towns, a rounded title box with the valid
time in Italian local time, a small credit box, A/B pressure centres with one colour convention, compact legends with units.
Only drawing helpers: no data, no thresholds."""
import datetime as dt
import numpy as np
import matplotlib
import matplotlib.patheffects as pe
from matplotlib.offsetbox import AnchoredOffsetbox, DrawingArea, TextArea, VPacker
from matplotlib.patches import Rectangle
from matplotlib.text import Text

INK = '#1f2937'; MUTED = '#4b5563'; COAST = '#2f3a48'; BORDER = '#5b6675'; REGION = '#4b5563'; SEA = '#dfe9f1'; LAND = '#f4f3ef'
HIGH = '#b91c1c'; LOW = '#1d4ed8'        # A (alta) red, B (bassa) blue: the same on every map
WD = ['lunedì', 'martedì', 'mercoledì', 'giovedì', 'venerdì', 'sabato', 'domenica']
MO = ['gennaio', 'febbraio', 'marzo', 'aprile', 'maggio', 'giugno', 'luglio', 'agosto', 'settembre', 'ottobre', 'novembre', 'dicembre']
halo = lambda w=2.6, a=.92: [pe.withStroke(linewidth=w, foreground=(1, 1, 1, a))]

def rome(t):
    """UTC datetime (naive) -> Italian local time: CET, or CEST from the last Sunday of March to the last Sunday of October (01:00 UTC)"""
    last = lambda y, m: max(d for d in (dt.datetime(y, m, k, 1) for k in range(25, 32)) if d.weekday() == 6)
    if t.tzinfo is not None: t = t.astimezone(dt.timezone.utc).replace(tzinfo=None)   # the pipelines pass both naive and aware UTC times
    return t + dt.timedelta(hours=2 if last(t.year, 3) <= t < last(t.year, 10) else 1)
def when(valid):
    """'Lunedì 28 dicembre · ore 01:00' in Italian time"""
    t = rome(valid); return f'{WD[t.weekday()].capitalize()} {t.day} {MO[t.month - 1]} · ore {t:%H:%M}'
def stamp(run, f=None):
    """'corsa 23/12 00 UTC · +120 h': the small print"""
    return f'corsa {run:%d/%m %H} UTC' + (f' · +{f} h' if f is not None else '')

def lines(ax, coast, border=(), state=(), region=(), strong=False, z=3):
    """coasts, national borders, states/regions. strong=True: a pale casing under the lines, for maps filled with strong colours"""
    P = lambda l, **k: ax.plot(*np.array(l).T[:2], solid_capstyle='round', **k)
    if strong:
        for l in coast: P(l, color='white', lw=2.1, alpha=.45, zorder=z)
        for l in border: P(l, color='white', lw=1.7, alpha=.35, zorder=z)
    for l in coast: P(l, color=COAST, lw=0.95 if strong else 0.85, zorder=z)
    for l in border: P(l, color=BORDER if not strong else COAST, lw=0.75, alpha=.85, zorder=z)
    for l in state: P(l, color=REGION, lw=0.45, alpha=.55, zorder=z)
    for l in region: ax.plot(*np.array(l).T[:2], color=REGION, lw=0.45, alpha=.55, zorder=z)

def towns(ax, cities, box, px, size=(10, 9), z=5, inside=False, avoid=()):
    """towns as white dots with their name, the biggest first; one is skipped when its label would cover an earlier one.
    cities = [(name, lat, lon, population, capital)], box = (lo0, lo1, la0, la1), px = (width, height) of the picture in pixels;
    inside=True also skips a name that would run past the right edge; avoid = boxes (x0, y0, x1, y1) to keep free"""
    lo0, lo1, la0, la1 = box; sx = px[0] / (lo1 - lo0); sy = px[1] / (la1 - la0); used = list(avoid)
    for n, y, x, pop, cap in sorted([c for c in cities if lo0 + .08 < c[2] < lo1 - .08 and la0 + .06 < c[1] < la1 - .06], key=lambda c: -c[3]):
        w, h = (len(n) * 7.2 + 10) / sx, 15 / sy; b = (x + 0.004 * (lo1 - lo0), y - h * .3, x + w, y + h * .7)
        if (inside and b[2] > lo1) or any(b[0] < u[2] and b[2] > u[0] and b[1] < u[3] and b[3] > u[1] for u in used): continue
        used.append(b); ax.plot(x, y, 'o', ms=4.2 if cap else 3.4, mfc='white', mec=INK, mew=1.1, zorder=z)
        ax.text(b[0] + 0.004 * (lo1 - lo0), y, n, fontsize=size[0] if cap else size[1], fontweight='bold' if cap else 'normal', color=INK, va='center', ha='left', zorder=z + 1, path_effects=halo(2.8))

def _anchor(ax, child, loc, alpha=.9, edge=True, pad=0.35, z=7):
    ab = AnchoredOffsetbox(loc=loc, child=child, pad=pad, borderpad=0.55, frameon=True)
    ab.patch.set_boxstyle('round,pad=0,rounding_size=0.25'); ab.patch.set_facecolor('white'); ab.patch.set_alpha(alpha)
    ab.patch.set_edgecolor('#d6dde6' if edge else 'none'); ab.patch.set_linewidth(0.6); ab.set_zorder(z); ax.add_artist(ab); return ab
def title(ax, text, sub=None, small=None, loc='upper left'):
    """title box. One line (text, 9 pt bold: the ICON-2I maps), or the valid time large with the product and the source under it"""
    if sub is None and small is None:
        t = ax.text(0.01 if 'left' in loc else 0.99, 0.99, text, transform=ax.transAxes, fontsize=9, fontweight='bold', color=INK, ha='left' if 'left' in loc else 'right', va='top', zorder=7,
                    bbox=dict(boxstyle='round,pad=0.4', fc='white', ec='#d6dde6', lw=0.6, alpha=.9))
        ax._ms_title = t; _settle(ax); return t
    rows = [TextArea(text, textprops=dict(fontsize=17, fontweight='bold', color=INK))]
    if sub: rows.append(TextArea(sub, textprops=dict(fontsize=10.5, fontweight='bold', color=INK)))
    if small: rows.append(TextArea(small, textprops=dict(fontsize=8.5, color=MUTED)))
    ax._ms_title = _anchor(ax, VPacker(children=rows, align='left', pad=0, sep=2.5), loc); _settle(ax); return ax._ms_title
def credit(ax, text, loc='lower right'):
    """run, lead time and data credits: small, bottom right"""
    return ax.text(0.99 if 'right' in loc else 0.01, 0.012, text, transform=ax.transAxes, fontsize=7.5, ha='right' if 'right' in loc else 'left', va='bottom', color=MUTED, zorder=7,
                   bbox=dict(boxstyle='round,pad=0.3', fc='white', ec='none', alpha=.78))

def centres(ax, items, fmt='{:.0f}', xy=None):
    """pressure (or height) centres: A = alta in red, B = bassa in blue, a small cross on the centre and the value under it.
    items = [(kind 'H'|'L', x, y, value)]; xy = optional projection (x, y) -> axes data coordinates"""
    for kind, x, y, v in items:
        c = HIGH if kind == 'H' else LOW; p = xy(x, y) if xy else (x, y)
        ax.plot(*p, marker='x', ms=5, mew=1.5, color=c, zorder=6.2, path_effects=halo(3.2))
        k = dict(xy=p, textcoords='offset points', ha='center', color=c, fontweight='bold', zorder=6.2, annotation_clip=True)
        L = [ax.annotate('A' if kind == 'H' else 'B', xytext=(0, 5), va='bottom', fontsize=16, path_effects=halo(3), **k)]
        if v is not None: L.append(ax.annotate(fmt.format(v).replace('-', '−'), xytext=(0, -6), va='top', fontsize=8.5, path_effects=halo(2.6), **k))
        ax.__dict__.setdefault('_ms_centres', []).append((p, L, c))
    _settle(ax)
def _settle(ax):
    """a pressure centre whose letter falls under the title box (the low near Iceland on the Europe maps) is moved out of it:
    letter and value go just below the box, or to its side if that is nearer, with a thin line back to the real centre.
    Called by title() and centres(), whichever comes last; each centre is moved once."""
    T = getattr(ax, '_ms_title', None); C = getattr(ax, '_ms_centres', None)
    if T is None or not C: return
    try:
        fig = ax.figure; r = fig.canvas.get_renderer(); bb = T.get_window_extent(r); bp = getattr(T, 'get_bbox_patch', lambda: None)()
        if bp is not None: bb = bp.get_window_extent(r)
        k = 72.0 / fig.dpi; pad = 5
        for item in C:
            p, L, col = item[:3]
            if len(item) > 3 or not L: continue
            x, y = ax.transData.transform(p); w, up, dn = 16 / k * 0.5, 26 / k, 20 / k          # half width, room above and below the centre in pixels
            if x + w < bb.x0 - pad or x - w > bb.x1 + pad or y + up < bb.y0 - pad or y - dn > bb.y1 + pad: continue
            dy = (y + up) - (bb.y0 - pad); dx = (bb.x1 + pad) - (x - w) if bb.x0 < fig.bbox.width / 2 else (bb.x0 - pad) - (x + w)      # down under the box, or out of its side
            sx, sy = (0, -dy) if abs(dy) <= abs(dx) else (dx, 0)
            for a in L: ox, oy = a.get_position() if False else a.xyann; a.xyann = (ox + sx * k, oy + sy * k)
            ax.annotate('', xy=p, xytext=(sx * k, sy * k), textcoords='offset points', arrowprops=dict(arrowstyle='-', color=col, lw=0.8, shrinkA=0, shrinkB=0), zorder=6.1, annotation_clip=True)
            C[C.index(item)] = (p, L, col, True)
    except Exception: pass

def _num(v): return f'{v:g}'.replace('.', ',')
def _keep(ax, c):
    """the exact colours of a legend, for the palette of the saved picture (see synop.finish)"""
    L = ax.figure.__dict__.setdefault('_ms_pal', []); L.append(tuple(int(round(q * 255)) for q in c[:3]))
def legend_bands(ax, head, rows, loc='lower left', cell=(24, 13), notes=()):
    """compact legend of banded scales. rows = [(name, [(threshold, (r, g, b) 0-255), ...]), ...]; every cell shows its lower threshold"""
    wl = max(len(r[0]) for r in rows) * 5.2 + 6; n = max(len(r[1]) for r in rows); W = max(wl + n * cell[0], len(head) * 4.9, *[len(s) * 4.1 for s in notes]); N = 10 * len(notes)
    H = 14 + len(rows) * (cell[1] + 2) + N; da = DrawingArea(W, H, 0, 0); da.add_artist(Text(0, H - 2, head, fontsize=8.4, fontweight='bold', color=INK, va='top', ha='left'))
    for i, (name, S) in enumerate(rows):
        y = H - 15 - (i + 1) * (cell[1] + 2) + 2
        da.add_artist(Text(0, y + cell[1] / 2, name, fontsize=8.2, color=INK, va='center', ha='left'))
        for j, (v, c) in enumerate(S):
            c = tuple(q / 255 for q in c[:3]); lum = 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]
            da.add_artist(Rectangle((wl + j * cell[0], y), cell[0], cell[1], fc=c, ec='white', lw=0.5)); _keep(ax, c)
            da.add_artist(Text(wl + (j + .5) * cell[0], y + cell[1] / 2 - .3, _num(v), fontsize=7.2, color='white' if lum < .55 else INK, va='center', ha='center'))
    for k, s in enumerate(notes): da.add_artist(Text(0, 10 * (len(notes) - k) - 9, s, fontsize=7.4, color=MUTED, va='bottom', ha='left'))
    return _anchor(ax, da, loc, alpha=.9, pad=0.3)
def legend_bar(ax, head, cmap, norm, ticks, loc='lower left', notes=(), width=250, fmt=None):
    """compact colour bar for a filled field: head = quantity and unit, ticks = values written under the bar, notes = extra lines (what the lines are)"""
    lo, hi = ticks[0], ticks[-1]; n = 38; width = max(width, len(head) * 4.9, *[len(s) * 4.1 for s in notes]); H = 37 + 10 * len(notes); da = DrawingArea(width, H, 0, 0); pad = 10; w = (width - 2 * pad) / n
    da.add_artist(Text(0, H - 2, head, fontsize=8.4, fontweight='bold', color=INK, va='top', ha='left'))
    for i in range(n):
        c = cmap(norm(lo + (hi - lo) * (i + .5) / n)); da.add_artist(Rectangle((pad + i * w, H - 25), w + .3, 10, fc=c, ec='none', lw=0)); _keep(ax, c)
    for t in ticks:
        x = pad + (t - lo) / (hi - lo) * (width - 2 * pad)
        da.add_artist(Rectangle((x - .3, H - 27), .6, 2.5, fc=INK, ec='none')); da.add_artist(Text(x, H - 28, (fmt or ('{:+g}' if lo < 0 else '{:g}')).format(t).replace('-', '−').replace('+0', '0'), fontsize=7.4, color=INK, va='top', ha='center'))
    for k, s in enumerate(notes): da.add_artist(Text(0, 10 * (len(notes) - k) - 9, s, fontsize=7.4, color=MUTED, va='bottom', ha='left'))
    return _anchor(ax, da, loc, alpha=.9, pad=0.3)

# a short list of world cities for the synoptic maps (name, lat, lon, rank: higher = kept first, capital-style bold when rank >= 9)
CITIES = [('Roma', 41.9, 12.5, 10), ('Milano', 45.47, 9.19, 8), ('Napoli', 40.84, 14.25, 6), ('Palermo', 38.12, 13.36, 6), ('Cagliari', 39.22, 9.12, 5), ('Torino', 45.07, 7.69, 5), ('Venezia', 45.44, 12.33, 5),
          ('Bologna', 44.49, 11.34, 4), ('Firenze', 43.77, 11.25, 5), ('Bari', 41.12, 16.87, 5), ('Genova', 44.41, 8.93, 4), ('Ancona', 43.62, 13.51, 3), ('Reggio C.', 38.11, 15.65, 3), ('Trento', 46.07, 11.12, 3), ('Pescara', 42.46, 14.21, 3),
          ('Madrid', 40.42, -3.7, 9), ('Lisbona', 38.72, -9.14, 9), ('Parigi', 48.86, 2.35, 9), ('Londra', 51.51, -0.13, 9), ('Dublino', 53.35, -6.26, 7), ('Berlino', 52.52, 13.4, 9), ('Vienna', 48.21, 16.37, 7),
          ('Varsavia', 52.23, 21.01, 8), ('Stoccolma', 59.33, 18.07, 8), ('Oslo', 59.91, 10.75, 8), ('Helsinki', 60.17, 24.94, 7), ('Reykjavík', 64.15, -21.94, 8), ('Mosca', 55.75, 37.62, 9), ('Kiev', 50.45, 30.52, 8),
          ('Atene', 37.98, 23.73, 8), ('Istanbul', 41.01, 28.98, 8), ('Bucarest', 44.43, 26.1, 7), ('Belgrado', 44.79, 20.45, 6), ('Zurigo', 47.38, 8.54, 5), ('Barcellona', 41.39, 2.17, 6), ('Marsiglia', 43.3, 5.37, 4),
          ('Bruxelles', 50.85, 4.35, 6), ('Amsterdam', 52.37, 4.9, 5), ('Copenaghen', 55.68, 12.57, 6), ('Monaco', 48.14, 11.58, 5), ('Praga', 50.08, 14.44, 5), ('Budapest', 47.5, 19.04, 5), ('Zagabria', 45.81, 15.98, 4),
          ('Tunisi', 36.8, 10.18, 7), ('Algeri', 36.75, 3.06, 7), ('Tripoli', 32.89, 13.19, 6), ('Il Cairo', 30.04, 31.24, 9), ('Rabat', 34.02, -6.84, 6), ('Casablanca', 33.57, -7.59, 7), ('Marrakech', 31.63, -8.0, 5),
          ('Ankara', 39.93, 32.86, 6), ('Tel Aviv', 32.08, 34.78, 5), ('Riad', 24.71, 46.68, 8), ('Teheran', 35.69, 51.39, 8), ('Baghdad', 33.31, 44.37, 7), ('Dubai', 25.2, 55.27, 7),
          ('New York', 40.71, -74.01, 10), ('Washington', 38.9, -77.04, 7), ('Chicago', 41.88, -87.63, 8), ('Los Angeles', 34.05, -118.24, 9), ('San Francisco', 37.77, -122.42, 6), ('Seattle', 47.61, -122.33, 6),
          ('Denver', 39.74, -104.99, 6), ('Dallas', 32.78, -96.8, 7), ('Miami', 25.76, -80.19, 7), ('Atlanta', 33.75, -84.39, 6), ('Toronto', 43.65, -79.38, 8), ('Montréal', 45.5, -73.57, 6), ('Vancouver', 49.28, -123.12, 6),
          ('Winnipeg', 49.9, -97.14, 5), ('Città del Messico', 19.43, -99.13, 9), ('L\'Avana', 23.11, -82.37, 6), ('Bogotà', 4.71, -74.07, 8), ('Lima', -12.05, -77.04, 8), ('Santiago', -33.45, -70.67, 8),
          ('Buenos Aires', -34.6, -58.38, 9), ('San Paolo', -23.55, -46.63, 9), ('Rio de Janeiro', -22.91, -43.17, 7), ('Brasilia', -15.79, -47.88, 6), ('Caracas', 10.48, -66.9, 6), ('Manaus', -3.12, -60.02, 5),
          ('Dakar', 14.72, -17.47, 7), ('Lagos', 6.52, 3.38, 8), ('Kinshasa', -4.44, 15.27, 8), ('Nairobi', -1.29, 36.82, 8), ('Addis Abeba', 9.03, 38.74, 7), ('Johannesburg', -26.2, 28.05, 8), ('Città del Capo', -33.92, 18.42, 7),
          ('Luanda', -8.84, 13.23, 6), ('Antananarivo', -18.88, 47.51, 7), ('Port Louis', -20.16, 57.5, 5), ('Khartum', 15.5, 32.56, 6), ('Delhi', 28.61, 77.21, 9), ('Mumbai', 19.08, 72.88, 9), ('Calcutta', 22.57, 88.36, 7),
          ('Chennai', 13.08, 80.27, 6), ('Karachi', 24.86, 67.0, 7), ('Dacca', 23.81, 90.41, 7), ('Colombo', 6.93, 79.86, 5), ('Kathmandu', 27.72, 85.32, 5), ('Pechino', 39.9, 116.4, 9), ('Shanghai', 31.23, 121.47, 9),
          ('Hong Kong', 22.32, 114.17, 7), ('Tokyo', 35.68, 139.69, 10), ('Seul', 37.57, 126.98, 8), ('Ulan Bator', 47.89, 106.91, 6), ('Bangkok', 13.76, 100.5, 8), ('Singapore', 1.35, 103.82, 8), ('Giacarta', -6.21, 106.85, 8),
          ('Manila', 14.6, 120.98, 8), ('Hanoi', 21.03, 105.85, 6), ('Novosibirsk', 55.01, 82.93, 6), ('Astana', 51.17, 71.43, 6), ('Tashkent', 41.3, 69.24, 6), ('Jakutsk', 62.03, 129.73, 5), ('Sydney', -33.87, 151.21, 9),
          ('Melbourne', -37.81, 144.96, 7), ('Perth', -31.95, 115.86, 7), ('Brisbane', -27.47, 153.03, 6), ('Darwin', -12.46, 130.84, 5), ('Auckland', -36.85, 174.76, 7), ('Honolulu', 21.31, -157.86, 7), ('Anchorage', 61.22, -149.9, 6),
          ('Suva', -18.14, 178.44, 5), ('Papeete', -17.54, -149.57, 5)]
def world_towns(ax, box, px, keep=4, limit=16, dateline=False, boxed=True):
    """the cities of CITIES inside the box, at most `limit`, those with rank >= keep (zoomed areas pass a lower rank);
    boxed: none under the title box (top left), the legend (bottom left) and the credits (bottom)"""
    lo0, lo1, la0, la1 = box; fx = lambda p: lo0 + (lo1 - lo0) * p / px[0]; fy = lambda p: la0 + (la1 - la0) * p / px[1]
    avoid = [(lo0, fy(px[1] - 92), fx(620), la1), (lo0, la0, fx(380), fy(175)), (lo0, la0, lo1, fy(26))] if boxed else []
    C = [(n, la, lo + (360 if dateline and lo < 0 else 0), r, r >= 9) for n, la, lo, r in CITIES if r >= keep]
    C = sorted([c for c in C if lo0 < c[2] < lo1 and la0 < c[1] < la1 and not any(u[0] < c[2] < u[2] and u[1] < c[1] < u[3] for u in avoid)], key=lambda c: -c[3])[:limit]
    towns(ax, C, box, px, size=(8.5, 8), inside=True, avoid=avoid)

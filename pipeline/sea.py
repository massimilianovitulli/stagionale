"""Sea maps: sea-surface temperature and its anomaly (NOAA OISST v2.1, via ERDDAP) and wave forecast for the next
7 days (Open-Meteo Marine API: ECMWF WAM and other wave models). Writes grid/sea_<layer>_<region>_<i>.png and data/sea.json."""
import os, json, csv, io, datetime as dt, urllib.parse, numpy as np
from PIL import Image
import fetch as F
import core as C
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
GRID = os.path.join(ROOT, 'grid'); OUT = os.path.join(ROOT, 'data', 'sea.json')
MARINE = 'https://marine-api.open-meteo.com/v1/marine'
ERDDAP = 'https://coastwatch.pfeg.noaa.gov/erddap/griddap/ncdcOisst21Agg_LonPM180.csv'
LAY = {'sst': (0.0, 32.0), 'ssta': (-5.0, 5.0), 'wave': (0.0, 9.0), 'wper': (0.0, 16.0)}
def log(*a): print('[sea]', *a, flush=True)

def sea_points():
    pts = []
    def add(x0, x1, y0, y1, s):
        for x in np.arange(x0, x1 + 1e-6, s):
            for y in np.arange(y0, y1 + 1e-6, s):
                i, j = C.cell(y, x)
                if 0 <= i < C.LAND.shape[0] and 0 <= j < C.LAND.shape[1] and not C.LAND[i, j]: pts.append((round(float(x), 2), round(float(y), 2)))
    add(6.5, 19.5, 36.5, 45.5, 0.5)                                  # Italian seas
    add(-6, 37, 30.5, 46, 1.0)                                       # Mediterranean
    add(-25, 45, 33, 72, 2.5)                                        # rest of Europe
    return sorted(set(pts))

def field(xs, ys, v):
    ok = np.isfinite(v)
    if ok.sum() < 10: return None
    f = C.interp_points(list(np.array(xs)[ok]), list(np.array(ys)[ok]), np.array(v)[ok])
    f[C.LAND] = np.nan; return f
def save(f, layer, idx):
    lo, hi = LAY[layer]
    for r in C.REG:
        m = C.crop(np.isfinite(f).astype(float), r); a = C.crop(np.nan_to_num(f), r) / np.maximum(m, 1e-6)
        e = (1 + np.round((np.clip(a, lo, hi) - lo) / (hi - lo) * 253)).astype(np.uint8); e[m < 0.5] = 0
        Image.fromarray(e, 'L').save(os.path.join(GRID, f'sea_{layer}_{r}_{idx}.png'))

ERDB = 'https://coastwatch.pfeg.noaa.gov/erddap/griddap/'
def _rows(ds, lon0, lon1):
    q = '{v}[(last)][(0.0)][(30.0):2:(72.0)][(%s):2:(%s)]' % (lon0, lon1)
    txt = F.get(ERDB + ds + '.csv?' + ','.join(q.format(v=v) for v in ('sst', 'anom')), tries=2, timeout=180).decode()
    return list(csv.reader(io.StringIO(txt)))[2:]
def oisst():
    rows = None
    for ds, parts in (('ncdcOisst21NrtAgg_LonPM180', [(-25.0, 45.0)]), ('ncdcOisst21NrtAgg', [(335.0, 359.875), (0.125, 45.0)]), ('ncdcOisst21Agg', [(335.0, 359.875), (0.125, 45.0)])):
        try: rows = [r for a, b in parts for r in _rows(ds, a, b)]; log('OISST da', ds); break
        except Exception as e: log('OISST', ds, 'non disponibile:', str(e)[:120])
    if not rows: raise RuntimeError('nessun dataset OISST raggiungibile')
    t = rows[0][0][:10]; xs, ys, sst, an = [], [], [], []
    for r in rows:
        try:
            y, x = float(r[2]), float(r[3]); x = x - 360 if x > 180 else x
            s_ = float(r[4]) if r[4] not in ('', 'NaN') else np.nan; a_ = float(r[5]) if r[5] not in ('', 'NaN') else np.nan
        except Exception: continue
        if np.isfinite(s_): xs.append(x); ys.append(y); sst.append(s_); an.append(a_)
    log('OISST', t, len(xs), 'punti'); return t, xs, ys, np.array(sst), np.array(an)

def run(today):
    out = {'updated': today.isoformat(), 'layers': {}, 'arrows': [], 'credits': []}
    try:
        t, xs, ys, sst, an = oisst()
        f = field(xs, ys, sst); save(f, 'sst', 0)
        f = field(xs, ys, an); save(f, 'ssta', 0)
        out['layers']['sst'] = {'n': 1, 'labels': [t], 'lo': LAY['sst'][0], 'hi': LAY['sst'][1]}
        out['layers']['ssta'] = {'n': 1, 'labels': [t], 'lo': LAY['ssta'][0], 'hi': LAY['ssta'][1]}
        out['credits'].append('Temperatura del mare: NOAA OISST v2.1 (dominio pubblico), via ERDDAP NOAA CoastWatch')
    except Exception as e: log('OISST non disponibile:', str(e)[:200])
    try:
        pts = sea_points(); log('punti mare', len(pts))
        res = F.om_points(MARINE, pts, {'daily': 'wave_height_max,wave_direction_dominant,wave_period_max', 'forecast_days': 7, 'timezone': 'Europe/Rome'}, weight=1.0)
        days = res[0]['daily']['time']; H = np.full((len(pts), 7), np.nan); Dd = np.full((len(pts), 7), np.nan); Pp = np.full((len(pts), 7), np.nan)
        for i, r in enumerate(res):
            d = r.get('daily', {})
            for k in range(min(7, len(d.get('time', [])))):
                h, dd, pp = d['wave_height_max'][k], d['wave_direction_dominant'][k], d['wave_period_max'][k]
                if h is not None: H[i, k] = h
                if dd is not None: Dd[i, k] = dd
                if pp is not None: Pp[i, k] = pp
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        for k in range(7):
            f = field(xs, ys, H[:, k]); save(f, 'wave', k)
            f = field(xs, ys, Pp[:, k]); save(f, 'wper', k)
        out['layers']['wave'] = {'n': 7, 'labels': days[:7], 'lo': LAY['wave'][0], 'hi': LAY['wave'][1]}
        out['layers']['wper'] = {'n': 7, 'labels': days[:7], 'lo': LAY['wper'][0], 'hi': LAY['wper'][1]}
        out['arrows'] = [[p[0], p[1], [None if not np.isfinite(Dd[i, k]) else int(Dd[i, k]) for k in range(7)], [None if not np.isfinite(H[i, k]) else round(float(H[i, k]), 1) for k in range(7)]]
                         for i, p in enumerate(pts) if (abs(p[0] * 2 - round(p[0] * 2)) < 1e-6 and abs(p[1] - round(p[1])) < 1e-6) or abs(p[0] % 2.5) < 1e-6]
        out['credits'].append('Moto ondoso: Open-Meteo Marine API (modelli ECMWF WAM, Météo-France MFWAM, DWD EWAM; CC BY 4.0)')
        log('onde ok', days[0], '…', days[-1])
    except Exception as e: log('onde non disponibili:', str(e)[:200])
    if out['layers']: json.dump(out, open(OUT, 'w'), ensure_ascii=False, separators=(',', ':'))
    return out

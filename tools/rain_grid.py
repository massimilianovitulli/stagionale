"""Hourly rain and snow grids for the travel map ("Meteo in viaggio"): the values, not the colours, so the app can paint
the rain of one precise moment and move it together with the car.
  REGION=it  ICON-2I (ItaliaMeteo-ARPAE, about 2.2 km, CC BY 4.0), every hour up to the end of the run (+72 h)
  REGION=eu  ICON-EU (Deutscher Wetterdienst, 0.0625 degrees, about 7 km), every hour up to +72 h
Writes OUT/<region>/<YYYYMMDDHH>.png (one per hour, named by the UTC hour at which the hour of rain ends) and OUT/<region>/index.json;
published on the branch 'raingrid' (it/ and eu/ side by side). Each PNG is RGB on a regular lon/lat grid, north at the top:
  R = precipitation that falls as rain in that hour (mm/h), G = snow (mm/h of water, about cm/h of fresh snow), B = 255 outside the model domain
  R and G on the logarithmic scale of the radar frames (tools/radar.py): 0 = dry, 1..254 = round(1 + 253 * log1p(v) / log1p(rmax))
A region is replaced only when a new run decodes well: a failed download or a missing hour leaves the previous files in place.
Usage: REGION=it|eu python tools/rain_grid.py OUTDIR [--test]"""
import os, sys, json, shutil, datetime as dt
import numpy as np
OUT = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('--') else '/tmp/raingrid'; TEST = '--test' in sys.argv
REGION = os.environ.get('REGION', 'it')
RMAX = 150.0          # mm/h, as in tools/radar.py
DRY = 0.05            # below this an hour counts as dry
MIN_HOURS = 24        # fewer hours than this is not a usable run: keep the previous one
CONF = {'it': dict(model='ICON-2I', res='2,2 km', box=(5.0, 20.0, 35.0, 48.0), hours=72, credit='ICON-2I · ItaliaMeteo-ARPAE (CC BY 4.0)'),
        'eu': dict(model='ICON-EU', res='7 km', box=(-25.0, 36.0, 29.5, 71.5), hours=72, credit='ICON-EU · Datenbasis: Deutscher Wetterdienst (CC BY 4.0)')}
def log(*a): print(f'[rain_grid {REGION}]', *a, flush=True)

def enc(v):
    """mm/h -> byte on the radar scale (0 dry, 1..254)"""
    v = np.nan_to_num(v, nan=0.0)
    b = np.round(1 + 253 * np.log1p(np.clip(v, 0, RMAX)) / np.log1p(RMAX))
    return np.where(v < DRY, 0, np.clip(b, 1, 254)).astype(np.uint8)
def dec(b):
    b = b.astype(np.float32); v = np.expm1((b - 1) / 253 * np.log1p(RMAX)); v[b == 0] = 0; return v

def hourly(acc):
    """{hour: accumulated-from-the-start field} -> {hour: what fell in the hour that ends there}.
    Only hours whose previous hour is there too; a field that restarts from zero (accumulation reset) is taken as it is; never negative."""
    out = {}
    for h in sorted(acc):
        if h == 0 or (h - 1) not in acc: continue
        a, b = acc[h - 1], acc[h]; d = b - a
        reset = np.nan_to_num(d, nan=0.0) < -0.05          # less than the hour before: the counter restarted
        d = np.where(reset, b, d); d = np.where(np.isfinite(d), np.maximum(d, 0), np.nan)
        out[h] = d.astype(np.float32)
    return out

def crop(lat, lon, box):
    """index ranges of a regular grid (lat ascending) inside the box"""
    lo0, lo1, la0, la1 = box
    i0, i1 = np.searchsorted(lat, la0), np.searchsorted(lat, la1, side='right'); j0, j1 = np.searchsorted(lon, lo0), np.searchsorted(lon, lo1, side='right')
    return slice(i0, i1), slice(j0, j1)

def write(run, lat, lon, tot, snow, conf, out_dir):
    """lat ascending, lon ascending (1-D, regular); tot/snow = {hour: hourly field}. Writes into a new folder and swaps it in only if it is good."""
    from PIL import Image
    si, sj = crop(lat, lon, conf['box']); la, lo = lat[si], lon[sj]
    if la.size < 10 or lo.size < 10: log('griglia fuori dal riquadro: lascio i dati di prima'); return False
    new = out_dir.rstrip('/') + '.new'; shutil.rmtree(new, ignore_errors=True); os.makedirs(new)
    hours, size, mx = [], 0, 0.0
    for h in sorted(tot):
        t = tot[h][si, sj]; s = snow[h][si, sj] if h in snow else np.zeros_like(t)
        outside = ~np.isfinite(t); s = np.minimum(np.nan_to_num(s, nan=0.0), np.nan_to_num(t, nan=0.0)); r = np.nan_to_num(t, nan=0.0) - s   # rain = total minus the part that falls as snow
        rgb = np.zeros(t.shape + (3,), np.uint8); rgb[..., 0] = enc(r); rgb[..., 1] = enc(s); rgb[outside] = (0, 0, 255)
        valid = run + dt.timedelta(hours=h); fn = os.path.join(new, f'{valid:%Y%m%d%H}.png')
        Image.fromarray(rgb[::-1], 'RGB').save(fn, optimize=True)      # north at the top
        hours.append(int(valid.replace(tzinfo=dt.timezone.utc).timestamp() * 1000)); size += os.path.getsize(fn); mx = max(mx, float(np.nanmax(np.nan_to_num(t))))
    if len(hours) < MIN_HOURS: log(f'solo {len(hours)} ore leggibili: lascio i dati di prima'); shutil.rmtree(new, ignore_errors=True); return False
    json.dump({'v': 1, 'region': REGION, 'model': conf['model'], 'res': conf['res'], 'run': run.strftime('%Y-%m-%dT%HZ'), 'credit': conf['credit'],
               'box': [round(float(lo[0]), 5), round(float(la[-1]), 5), round(float(lo[-1]), 5), round(float(la[0]), 5)],     # centres of the corner cells: west, north, east, south
               'step': [round(float(lo[1] - lo[0]), 6), round(float(la[1] - la[0]), 6)], 'size': [int(lo.size), int(la.size)], 'hours': hours, 'rmax': RMAX, 'dry': DRY,
               'enc': 'R rain, G snow (mm/h): 0 dry, 1..254 = round(1 + 253*log1p(v)/log1p(rmax)); B 255 = outside the domain; file = UTC hour at which the hour ends',
               'max': round(mx, 1), 'bytes': size}, open(os.path.join(new, 'index.json'), 'w'))
    shutil.rmtree(out_dir, ignore_errors=True); os.replace(new, out_dir)
    log(f'corsa {run:%Y-%m-%d %H}Z: {len(hours)} ore, griglia {lo.size}x{la.size}, {size / 1e6:.2f} MB, massimo {mx:.1f} mm/h'); return True

def regular(lat, lon, F, box, step):
    """fields on a rotated or curvilinear grid (2-D lat/lon) onto a regular lon/lat grid of the same spacing, nearest cell; outside the domain = NaN"""
    from scipy.spatial import cKDTree
    tla = np.arange(box[2], box[3] + step / 2, step); tlo = np.arange(box[0], box[1] + step / 2, step); k = np.cos(np.radians(42))
    tr = cKDTree(np.stack([lat.ravel(), lon.ravel() * k], -1)); LA, LO = np.meshgrid(tla, tlo, indexing='ij')
    d, ix = tr.query(np.stack([LA.ravel(), LO.ravel() * k], -1)); far = d > step * 1.5
    def g(a):
        o = a.ravel()[ix].astype(np.float32); o[far] = np.nan; return o.reshape(LA.shape)
    return tla, tlo, {n: {h: g(a) for h, a in D.items()} for n, D in F.items()}

def old_run(d):
    try: return json.load(open(os.path.join(d, 'index.json'))).get('run')
    except Exception: return None

def italy(out_dir):
    """ICON-2I: one GRIB per parameter with all the steps, read with the helpers of the MV Deep maps"""
    sys.argv = [sys.argv[0], '/tmp/rg_unused']       # the imported tools read their output folder from the command line
    import mvdeep as MVD
    DS = 'ICON-2I_SURFACE_PRESSURE_LEVELS'; conf = CONF['it']
    for r in reversed(MVD.runs_of(DS)[-3:]):
        run = dt.datetime.strptime(r, '%Y%m%d%H')
        if old_run(out_dir) == run.strftime('%Y-%m-%dT%HZ') and not os.environ.get('FORCE'): log('già aggiornata alla corsa', r); return
        try:
            lat, lon, P = MVD.fetch(DS, r, 'TOT_PREC')
            P = {h: np.where(v > 9000, np.nan, v) for h, v in P.items()}     # a 'missing' code read as a number (no rain total gets there) is outside the domain
            if max(P) < conf['hours']: log('corsa', r, 'non ancora completa (ultimo passo', max(P), ')'); continue
            S = {}
            for nm in ('SNOW_GSP', 'SNOW_CON'):
                try:
                    _, _, a = MVD.fetch(DS, r, nm)
                    for h, v in a.items(): S[h] = S.get(h, 0) + np.nan_to_num(v)
                except Exception as e: log('neve', nm, 'non letta:', str(e)[:100])
            F = {'p': hourly(P), 's': hourly(S) if S else {}}
            if lat.ndim == 2: lat, lon, F = regular(lat, lon, F, conf['box'], 0.02)
            elif lat[0] > lat[-1]: lat = lat[::-1]; F = {n: {h: a[::-1] for h, a in D.items()} for n, D in F.items()}
            if write(run, lat, lon, F['p'], F['s'], conf, out_dir): return
        except SystemExit as e: log(str(e)); return
        except Exception as e: log('corsa', r, 'non leggibile:', str(e)[:150])
    log('nessuna corsa nuova: restano i dati di prima')

def europe(out_dir):
    """ICON-EU: one file per parameter and hour on the native triangles, read with the helpers of the ICON-EU maps and put on a 0.0625 degree grid"""
    os.environ['MODEL'] = 'eu'; sys.argv = [sys.argv[0], '/tmp/rg_unused']
    import icon_d2 as D2
    conf = CONF['eu']; b = conf['box']; D2.LAT = np.arange(b[2], b[3] + 1e-9, 0.0625); D2.LON = np.arange(b[0], b[1] + 1e-9, 0.0625); D2._IDX = None
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None, minute=0, second=0, microsecond=0)
    cand = [(now - dt.timedelta(hours=h)).replace(hour=(now - dt.timedelta(hours=h)).hour // 6 * 6) for h in (2, 8, 14, 20)]
    run = next((r for r in cand if D2.get(D2.url(r, 'tot_prec', conf['hours']), timeout=60, tries=1) is not None), None)
    if run is None: log('nessuna corsa completa: restano i dati di prima'); return
    if old_run(out_dir) == run.strftime('%Y-%m-%dT%HZ') and not os.environ.get('FORCE'): log('già aggiornata alla corsa', run); return
    D2.RUN = run; P, S = {}, {}
    for h in range(0, conf['hours'] + 1):
        try:
            if h == 0: continue
            r = D2.field(run, 'tot_prec', h)
            if r is None: log('manca tot_prec', h); continue      # a missing hour: the hours next to it are simply not written
            P[h] = r[2]; sn = [D2.field(run, v, h) for v in ('snow_gsp', 'snow_con')]
            S[h] = sum(np.nan_to_num(x[2]) for x in sn if x is not None) if any(x is not None for x in sn) else np.zeros_like(r[2])
        except SystemExit as e: log(str(e)); return
        except Exception as e: log('ora', h, 'non letta:', str(e)[:120])
    if not P: log('niente di leggibile: restano i dati di prima'); return
    z = np.zeros_like(next(iter(P.values()))); P[0] = z; S[0] = z
    write(run, D2.LAT, D2.LON, hourly(P), hourly(S), conf, out_dir)

def synthetic(out_dir):
    """--test: a field with fine structure and a known place, to check the encoding, the size of the files and the app's map layer"""
    conf = CONF[REGION]; b = conf['box']; st = 0.02 if REGION == 'it' else 0.0625
    lat = np.arange(b[2] - 1, b[3] + 1, st); lon = np.arange(b[0] - 1, b[1] + 1, st); LO, LA = np.meshgrid(lon, lat)
    run = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None, minute=0, second=0, microsecond=0) - dt.timedelta(hours=3); rng = np.random.default_rng(1); P, S = {0: np.zeros(LO.shape, np.float32)}, {0: np.zeros(LO.shape, np.float32)}
    cells = [(rng.uniform(b[0], b[1]), rng.uniform(b[2], b[3]), rng.uniform(0.05, 0.6), rng.uniform(1, 30)) for _ in range(60 if REGION == 'it' else 200)]
    for h in range(1, conf['hours'] + 1):
        x = 8.0 + 0.16 * h                                              # a front that moves east 0.16 degrees per hour, with fine bands inside
        f = 6 * np.exp(-((LO - x - 0.25 * (LA - 42)) ** 2) / 0.18) * (1 + 0.6 * np.sin(LA * 40) * np.sin(LO * 31)) * (LA > 37) * (LA < 47)
        for cx, cy, w, a in cells: f += a * np.exp(-(((LO - cx - 0.05 * h) ** 2 + (LA - cy) ** 2) / (w * w * 0.05))) * (0.5 + 0.5 * np.sin(h / 3 + cx))
        f += 25 * np.exp(-(((LO - 16.60) ** 2 + (LA - 40.67) ** 2) / 0.0008))           # a sharp cell fixed over Matera (16.60 E, 40.67 N): the known place
        f = np.maximum(f, 0).astype(np.float32); sn = np.where(LA > 45.6, f, 0).astype(np.float32)   # snow north of 45.6 N
        if REGION == 'it': f[(LO + LA) < 42.5] = np.nan; sn[(LO + LA) < 42.5] = 0                # a corner outside the domain, as on the rotated grid
        P[h] = P[h - 1] + np.nan_to_num(f) + np.where(np.isfinite(f), 0, np.nan); S[h] = S[h - 1] + sn
    if os.environ.get('RESET'): P = {h: (a - P[36] if h >= 37 else a) for h, a in P.items()}; S = {h: (a - S[36] if h >= 37 else a) for h, a in S.items()}
    if os.environ.get('DROP'): [P.pop(int(h), None) for h in os.environ['DROP'].split(',')]
    write(run, lat, lon, hourly(P), hourly(S), conf, out_dir)

def main():
    d = os.path.join(OUT, REGION); os.makedirs(OUT, exist_ok=True)
    if TEST: synthetic(d)
    elif REGION == 'eu': europe(d)
    else: italy(d)
if __name__ == '__main__':
    try: main()
    except Exception as e: log('non completato, restano i dati di prima:', repr(e)[:300])   # never leave the branch half written

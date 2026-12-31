"""Storms over the Po valley, hour by hour for the next 48 hours: ICON-D2 (Deutscher Wetterdienst, 2.2 km, CC BY 4.0) as a map of MV Deep, like the past events of tools/casi.py (app: fc3.js, F3.caso = 'tempeste').
Beside wind, gusts, rain, clouds and temperature: thickness of the clouds (CLDEPTH from their base), points of lightning (LPI_MAX) and the cores of strong and rotating convection (W_CTMAX, UH_MAX), with the way they go.
python tools/tempeste.py OUT"""
import os, sys, json, time, math, datetime as dt, concurrent.futures as cf
import numpy as np
from scipy import ndimage
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import fc3, fcw, fchd, types
sys.modules.setdefault('omfiles', types.SimpleNamespace(OmFileReader=None)); sys.modules.setdefault('fsspec', types.SimpleNamespace(filesystem=lambda *a, **k: None))      # tools/casi.py asks for them only to read the archive
import casi
class Po(fchd.Dach):
    st, box = .02, (6.2, 14.62, 43.2, 47.22)
    V = {'t': 'T_2M', 'u': 'U_10M', 'v': 'V_10M', 'g': 'VMAX_10M', 'r': 'TOT_PREC', 's': 'SNOW_GSP', 'l': 'CLCL', 'm': 'CLCM', 'k': 'CLCH', 'q': 'CLCT', 'z': 'HZEROCL', 'cp': 'CAPE_ML', 'li': 'LPI_MAX', 'uh': 'UH_MAX', 'w': 'W_CTMAX', 'vo': 'VORW_CTMAX', 'cd': 'CLDEPTH', 'ce': 'CEILING'}
def main(out):
    o = f'{out}/tempeste'; os.makedirs(o, exist_ok=True); fc3.OUT = fcw.OUT = o; now = dt.datetime.now(dt.timezone.utc); m = Po(); run = None
    for bk in range(2, 20):
        r = (now - dt.timedelta(hours=bk)).replace(minute=0, second=0, microsecond=0)
        if r.hour % 3 == 0 and m.run_ok(r): run = r; break
    if not run: print('nessuna corsa'); return False
    try:
        if json.load(open(o + '/index.json')).get('run') == f'{run:%Y%m%d%H}': print('gia fatta', run); return True
    except Exception: pass
    m.run = run; m.prep([]); B = [m.box[0], m.box[2], float(m.LON[-1]), float(m.LAT[-1])]; st = m.st; la0 = (B[1] + B[3]) / 2; has, ev, ST = {}, {}, {}; h0 = max(1, int((now - run).total_seconds() // 3600)); ok = m.ok
    e = 12; edge = np.minimum(np.minimum(np.arange(ok.shape[0])[:, None], np.arange(ok.shape[0])[::-1, None]), np.minimum(np.arange(ok.shape[1]), np.arange(ok.shape[1])[::-1])); fcw.pack('mask', (np.where(ndimage.binary_erosion(ok, iterations=3, border_value=1), np.clip((edge + 1) / e, 0, 1), 0) * 254)[::-1])
    for h in range(h0, 49):
        with cf.ThreadPoolExecutor(8) as ex: D = dict(zip(m.V, ex.map(lambda k: m.one(k, h), m.V)))
        a0 = {k: m.one(k, h - 1) if h > 1 else 0 for k in 'rs'}; m.C = {k: v for k, v in m.C.items() if k[1] >= h or k[0] == 'hs'}
        if any(D[k] is None for k in ('t', 'u', 'v')): print('manca', h); continue
        t = run + dt.timedelta(hours=h); n = f'{t:%Y%m%d%H}'; T = D['t'] - 273.15; L, X = {'t': T}, {}; r = np.clip(np.nan_to_num(D['r'] - a0['r']), 0, None) if D['r'] is not None and a0['r'] is not None else None
        if r is not None: sn = np.minimum(np.clip(np.nan_to_num(D['s'] - a0['s']), 0, None), r) if D['s'] is not None and a0['s'] is not None else 0 * r; X['r'] = fcw.rgbr(150)(r, sn, 0 * r, (T < .8).astype(np.float32)); L['n'] = fc3.fresh(sn, np.minimum(np.nan_to_num(T), 0))
        if D['g'] is not None: L['g'] = D['g'] * 3.6
        for k in 'lmkq':
            if D[k] is not None: X[k] = np.clip(D[k], 0, 100) * 2.54
        if D['z'] is not None: X['z'] = np.clip(np.nan_to_num(D['z']), 0, 6000) / 24
        X['i'] = (fcw.chill(T, np.hypot(D['u'], D['v'])) + 80) * 2; X['v'] = np.concatenate([D['v'] * 2 + 128, D['u'] * 2 + 128])
        if D['cd'] is not None and D['ce'] is not None:      # thickness: CLDEPTH is the depth of the clouds in pressure, 1 = 700 hPa; the base is the ceiling
            b = np.clip(D['ce'], 0, 16000); p0 = 1013 * np.exp(-b / 8000); p1 = np.clip(p0 - 700 * np.clip(np.nan_to_num(D['cd']), 0, 1), 150, None); X['c'] = np.where(D['ce'] < 9000, np.clip(8 * np.log(p0 / np.minimum(p0, p1)), 0, 16), 0) * 15
        if D['cp'] is not None and D['li'] is not None: X['e'] = fchd.hailrisk(D['cp'], D['li'], D['z'], st) * 80
        has[n] = fc3.regional('', n, L, X); E = {}; ln = casi.ridges(D['u'], D['v'], st, la0)
        if ln: E['c'] = [[[round(B[0] + a * st, 2), round(B[1] + b * st, 2)] for a, b in q] for q in ln]
        P = [(a, b, 2) for a, b, _ in casi.spots(np.nan_to_num(D['li']), 2., 8, 60)] if D['li'] is not None else []
        if D['cp'] is not None and r is not None: P += [(a, b, 1) for a, b, _ in casi.spots(np.where(r >= 1.2, np.nan_to_num(D['cp']), 0), 250., 8, 60) if not any(abs(a - c) + abs(b - d) < 16 for c, d, _ in P)]
        if P: E['p'] = [[round(B[0] + b * st, 2), round(B[1] + a * st, 2), c] for a, b, c in P]
        if D['g'] is not None: E['g'] = [[round(B[0] + b * st, 2), round(B[1] + a * st, 2), int(round(c))] for a, b, c in casi.spots(ndimage.uniform_filter(np.nan_to_num(L['g']), 3), 60., 18, 26)]
        if D['w'] is not None and r is not None: ST[n] = casi.cores(D['w'], D['vo'] if D['vo'] is not None else 0 * T, D['uh'] if D['uh'] is not None else 0 * T, r, st, la0)
        if E: ev[n] = E
    for n, q in casi.follow(ST, st, B).items():
        if q: ev.setdefault(n, {})['x'] = q
    for f in os.listdir(o):
        if f[1:11].isdigit() and (f[1:11] not in has or f[0] not in has[f[1:11]]): os.remove(f'{o}/{f}')
    json.dump({'v': 2, 'made': int(time.time() * 1000), 'msk': 'mask', 'run': f'{run:%Y%m%d%H}', 'src': 'ICON-D2 · DWD', 'km': 2, 'dh': 1, 'live': 1, 'box': [6.4, 43.6, 14.2, 46.9], 'g': [round(B[0] - st / 2, 4), round(m.LON.size * st, 4), round(B[3] + st / 2, 4), round(m.LAT.size * st, 4)], 'w': m.LON.size, 'h': m.LAT.size, 'has': has, 'ev': ev}, open(o + '/index.json', 'w'), separators=(',', ':'))
    print('fatto', len(has), 'ore', next(iter(has.values())), round(sum(os.path.getsize(f'{o}/{f}') for f in os.listdir(o)) / 1e6, 1), 'MB, nuclei', sum(len(v) for v in ST.values())); return len(has) > 12
if __name__ == '__main__': sys.exit(0 if main(sys.argv[1]) else 1)

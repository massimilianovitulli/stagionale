"""Second part of the archive, for the map "Storico" (branch 'storico2'): temperature and its anomaly, days of frost, tropical nights, days of rain, drought, and the numbers of every year for a point.
Sources: ERA5-Land monthly means (C3S, CC BY 4.0) for temperature and drought; CPC Global Unified daily minimum temperature and precipitation at 0.5 degrees (NOAA CPC/PSL, public domain) for the counts of days; CHELSA (CC0) for the detail on the relief.
  temp FILE years...      monthly mean temperature of the years (mean, count), as storico.py months
  minime FILE years...    monthly means of the daily minimum of CPC (sum, count)
  giorni FILE DIR years...    days of frost, tropical nights and days of rain by month on the fine grids (sum of the years); DIR = the files of 'minime'
  disegna DIR OUT year    the maps of one year (0000 = the mean) and its numbers for the points
  unisci DIR OUT          index and files of the points
  prova year              counts against the stations of GHCN-Daily (prints only)
Layers: t mean temperature (as in fcw), a anomaly (code 128 + 12 per degree), g frost, n tropical nights, d rainy days (1 + 8 per day in a month, 1 + 253/366 per day in a year), 3 6 q = precipitation of the last 3, 6, 12 months in percent of the mean (1 + 253/300 per point)"""
import os, sys, json, time, calendar, datetime as dt, gzip
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import fcw, storico as S
from storico import log, FG
def get(u, p):
    import urllib.request, shutil
    for k in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Foreclime (foreclime.com)'}), timeout=300) as r, open(p, 'wb') as f: shutil.copyfileobj(r, f, 1 << 20)
            return p
        except Exception as e: log(u, repr(e)[:150]); time.sleep(30 * (k + 1))
    raise SystemExit('non scaricato ' + u)
# ---- temperature
def temp(out, years):
    import cdsapi, eccodes
    A = {}; N = 0; now = dt.date.today()
    for y in years:
        last = 12 if y < now.year else now.month - 1; c = cdsapi.Client(url='https://cds.climate.copernicus.eu/api', key=os.environ['CDSAPI_KEY'], quiet=True); p = f'/tmp/t2_{y}.grib'
        while last > 0:
            ok = False
            for k in range(8):
                try: c.retrieve('reanalysis-era5-land-monthly-means', {'product_type': ['monthly_averaged_reanalysis'], 'variable': ['2m_temperature'], 'year': [str(y)], 'month': [f'{m:02d}' for m in range(1, last + 1)], 'time': ['00:00'], 'data_format': 'grib', 'download_format': 'unarchived'}, p); ok = True; break
                except Exception as e:
                    s = str(e); log(y, 'tentativo', k, s[:200])
                    if y == now.year and any(w in s.lower() for w in ('no data', 'not available', 'none of the data', 'no matching')): break
                    time.sleep(90)
            if ok: break
            if y < now.year: raise SystemExit(f'{y}: non scaricato')
            last -= 1
        if not last: continue
        with open(p, 'rb') as fh:
            while True:
                g = eccodes.codes_grib_new_from_file(fh)
                if g is None: break
                q = lambda k: eccodes.codes_get(g, k); eccodes.codes_set(g, 'missingValue', 1e20); v = eccodes.codes_get_values(g).reshape(q('Nj'), q('Ni')).astype(np.float32); v[v > 1e19] = np.nan; lo = q('longitudeOfFirstGridPointInDegrees'); s = q('latitudeOfFirstGridPointInDegrees') < 0; m = int(str(q('dataDate'))[4:6]); eccodes.codes_release(g)
                A[m] = A.get(m, 0) + np.roll(v[::-1] if s else v, int(round(((lo + 180) % 360) * 10)), 1).astype(np.float64) - 273.15
        os.remove(p); N += 1; log('temperatura', y, sorted(A), round(float(np.nanmean(A[1])) / N, 2))
    np.savez_compressed(out, n=N, **{f't{m:02d}': np.round(v / max(N, 1), 2).astype(np.float32) for m, v in A.items()}); log(out, round(os.path.getsize(out) / 1e6), 'MB')
# ---- days
PSL = 'https://downloads.psl.noaa.gov/Datasets/'
def cpc(v, y):
    """daily fields of one year: (days, 360, 720), north first, from 180 W, nan where there is nothing; months of the days"""
    import netCDF4
    p = get(PSL + ('cpc_global_precip/precip' if v == 'precip' else f'cpc_global_temp/{v}') + f'.{y}.nc', f'/tmp/{v}{y}.nc'); d = netCDF4.Dataset(p); a = np.ma.filled(d[v][:].astype(np.float32), np.nan); a[(a < -900) | (a > 9e3)] = np.nan; la = d['lat'][:]; t = netCDF4.num2date(d['time'][:], d['time'].units); d.close(); os.remove(p)
    if la[0] < la[-1]: a = a[:, ::-1]
    return np.roll(a, 360, 2), np.array([x.month for x in t])
def minime(out, years):
    A = np.zeros((12, 360, 720)); N = np.zeros((12, 360, 720), np.int32)
    for y in years:
        a, mo = cpc('tmin', y); k = np.isfinite(a)
        for m in range(12): A[m] += np.where(k[mo == m + 1], a[mo == m + 1], 0).sum(0); N[m] += k[mo == m + 1].sum(0)
        log('minime', y, a.shape)
    np.savez_compressed(out, s=A.astype(np.float32), n=N)
def grid(k): b, st = FG[k]; return b[3] - (np.arange(round((b[3] - b[1]) / st)) + .5) * st, b[0] + (np.arange(round((b[2] - b[0]) / st)) + .5) * st
def pts(la, lo, st=.5):
    """indices and weights of the 4 squares of a grid (centres from 90 - st/2, -180 + st/2) around some points"""
    H, W = round(180 / st), round(360 / st); r = np.clip((90 - la) / st - .5, 0, H - 1); c = (lo + 180) / st - .5; i = np.floor(r).astype(np.int32); j = np.floor(c).astype(np.int32); a = (r - i).astype(np.float32); b = (c - j).astype(np.float32); i1 = np.minimum(i + 1, H - 1); j0, j1 = j % W, (j + 1) % W
    return [((i if u == 0 else i1) * W + (j0 if v == 0 else j1), (1 - a if u == 0 else a) * (1 - b if v == 0 else b)) for u in (0, 1) for v in (0, 1)]
at = lambda F, P: sum(F.ravel()[i] * w for i, w in P)
class Fill:
    """the empty squares take the closest one that has data"""
    def __init__(s, ok): from scipy import ndimage; s.d, (s.r, s.c) = ndimage.distance_transform_edt(~ok, return_indices=True)
    def __call__(s, v): return v[..., s.r, s.c]
def raster(v, m, k):
    f = os.path.join(os.environ.get('REL', '/tmp/rel'), f'{v}{m:02d}_{k}.npz')
    if os.path.exists(f): z = np.load(f)['a']; return np.where(z == -32768, np.nan, z / 100).astype(np.float32)
    import rasterio, rasterio.windows
    b, st = FG[k]; W, H = round((b[2] - b[0]) / st), round((b[3] - b[1]) / st)
    for q in range(6):
        try:
            with rasterio.open(f'/vsicurl/https://os.zhdk.cloud.switch.ch/chelsav2/GLOBAL/climatologies/1981-2010/{v}/CHELSA_{v}_{m:02d}_1981-2010_V.2.1.tif') as D:
                a = S.window(D, b, st, H, W); return a - 273.15 if np.nanmean(a) > 150 else a
        except Exception as e: log('CHELSA', v, m, repr(e)[:120]); time.sleep(20 * (q + 1))
    raise SystemExit('CHELSA')
def rilievo(out):
    """the two sets of CHELSA on the fine grids, once for all: tasmin, and dt = temperature minus the mean of 12 km around (what the 9 km of ERA5-Land do not see)"""
    from scipy.ndimage import gaussian_filter
    os.makedirs(out, exist_ok=True)
    for k in (0, 1):
        st = FG[k][1]; la, _ = grid(k)
        for m in range(1, 13):
            for v in ('tasmin', 'dt'):
                a = raster('tasmin' if v == 'tasmin' else 'tas', m, k)
                if v == 'dt':
                    ok = np.isfinite(a); s = 12 / 111.2 / st / 2.355; o = np.zeros_like(a)
                    for i in range(0, len(la), 100):
                        i0, i1 = max(0, i - 12), min(len(la), i + 112); e = min(len(la), i + 100); sg = (s, s / max(.15, np.cos(np.radians(la[min(len(la) - 1, i + 50)])))); f = gaussian_filter(np.where(ok[i0:i1], a[i0:i1], 0), sg, truncate=3); w = gaussian_filter(ok[i0:i1].astype(np.float32), sg, truncate=3); o[i:e] = (f / np.maximum(w, 1e-3))[i - i0:e - i0]
                    a = np.where(ok, a - o, np.nan)
                np.savez_compressed(f'{out}/{v}{m:02d}_{k}.npz', a=np.where(np.isfinite(a), np.round(a * 100), -32768).astype(np.int16))
        log('rilievo', k, round(sum(os.path.getsize(f'{out}/{f}') for f in os.listdir(out)) / 1e6), 'MB')
def blocks(f):
    """a CHELSA field of the world (0.05 degrees) averaged on the squares of CPC (0.5 degrees), the empty ones filled with the closest"""
    k = np.isfinite(f).reshape(290, 10, 720, 10).sum((1, 3)); v = np.where(np.isfinite(f), f, 0).reshape(290, 10, 720, 10).sum((1, 3)) / np.maximum(k, 1); o = np.full((360, 720), np.nan, np.float32); o[10:300] = np.where(k > 0, v, np.nan); return Fill(np.isfinite(o))(o)
def climate(d):
    s = n = 0
    for f in sorted(os.listdir(d)):
        if f.startswith('m'): z = np.load(f'{d}/{f}'); s = s + z['s'].astype(np.float64); n = n + z['n']
    ok = (n > 200).all(0); c = np.where(n > 200, s / np.maximum(n, 1), np.nan).astype(np.float32); F = Fill(ok); return F(c), ok
def giorni(out, d, years):
    C, ok = climate(d); log('clima minime, terre', round(float(ok.mean()), 3)); O = {}; T0 = {}; PP = {}; CB = {}      # PP: the points are the same in every month
    for y in years:
        a, mo = cpc('tmin', y); r, mr = cpc('precip', y)
        for v, x in (('t', a), ('p', r)):
            k = np.isfinite(x[: 200]).mean(0) > .5; x[:] = np.where(np.isfinite(x), x, Fill(k)(x))
        for m in range(1, 13):
            D = a[mo == m]; D = D[np.isfinite(D[:, ok]).mean(1) > .8] if len(D) else D; nd = calendar.monthrange(y, m)[1]
            R = r[mr == m]; R = R[np.isfinite(R[:, ok]).mean(1) > .8] if len(R) else R
            if min(len(D), len(R)) < (nd - 3 if y == dt.date.today().year else 20): log(y, m, 'giorni', len(D), len(R), 'saltato'); continue
            w = np.nanmean(np.where(np.isfinite(R), R >= 1, np.nan), 0) * nd; O[f'd{m:02d}'] = O.get(f'd{m:02d}', 0) + w.astype(np.float32)
            for k in (0, 1):
                if (m, k) not in T0:
                    f = raster('tasmin', m, k)
                    if k not in PP: la, lo = grid(k); i, j = np.nonzero(np.isfinite(f)); PP[k] = (pts(la[i], lo[j]), i, j, f.shape)
                    P, i, j, sh = PP[k]
                    if m not in CB: CB[m] = blocks(f if k == 0 else raster('tasmin', m, 0))
                    det, bias = f[i, j] - at(CB[m], P), at(CB[m], P) - at(C[m - 1], P)      # what the relief adds inside the square of CPC, and how far the climate of the square is from the one of CHELSA
                    T0[m, k] = (det + .5 * bias if k else .85 * det + .15 * bias).astype(np.float32)      # the best mix on the stations of 2022 (prova): Europe and the world
                o = T0[m, k]; P, i, j, sh = PP[k]; g = np.zeros(len(o), np.uint8); t = g.copy()
                for x in D: v = at(x, P) + o; g += v < 0; t += v >= 20
                for l, q in (('g', g), ('n', t)):
                    q = q.astype(np.float32) * nd / len(D); z = np.zeros(sh, np.float32); z[i, j] = q; n = f'{l}{m:02d}_{k}'; O[n] = O.get(n, 0) + z
            log(y, m, 'giorni', len(D), 'gelo', round(float(g.mean()), 2), 'tropicali', round(float(t.mean()), 2))
    O = {k: (np.round(v, 2).astype(np.float32) if k[0] == 'd' else np.round(v * 2).astype(np.uint16)) for k, v in O.items()}      # frost and nights in half days
    np.savez_compressed(out, n=len(years), **O); log(out, round(os.path.getsize(out) / 1e6), 'MB')
# ---- proof on the stations
def prova(y, d):
    import urllib.request
    C, ok = climate(d); a, mo = cpc('tmin', y); r, mr = cpc('precip', y); U = 'https://www.ncei.noaa.gov/pub/data/ghcn/daily/'; ST = {}
    for l in urllib.request.urlopen(U + 'ghcnd-stations.txt', timeout=300).read().decode('utf8', 'replace').splitlines(): ST[l[:11]] = [float(l[12:20]), float(l[21:30]), float(l[31:37]), {}, {}]
    get(f'{U}by_year/{y}.csv.gz', '/tmp/g.gz')
    with gzip.open('/tmp/g.gz', 'rt') as fh:
        for l in fh:
            q = l.split(',')
            if q[2] not in ('TMIN', 'PRCP') or q[5]: continue
            d_ = ST[q[0]][3 if q[2] == 'TMIN' else 4]; d_.setdefault(int(q[1][4:6]), []).append(int(q[3]) / 10)
    BX = {'Italia': (6.5, 36.5, 18.6, 47), 'Alpi': (5, 45, 16, 48), 'Europa': (-11, 36, 32, 70), 'Stati Uniti': (-125, 25, -67, 49), 'Mondo': (-180, -60, 180, 80), 'Africa': (-18, -35, 50, 36), 'Asia sud': (60, -10, 130, 35)}
    k = {'t': Fill(np.isfinite(a[:200]).mean(0) > .5), 'p': Fill(np.isfinite(r[:200]).mean(0) > .5)}; a = np.where(np.isfinite(a), a, k['t'](a)); r = np.where(np.isfinite(r), r, k['p'](r))
    ids = [v for v in ST.values() if v[3] or v[4]]; la = np.array([v[0] for v in ids]); lo = np.array([v[1] for v in ids]); P = pts(la, lo); RT = {m: raster('tasmin', m, 0) for m in range(1, 13)}; i = np.clip(((85 - la) / .05).astype(int), 0, 2899); j = np.clip(((lo + 180) / .05).astype(int), 0, 7199); row = []
    for m in range(1, 13):
        nd = calendar.monthrange(y, m)[1]; D = a[mo == m]; R = r[mr == m]; CB = blocks(RT[m]); o = RT[m][i, j] - at(C[m - 1], P); od = RT[m][i, j] - at(CB, P); T = np.array([at(x, P) for x in D]); W = np.array([at(x, P) for x in R]); W1 = at(np.nanmean(R >= 1, 0) * nd, P)
        for s, v in enumerate(ids):
            q = v[3].get(m); z = v[4].get(m)
            if q and len(q) >= nd - 2: q = np.array(q); e = nd / len(q); V = [T[:, s] + z for z in (0, o[s], od[s], od[s] + .5 * (o[s] - od[s]), .5 * od[s], .7 * od[s] + .3 * o[s] * .5)]; row.append((0, s, m, (q < 0).sum() * e, *[(z < 0).mean() * nd for z in V])); row.append((1, s, m, (q >= 20).sum() * e, *[(z >= 20).mean() * nd for z in V]))
            if z and len(z) >= nd - 2: z = np.array(z); row.append((2, s, m, (z >= 1).sum() * nd / len(z), W1[s], (W[:, s] >= 1).mean() * nd, 0, 0, 0, 0))
    row = np.array(row); row = row[np.isfinite(row).all(1)]
    for nm, b in BX.items():
        s = row[:, 1].astype(int); q = row[(lo[s] > b[0]) & (lo[s] < b[2]) & (la[s] > b[1]) & (la[s] < b[3])]
        for v, t in enumerate(('gelo', 'notti tropicali', 'giorni di pioggia')):
            x = q[q[:, 0] == v]
            if v < 2: x = x[(x[:, 3:] > 0).any(1)]
            if len(x) > 30: log(y, nm, t, 'n', len(x), '| stazioni', round(x[:, 3].mean(), 1), '| medie [grezza, clima, dettaglio, dettaglio + meta scarto, meta dettaglio, misto]', x[:, 4:].mean(0).round(1).tolist(), '| errori', np.abs(x[:, 4:] - x[:, 3:4]).mean(0).round(2).tolist())
if __name__ == '__main__':
    c, a = sys.argv[1], sys.argv[2:]
    if c == 'temp': temp(a[0], [int(y) for y in a[1:]])
    elif c == 'minime': minime(a[0], [int(y) for y in a[1:]])
    elif c == 'giorni': giorni(a[0], a[1], [int(y) for y in a[2:]])
    elif c == 'rilievo': rilievo(a[0])
    elif c == 'prova': prova(int(a[0]), a[1])
    elif c == 'disegna': import storico2d; storico2d.disegna(a[0], a[1], a[2])
    elif c == 'unisci': import storico2d; storico2d.unisci(a[0], a[1])

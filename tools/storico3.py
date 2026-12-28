"""Third part of the archive, for the map "Storico" (branch 'storico3'): height of the 850 hPa surface, mean of every month and year from 2015, and its difference from the mean of 1991-2020.
Source: ERA5 monthly means on pressure levels (Copernicus C3S, CC BY 4.0), geopotential at 850 hPa, on a grid of 1 degree. Files: wb<year><month>.webp = anomaly, code 128 + 0.8 per metre (360 x 181, centres from 180 W and 90 N);
e<year><month>.json = lines of the mean height every 2 dam, as in tools/fcw.py. Month 00 = the year (its months out so far, against the same months of the mean)"""
import os, sys, json, time, datetime as dt
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
def log(*a): print('[storico3]', *a, flush=True)
def fetch(years, months):
    """the pieces already here (cache of the workflow) are not asked again: the queue of the Copernicus store can last hours"""
    f = f'/tmp/z850/{years[0]}-{years[-1]}-{len(months)}.npz'; os.makedirs('/tmp/z850', exist_ok=True)
    if not os.path.exists(f): o = fetch_(years, months); np.savez_compressed(f, k=np.array(list(o)), z=np.array(list(o.values())))
    z = np.load(f); log('pezzo', os.path.basename(f), 'pronto'); return {tuple(int(x) for x in k): v for k, v in zip(z['k'], z['z'])}
def fetch_(years, months):
    import cdsapi, eccodes
    c = cdsapi.Client(url='https://cds.climate.copernicus.eu/api', key=os.environ['CDSAPI_KEY'], quiet=False); p = '/tmp/z.grib'; o = {}
    for k in range(8):
        try: c.retrieve('reanalysis-era5-pressure-levels-monthly-means', {'product_type': ['monthly_averaged_reanalysis'], 'variable': ['geopotential'], 'pressure_level': ['850'], 'year': [str(y) for y in years], 'month': [f'{m:02d}' for m in months], 'time': ['00:00'], 'grid': [1, 1], 'data_format': 'grib', 'download_format': 'unarchived'}, p); break
        except Exception as e: log(years[0], 'tentativo', k, str(e)[:200]); time.sleep(90)
    else: raise SystemExit('non scaricato')
    with open(p, 'rb') as fh:
        while True:
            g = eccodes.codes_grib_new_from_file(fh)
            if g is None: break
            q = lambda k: eccodes.codes_get(g, k); v = eccodes.codes_get_values(g).reshape(q('Nj'), q('Ni')) / 9.80665; assert v.shape == (181, 360) and q('latitudeOfFirstGridPointInDegrees') == 90; d = str(q('dataDate')); lo = q('longitudeOfFirstGridPointInDegrees'); eccodes.codes_release(g); o[int(d[:4]), int(d[4:6])] = np.roll(v, int(round((lo + 180) % 360)), 1)
    log(years[0], years[-1], len(o), 'mesi', round(float(np.mean(v)))); return o
def main(out):
    import fc3
    os.makedirs(out, exist_ok=True); now = dt.date.today(); Z = {}
    for a in range(1991, 2021, 10): Z.update(fetch(list(range(a, a + 10)), range(1, 13)))
    if now.year - 1 > 2020: Z.update(fetch(list(range(2021, now.year)), range(1, 13)))
    last = now.month - 1 if now.day > 8 else now.month - 2
    if last > 0: Z.update(fetch([now.year], range(1, last + 1)))
    C = {m: np.mean([Z[y, m] for y in range(1991, 2021)], 0) for m in range(1, 13)}; has = {}; Y = {}; la, lo = 90. - np.arange(181), -180. + np.arange(360)
    def put(n, F, A): Image.fromarray(np.clip(np.round(128 + .8 * A), 1, 254).astype(np.uint8)).save(f'{out}/wb{n}.webp', lossless=True, quality=60, method=6); json.dump({'e': fc3.lines(F[::-1] / 10, 2, la[::-1], lo, .8, 1, .05)}, open(f'{out}/e{n}.json', 'w'), separators=(',', ':')); has[n] = 'be'
    for y in range(2015, now.year + 1):
        M = [m for m in range(1, 13) if (y, m) in Z]
        if not M: continue
        Y[str(y)] = M; [put(f'{y}{m:02d}', Z[y, m], Z[y, m] - C[m]) for m in M]; put(f'{y}00', np.mean([Z[y, m] for m in M], 0), np.mean([Z[y, m] - C[m] for m in M], 0))
    A = np.array([Z[int(y), m] - C[m] for y in Y for m in Y[y]]); log('anomalie: massimo', round(float(np.abs(A).max())), 'm, oltre la scala', round(float((np.abs(A) > 157).mean() * 100), 3), '%'); i, j = 90 - 41, 180 + 17
    log('Matera, anomalia di luglio per anno', {y: round(float(Z[int(y), 7][i, j] - C[7][i, j])) for y in Y if 7 in Y[y]}); json.dump({'v': 1, 'made': int(time.time() * 1000), 'years': Y, 'g': [-180.5, 360, 90.5, 181], 'w': 360, 'h': 181, 'has': has}, open(f'{out}/index.json', 'w'), separators=(',', ':'))
    log('MB', round(sum(os.path.getsize(f'{out}/{f}') for f in os.listdir(out)) / 1e6, 1), len(has))
if __name__ == '__main__': main(sys.argv[1])

"""Snow that fell on Europe, month by month, at 5.5 km: CERRA (Copernicus Climate Change Service, CC BY 4.0), the European reanalysis with the mountains and the coasts of a fine model. It takes the place of the snow of ERA5-Land
(31 km) in the map "Storico", which missed the snow brought by the seas: January 2017 at Matera, 9 cm in ERA5-Land, 34 here, 35-40 remembered by who was there.
Two forecasts a day (00 and 12 UTC), each for its first 12 hours: snow_fall_water_equivalent, kg/m2 = mm of water; 1 mm = 1 cm of fresh snow. Months from October to May: in the others the snow of ERA5-Land stays.
  python tools/neve_cerra.py 2017 FILE.npz        m01..m12 (float16, mm, grid of CERRA 1069 x 1069), la lo of the grid"""
import os, sys, time, calendar, datetime as dt
import numpy as np
log = lambda *a: print('[neve cerra]', *a, flush=True)
def month(c, y, m):
    import eccodes as E
    n = calendar.monthrange(y, m)[1]; p = f'/tmp/nc_{y}{m:02d}.grib'; r = {'variable': ['snow_fall_water_equivalent'], 'level_type': 'surface_or_atmosphere', 'data_type': ['reanalysis'], 'product_type': 'forecast', 'year': [str(y)], 'month': [f'{m:02d}'], 'day': [f'{d:02d}' for d in range(1, n + 1)], 'time': ['00:00', '12:00'], 'leadtime_hour': ['12'], 'data_format': 'grib'}
    for k in range(25):
        try: c.retrieve('reanalysis-cerra-single-levels', r, p); break
        except Exception as e:
            s = str(e); log(y, m, 'tentativo', k, s[:200].replace('\n', ' '))
            if any(w in s.lower() for w in ('no data', 'not available', 'none of the data', 'no matching')): return None
            time.sleep(min(240, 60 * (k + 1)))
    else: raise SystemExit(f'{y}-{m}: non scaricato')
    S = None; k = 0
    with open(p, 'rb') as f:
        while True:
            g = E.codes_grib_new_from_file(f)
            if g is None: break
            E.codes_set(g, 'missingValue', 1e20); v = E.codes_get_values(g); v = np.where(v > 1e19, 0, v)
            if S is None: S = np.zeros(v.size); ll = E.codes_get_array(g, 'latitudes'), E.codes_get_array(g, 'longitudes'), (E.codes_get(g, 'Ny'), E.codes_get(g, 'Nx'))
            S += np.clip(v, 0, None); k += 1; E.codes_release(g)
    os.remove(p); log(y, m, k, 'campi, massimo', round(float(S.max())), 'mm')
    return (S.reshape(ll[2]).astype(np.float32), ll) if k >= 2 * n - 1 else None      # a month not yet whole is not used
def main(y, out):
    import cdsapi
    c = cdsapi.Client(url='https://cds.climate.copernicus.eu/api', key=os.environ['CDSAPI_KEY'], quiet=True); O = {}; now = dt.date.today()
    for m in (1, 2, 3, 4, 5, 10, 11, 12):
        if (y, m) >= (now.year, now.month): continue
        q = month(c, y, m)
        if q: O[f'm{m:02d}'] = np.minimum(q[0], 60000).astype(np.float16); O['la'], O['lo'] = (a.reshape(q[1][2]).astype(np.float32) for a in q[1][:2])
    np.savez_compressed(out, y=y, **O); log(out, sorted(O), round(os.path.getsize(out) / 1e6), 'MB')
if __name__ == '__main__': main(int(sys.argv[1]), sys.argv[2])

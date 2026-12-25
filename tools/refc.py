"""Twenty years of GEFSv12 reforecasts (NOAA, public domain, AWS open data): 500 hPa height of the control member, to ask which starting patterns make
the forecast of a downstream area fail.   python tools/refc.py 2001 OUTDIR   -> OUTDIR/refc_2001.npz (cold season: October 2000 - March 2001)
Every day the first field (hour 3); every second day the forecast at 5, 6, 7, 8 and 10 days. Northern hemisphere 20-90 N at 2.5 degrees, metres, int16."""
import os, sys, re, time, datetime as dt, urllib.request, concurrent.futures as cf
import numpy as np, eccodes
B = 'https://noaa-gefs-retrospective.s3.amazonaws.com/GEFSv12/reforecast/{d:%Y}/{d:%Y%m%d}00/c00/Days%3A1-10/hgt_pres_abv700mb_{d:%Y%m%d}00_c00.grib2'
A0 = 3; LEADS = tuple(h + A0 for h in (120, 144, 168, 192, 240))      # the files start at hour 3: it stands for the analysis, and the forecasts are read 3 hours later too; LAT = np.arange(20, 90.01, 2.5); LON = np.arange(0, 360, 2.5)
def get(u, rng=None, tries=4):
    for k in range(tries):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Foreclime/1.0', **({'Range': f'bytes={rng[0]}-{rng[1]}'} if rng else {})}), timeout=90).read()
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(3 * (k + 1))
        except Exception: time.sleep(3 * (k + 1))
    return None
def field(raw, name):
    p = f'/tmp/{name}.grb'; open(p, 'wb').write(raw)
    with open(p, 'rb') as f: g = eccodes.codes_grib_new_from_file(f)
    ni, nj = (eccodes.codes_get(g, k) for k in ('Ni', 'Nj')); v = eccodes.codes_get_values(g).reshape(nj, ni); la0, lo0, dy, dx = (eccodes.codes_get(g, k) for k in ('latitudeOfFirstGridPointInDegrees', 'longitudeOfFirstGridPointInDegrees', 'jDirectionIncrementInDegrees', 'iDirectionIncrementInDegrees')); s = eccodes.codes_get(g, 'jScansPositively'); eccodes.codes_release(g); os.remove(p)
    i = np.rint((LAT - la0) / (dy if s else -dy)).astype(int); j = np.rint(((LON - lo0) % 360) / dx).astype(int) % ni; return np.round(v[np.ix_(i, j)]).astype(np.int16)
def day(d, leads):
    u = B.format(d=d); t = get(u + '.idx')
    if not t: return d, {}
    L = [x.split(':') for x in t.decode().splitlines()]; off = [int(x[1]) for x in L] + [None]; out = {}
    for h in leads:
        w = f'{h} hour fcst'
        k = next((i for i, x in enumerate(L) if x[3] == 'HGT' and x[4] == '500 mb' and re.fullmatch(w, x[5])), None)
        if k is None: continue
        raw = get(u, (off[k], off[k + 1] - 1 if off[k + 1] else off[k] + 3_000_000))
        try: out[h] = field(raw, f'{d:%Y%m%d}_{h}')
        except Exception as e: print('non letto', d, h, repr(e)[:80], flush=True)
    return d, out
def main(w, o):
    D = [dt.date(w - 1, 10, 1) + dt.timedelta(days=i) for i in range((dt.date(w, 4, 11) - dt.date(w - 1, 10, 1)).days)]; R = {}
    with cf.ThreadPoolExecutor(12) as ex:
        for d, out in ex.map(lambda x: day(x[1], (A0,) + (LEADS if x[0] % 2 == 0 and x[1] < dt.date(w, 4, 1) else ())), enumerate(D)): R[d] = out
    A = [d for d in D if A0 in R[d]]; I = [d for d in D if all(h in R[d] for h in LEADS)]; print(w, 'analisi', len(A), 'partenze', len(I), 'media', np.mean(R[A[0]][A0]) if A else None)
    if A: os.makedirs(o, exist_ok=True); np.savez_compressed(f'{o}/refc_{w}.npz', adays=[d.toordinal() for d in A], a=np.stack([R[d][A0] for d in A]), idays=[d.toordinal() for d in I], f=np.stack([[R[d][h] for h in LEADS] for d in I]) if I else np.zeros(0), leads=LEADS, lat=LAT, lon=LON)
if __name__ == '__main__': main(int(sys.argv[1]), sys.argv[2])

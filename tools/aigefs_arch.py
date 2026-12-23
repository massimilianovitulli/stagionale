"""Daily archive of NOAA AIGEFS (the AI ensemble of NOAA: GraphCast trained on NOAA data, started from GEFS), for the study of the
model errors: Z500, T850 and MSLP of every member at 2° plus mean and spread at 1°, over the Euro-Atlantic (80°W-45°E, 20-72°N),
00 UTC run, at +6 h and every 24 h up to 384 h. Same format as the GEFS/ENS/AIFS archive of synop_mv.py.
Data: NOMADS, https://nomads.ncep.noaa.gov/pub/data/nccf/com/aigefs/prod/ (byte ranges of the needed fields only)."""
import os, sys, time, datetime as dt, urllib.request, concurrent.futures as cf, numpy as np
OUT = sys.argv[1] if len(sys.argv) > 1 else '/tmp/aigarch'
BASE = 'https://nomads.ncep.noaa.gov/pub/data/nccf/com/aigefs/prod/aigefs.{d}/00/{m}/model/atmos/grib2/aigefs.t00z.{k}.f{f:03d}.grib2'
UA = {'User-Agent': 'Foreclime archive (github.com/massimilianovitulli/stagionale)'}
STEPS = [6] + list(range(24, 385, 24)); MEM = [f'mem{i:03d}' for i in range(0, 31)]
LA1 = np.arange(20, 72.01, 1.0); LO1 = np.arange(-80, 45.01, 1.0); LA2, LO2 = LA1[::2], LO1[::2]
def log(*a): print('[aigefs]', *a, flush=True)
def get(url, rng=None, tries=5):
    for k in range(tries):
        try:
            h = dict(UA); h.update({'Range': f'bytes={rng[0]}-{rng[1]}'} if rng else {})
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=30) as r: return r.read()
        except Exception as e:
            if k == tries - 1: raise
            time.sleep(2 + 2 * k)
def field(url, tags):
    import eccodes
    L = get(url + '.idx').decode().strip().split('\n'); off = [int(l.split(':')[1]) for l in L]
    for i, l in enumerate(L):
        p = l.split(':')
        if p[3] + ':' + p[4] in tags:
            g = get(url, (off[i], (off[i + 1] - 1) if i + 1 < len(L) else off[i] + 8_000_000))
            h = eccodes.codes_new_from_message(g)
            try:
                k = lambda n: eccodes.codes_get(h, n); ni, nj = k('Ni'), k('Nj'); la0, lo0 = k('latitudeOfFirstGridPointInDegrees'), k('longitudeOfFirstGridPointInDegrees')
                dla = k('jDirectionIncrementInDegrees') * (1 if k('jScansPositively') else -1); dlo = k('iDirectionIncrementInDegrees')
                v = eccodes.codes_get_values(h).reshape(nj, ni)
            finally: eccodes.codes_release(h)
            lat = la0 + dla * np.arange(nj); lon = (lo0 + dlo * np.arange(ni) + 180) % 360 - 180
            ii = np.array([int(np.argmin(np.abs(lat - y))) for y in LA1]); jj = np.array([int(np.argmin(np.abs(lon - x))) for x in LO1])
            return v[np.ix_(ii, jj)]
    raise KeyError(tags)
def member(d, m, f):
    o = {}
    o['z500'] = field(BASE.format(d=d, m=m, k='pres', f=f), {'HGT:500 mb'}) / 10                    # dam
    o['t850'] = field(BASE.format(d=d, m=m, k='pres', f=f), {'TMP:850 mb'}) - 273.15                # °C
    o['msl'] = field(BASE.format(d=d, m=m, k='sfc', f=f), {'PRMSL:mean sea level', 'MSLET:mean sea level'}) / 100   # hPa
    return o
def main():
    day = dt.datetime.now(dt.timezone.utc).date(); d = day.strftime('%Y%m%d')
    try: get(BASE.format(d=d, m='mem001', k='pres', f=6) + '.idx')
    except Exception: day -= dt.timedelta(days=1); d = day.strftime('%Y%m%d'); log('corsa di oggi non ancora pronta, uso', d)
    run = d + '00'; os.makedirs(os.path.join(OUT, run), exist_ok=True); q = lambda X: np.where(np.isfinite(X), np.round(X * 10), -32768).astype(np.int16)
    for f in STEPS:
        R = {}
        with cf.ThreadPoolExecutor(6) as ex:     # NOMADS asks for moderation: a few parallel requests
            fut = {ex.submit(member, d, m, f): m for m in MEM}
            for fu in cf.as_completed(fut):
                try: R[fut[fu]] = fu.result()
                except Exception as e: log('manca', fut[fu], f, str(e)[:80])
        ids = [m for m in MEM if m in R]
        if len(ids) < 10: log('troppi membri mancanti a', f, 'h:', len(ids)); continue
        out = {'ids': np.array(['AIGEFS ' + m for m in ids]), 'sys': np.array(['aigefs'] * len(ids)), 'lat1': LA1, 'lon1': LO1, 'lat2': LA2, 'lon2': LO2, 'run': f'{day:%Y-%m-%d}T00Z', 'f': f}
        for k in ('z500', 't850', 'msl'):
            A = np.stack([R[m][k] for m in ids]).astype(np.float32)
            out[k + '_m2'] = q(A[:, ::2, ::2]); out[f'{k}_aigefs_mean'] = q(A.mean(0)); out[f'{k}_aigefs_sd'] = q(A.std(0))
        np.savez_compressed(os.path.join(OUT, run, f'f{f:03d}.npz'), **out); log('passo', f, 'h:', len(ids), 'membri')
        time.sleep(1)
main()

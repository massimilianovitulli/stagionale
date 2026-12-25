"""History of the indices behind the MV Model predictors, and of the weather that followed them (job N, phase 1: the data).

Nothing here touches the forecast. The output is a set of compact files in the folder IDX_OUT (default: idxhist/), meant for the branch
`idxhist`; tools/idx_stats.py reads them.

  python tools/idx_hist.py probe                 every source: does it answer, how big is it (no data kept)
  python tools/idx_hist.py text                  the small text files (CPC, Rutgers, PSL, NSIDC, NOAA CSL): raw copies + indices_text.json
  python tools/idx_hist.py ncep 1979 1988        NCEP/NCAR reanalysis 1, daily, one file per year: ncep_YYYY.npz   (years already there are skipped)
  python tools/idx_hist.py cpc 1979 1988         CPC gauge precipitation and temperature over Europe, 1 degree, pentads: cpc_YYYY.npz
  python tools/idx_hist.py c3s                   ECMWF SEAS5 hindcasts 1993-2016 from Copernicus (monthly ensemble means): c3s_hind.npz  (needs CDSAPI_KEY)
  python tools/idx_hist.py derive                everything above -> daily.npz, events.json, targets.npz, meta.json
  python tools/idx_hist.py --test                the calculations on invented fields with known answers (no network)

WHY NCEP/NCAR AND NOT ERA5 FOR THE DAILY PART. The daily fields come as plain yearly files from NOAA PSL (public domain, no queue, 1948 on, 2.5 degrees,
top level 10 hPa): about 270 MB per year to read, a couple of hours in all. ERA5 daily through Copernicus means hundreds of queued requests. The
stratospheric diagnostics used here (zonal wind at 60N, polar-cap height, heat flux at 100 hPa) are large-scale and the dates of the major warmings from
this reanalysis are a column of the NOAA CSL compendium, so the result can be checked against a published list. 1958-1978 is kept apart (no satellites).
Precipitation of a reanalysis is a model product: the targets over Europe use the CPC gauge analysis as well.

DEFINITIONS (all declared here, none tuned on the results)
  NAM at a level      minus the polar-cap (65-90N) mean height, standardised by day of the year (base 1991-2020, 3 harmonics).
  major SSW           Charlton and Polvani (2007): the zonal-mean zonal wind at 60N, 10 hPa turns easterly between November and March; two events are
                      at least 20 consecutive westerly days apart; a warming after which the wind does not come back westerly for 10 consecutive
                      days before 30 April is a final warming and is not counted.
  split/displacement  a PROXY: amplitude of wave 2 against wave 1 of the 10 hPa height at 60N, mean of days -5..+5 (wave 2 larger = split).
  minor warming       polar-cap (60-90N) 10 hPa temperature at least 2 standard deviations above its day-of-year mean for 3 days in a row,
                      Nov-Mar, with no major warming within 20 days.
  strong vortex       NAM10 >= +1.5 AND wind at 60N 10 hPa above its own Nov-Mar 80th percentile, for 5 days in a row; events 20 days apart.
  descended           mean NAM150 of the 45 days after the date <= -0.5 (warming) or >= +0.5 (strong vortex). The mean itself is kept as "depth".
  heat flux           zonal covariance of v and T at 100 hPa, cos-weighted mean 45-75N; wave 1 and wave 2 parts from the Fourier coefficients;
                      40-day running sum.
  pressure centres    lowest (or highest) sea-level pressure of a 5-day centred mean inside a fixed box: value, latitude, longitude.
  pentad              5 days, 73 per year (29 February goes with the pentad of 28 February).
"""
import os, sys, re, io, json, time, math, datetime as dt, urllib.request
import numpy as np

OUT = os.environ.get('IDX_OUT', 'idxhist')
UA = {'User-Agent': 'Mozilla/5.0 (Foreclime; github.com/massimilianovitulli/stagionale)'}
def log(*a): print('[idx]', *a, flush=True)

# ---------------------------------------------------------------- sources
PSL = [os.environ.get('IDX_NCEP_BASE') or 'https://psl.noaa.gov/thredds/fileServer/Datasets/', 'https://downloads.psl.noaa.gov/Datasets/']
NCEP_FILES = {   # key: (path inside PSL with {y}, variable name)
    'hgt': ('ncep.reanalysis/Dailies/pressure/hgt.{y}.nc', 'hgt'), 'air': ('ncep.reanalysis/Dailies/pressure/air.{y}.nc', 'air'),
    'uwnd': ('ncep.reanalysis/Dailies/pressure/uwnd.{y}.nc', 'uwnd'), 'vwnd': ('ncep.reanalysis/Dailies/pressure/vwnd.{y}.nc', 'vwnd'),
    'slp': ('ncep.reanalysis/Dailies/surface/slp.{y}.nc', 'slp'), 't2m': ('ncep.reanalysis/Dailies/surface_gauss/air.2m.gauss.{y}.nc', 'air'),
    'prate': ('ncep.reanalysis/Dailies/surface_gauss/prate.sfc.gauss.{y}.nc', 'prate')}
CPC_FILES = {'precip': ('cpc_global_precip/precip.{y}.nc', 'precip'), 'tmax': ('cpc_global_temp/tmax.{y}.nc', 'tmax'), 'tmin': ('cpc_global_temp/tmin.{y}.nc', 'tmin')}
TEXT = {   # small files kept as they are (raw/), parsed afterwards: a parser can be corrected without the network
    'ao_d': ['https://ftp.cpc.ncep.noaa.gov/cwlinks/norm.daily.ao.cdas.z1000.19500101_current.csv', 'https://ftp.cpc.ncep.noaa.gov/cwlinks/norm.daily.ao.index.b500101.current.ascii'],
    'nao_d': ['https://ftp.cpc.ncep.noaa.gov/cwlinks/norm.daily.nao.cdas.z500.19500101_current.csv', 'https://ftp.cpc.ncep.noaa.gov/cwlinks/norm.daily.nao.index.b500101.current.ascii'],
    'pna_d': ['https://ftp.cpc.ncep.noaa.gov/cwlinks/norm.daily.pna.cdas.z500.19500101_current.csv', 'https://ftp.cpc.ncep.noaa.gov/cwlinks/norm.daily.pna.index.b500101.current.ascii'],
    'tele_m': ['https://ftp.cpc.ncep.noaa.gov/wd52dg/data/indices/tele_index.nh'],
    'nino_m': ['https://www.cpc.ncep.noaa.gov/data/indices/ersst5.nino.mth.91-20.ascii'],
    'qbo30': ['https://www.cpc.ncep.noaa.gov/data/indices/qbo.u30.index'], 'qbo50': ['https://www.cpc.ncep.noaa.gov/data/indices/qbo.u50.index'],
    'mjo': ['http://www.bom.gov.au/climate/mjo/graphics/rmm.74toRealtime.txt', 'https://psl.noaa.gov/mjo/mjoindex/omi.1x.txt'],
    'snow_wk': ['https://climate.rutgers.edu/snowcover/files/wkcov.eurasia.txt'], 'snow_mon': ['https://climate.rutgers.edu/snowcover/files/moncov.eurasia.txt'],
    'solar_m': ['https://psl.noaa.gov/data/correlation/solar.data'],
    'ice_reg': ['https://noaadata.apps.nsidc.org/NOAA/G02135/seaice_analysis/N_Sea_Ice_Index_Regional_Daily_Data_G02135_v3.0.xlsx'],
    'ssw_csl': ['https://csl.noaa.gov/groups/csl8/sswcompendium/majorevents.html']}

def http(url, timeout=600, head=False):
    rq = urllib.request.Request(url, headers=UA, method='HEAD' if head else 'GET')
    with urllib.request.urlopen(rq, timeout=timeout) as r: return (r.status, int(r.headers.get('Content-Length') or 0)) if head else r.read()
def fetch(urls, tries=3):
    """the first address that answers; (bytes, url) or (None, last error)"""
    err = ''
    for u in urls:
        for k in range(tries):
            try: return http(u), u
            except Exception as e: err = f'{u}: {str(e)[:120]}'; time.sleep(5 * (k + 1))
    return None, err
def download(rel, path):
    """a yearly file from NOAA PSL to disk (two hosts), in pieces; True when it is there"""
    for base in PSL:
        url = base + rel
        for k in range(4):
            try:
                if url.startswith('file://') or url.startswith('/'):
                    import shutil; shutil.copy(url.replace('file://', ''), path); return True
                with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=900) as r, open(path, 'wb') as f:
                    while True:
                        b = r.read(1 << 22)
                        if not b: break
                        f.write(b)
                return True
            except Exception as e: log('non scaricato', url, str(e)[:100]); time.sleep(20 * (k + 1))
    return False

# ---------------------------------------------------------------- grids
LAT25 = np.arange(20, 90.01, 2.5); LON25 = np.arange(0, 360, 2.5)                    # working grid: 20-90N, 2.5 degrees
NH_LAT = np.arange(20, 90.01, 5.0); NH_LON = np.arange(0, 360, 5.0)                  # hemisphere, coarse (pentads)
ZD_LAT = NH_LAT; ZD_LON = np.arange(0, 360, 10.0)                                    # daily 500 hPa height, for the projected indices
EU_LAT = np.arange(25, 72.51, 2.5); EU_LON = np.arange(-25, 45.01, 2.5)              # Europe and the Mediterranean, finer (pentads)
CP_LAT = np.arange(25.5, 72, 1.0); CP_LON = np.arange(-24.5, 45, 1.0)                # CPC gauges, 1 degree
LEVS = [1000, 500, 250, 150, 100, 50, 10]
BOX = {   # name: (lat0, lat1, lon0, lon1, +1 for a high / -1 for a low); longitudes east, a box may cross Greenwich
    'islanda': (50, 70, -60, 0, -1), 'aleutine': (40, 60, 160, 220, -1), 'azzorre': (25, 45, -50, 0, 1), 'siberia': (40, 60, 80, 120, 1),
    'urali': (50, 70, 40, 80, 1), 'genova': (40, 46, 4, 14, -1), 'ionio': (34, 41, 14, 24, -1)}
REG = {   # the regions of the targets: lat0, lat1, lon0, lon1
    'italia_nord': (44, 47, 7, 13.5), 'italia_centro': (41.5, 44, 10, 14.5), 'italia_sud': (37, 41.5, 12.5, 18.5), 'iberia': (36.5, 43.5, -9.5, 0),
    'francia': (43, 50, -4, 7), 'germania_alpi': (46, 54, 6, 15), 'balcani': (40, 46.5, 14, 27), 'scandinavia': (56, 70, 5, 28), 'regno_unito': (50, 58.5, -8, 1.5),
    'polonia_ucraina': (46, 54, 15, 36), 'turchia': (36.5, 41.5, 27, 43), 'nord_africa': (30, 37, -8, 12)}

def regrid(F, lat, lon, LAT, LON):
    """linear interpolation of F[..., lat, lon] (lat ascending, lon 0..360 ascending, cyclic) to LAT, LON (any longitudes)"""
    lo = np.concatenate([lon, [lon[0] + 360]]); F2 = np.concatenate([F, F[..., :1]], axis=-1)
    x = np.mod(np.asarray(LON, float) - lon[0], 360) + lon[0]; j = np.clip(np.searchsorted(lo, x, side='right') - 1, 0, len(lon) - 1); wx = (x - lo[j]) / (lo[j + 1] - lo[j])
    G = F2[..., j] * (1 - wx) + F2[..., j + 1] * wx
    y = np.clip(np.asarray(LAT, float), lat[0], lat[-1]); i = np.clip(np.searchsorted(lat, y, side='right') - 1, 0, len(lat) - 2); wy = (y - lat[i]) / (lat[i + 1] - lat[i])
    return G[..., i, :] * (1 - wy)[:, None] + G[..., i + 1, :] * wy[:, None]
def coarse(F, lat, lon, LAT, LON):
    """a coarser grid without aliasing: a 1-2-1 smoothing in both directions (cyclic in longitude), then interpolation"""
    S = 0.25 * np.roll(F, 1, -1) + 0.5 * F + 0.25 * np.roll(F, -1, -1); T = S.copy(); T[..., 1:-1, :] = 0.25 * S[..., :-2, :] + 0.5 * S[..., 1:-1, :] + 0.25 * S[..., 2:, :]
    return regrid(T, lat, lon, LAT, LON)
def capmean(F, lat, lo, hi=90.0):
    """area-weighted mean of F[..., lat, lon] between two latitudes"""
    m = (lat >= lo - 1e-6) & (lat <= hi + 1e-6); w = np.cos(np.radians(lat[m])); w[w < 1e-6] = 1e-6
    return (F[..., m, :].mean(-1) * w).sum(-1) / w.sum()
def at_lat(Fz, lat, y):
    """zonal mean (or any [..., lat]) at latitude y"""
    i = int(np.clip(np.searchsorted(lat, y, side='right') - 1, 0, len(lat) - 2)); w = (y - lat[i]) / (lat[i + 1] - lat[i]); return Fz[..., i] * (1 - w) + Fz[..., i + 1] * w
def waves(F):
    """amplitude of zonal waves 1 and 2 of F[..., lon]"""
    C = np.fft.rfft(F, axis=-1) / F.shape[-1]; return 2 * np.abs(C[..., 1]), 2 * np.abs(C[..., 2])
def heatflux(v, T, lat, lo=45.0, hi=75.0):
    """eddy heat flux [v*T*] (K m/s), cos-weighted mean lo..hi: total, wave 1, wave 2. v, T: [..., lat, lon]"""
    m = (lat >= lo - 1e-6) & (lat <= hi + 1e-6); w = np.cos(np.radians(lat[m])); n = v.shape[-1]
    V = np.fft.rfft(v[..., m, :], axis=-1) / n; Tt = np.fft.rfft(T[..., m, :], axis=-1) / n; P = 2 * np.real(V * np.conj(Tt)); P[..., 0] = 0   # the zonal mean is not an eddy
    if n % 2 == 0: P[..., -1] /= 2
    av = lambda a: (a * w).sum(-1) / w.sum()
    return av(P.sum(-1)), av(P[..., 1]), av(P[..., 2])
def centre(S, lat, lon, box):
    """the lowest (or highest) value of S[lat, lon] inside the box: value, lat, lon (lon in -180..180)"""
    a, b, c, d, sg = box; lo = np.mod(lon - c, 360) + c; mi = (lat >= a) & (lat <= b); mj = (lo >= c) & (lo <= d); Q = S[np.ix_(mi, mj)] * sg
    k = np.unravel_index(np.argmax(Q), Q.shape); lg = lo[mj][k[1]]; return float(S[np.ix_(mi, mj)][k]), float(lat[mi][k[0]]), float(lg - 360 if lg > 180 else lg)
def pentad_of(d):
    """0..72 for a date; 29 February goes with 28 February"""
    j = d.timetuple().tm_yday - 1
    if d.year % 4 == 0 and (d.year % 100 != 0 or d.year % 400 == 0) and j >= 59: j -= 1
    return min(72, j // 5)
def pentads(F, days):
    """means by pentad of F[day, ...] for the days of one year -> [73, ...] (NaN where a pentad has no day)"""
    P = np.array([pentad_of(d) for d in days]); out = np.full((73,) + F.shape[1:], np.nan, np.float32)
    for p in range(73):
        m = P == p
        if m.any(): out[p] = np.nanmean(F[m], 0)
    return out
def i16(a, scale): return np.where(np.isfinite(a), np.clip(np.round(a / scale), -32767, 32767), -32768).astype(np.int16)
def f16(a, scale): return np.where(a == -32768, np.nan, a.astype(np.float32) * scale)
SC = {'z500': 1.0, 'slp': 0.1, 't2m': 0.05, 'pr': 0.02, 'tx': 0.05}   # units kept: m, hPa, degC, mm/day

# ---------------------------------------------------------------- one year of the reanalysis
def reduce_year(Fd, days):
    """the daily fields of one year -> the daily series and the small grids. Fd: {key: (array, lat ascending, lon 0..360[, levels])}:
       hgt[day, lev(LEVS), lat, lon] m; u10, u100, t10, t100, v100 [day, lat, lon]; slp [day, lat, lon] hPa; t2m degC; prate mm/day"""
    S = {}; H, la, lo = Fd['hgt'][:3]
    for k, L in enumerate(LEVS): S[f'pch{L}'] = capmean(H[:, k], la, 65)
    S['u60_10'] = at_lat(Fd['u10'][0].mean(-1), Fd['u10'][1], 60.0); S['u60_100'] = at_lat(Fd['u100'][0].mean(-1), Fd['u100'][1], 60.0)
    S['tcap10'] = capmean(Fd['t10'][0], Fd['t10'][1], 60)
    S['hf100'], S['hf100_w1'], S['hf100_w2'] = heatflux(Fd['v100'][0], Fd['t100'][0], Fd['v100'][1])
    z10 = H[:, LEVS.index(10)]; i = int(np.argmin(np.abs(la - 60))); S['z10w1'], S['z10w2'] = waves(z10[:, i, :])
    slp, sla, slo = Fd['slp']; n = len(days); c5 = np.stack([slp[max(0, t - 2):t + 3].mean(0) for t in range(n)])     # 5-day centred mean (shorter at the two ends of the year)
    for nm, bx in BOX.items():
        r = np.array([centre(c5[t], sla, slo, bx) for t in range(n)]); S[f'c_{nm}_v'], S[f'c_{nm}_lat'], S[f'c_{nm}_lon'] = r[:, 0], r[:, 1], r[:, 2]
    out = {k: np.asarray(v, np.float32) for k, v in S.items()}
    z5 = H[:, LEVS.index(500)]; out['z500d'] = i16(coarse(z5, la, lo, ZD_LAT, ZD_LON), SC['z500'])
    for nm, (F, a, b) in {'z500': (z5, la, lo), 'slp': (slp, sla, slo), 't2m': Fd['t2m'][:3], 'pr': Fd['prate'][:3]}.items():
        out['nh_' + nm] = i16(pentads(coarse(F, a, b, NH_LAT, NH_LON), days), SC[nm]); out['eu_' + nm] = i16(pentads(regrid(F, a, b, EU_LAT, EU_LON), days), SC[nm])
    out['days'] = np.array([d.toordinal() for d in days], np.int32)
    return out

def nc_read(path, var, levels=None, latmin=None, latmax=None):
    """a PSL yearly file -> (array [day, (lev,) lat, lon] float32, lat ascending, lon, days). Only the levels and the latitudes asked for are read"""
    import netCDF4
    with netCDF4.Dataset(path) as nc:
        v = nc.variables[var]; lat = np.array(nc.variables['lat'][:], float); lon = np.array(nc.variables['lon'][:], float); tv = nc.variables['time']
        days = [dt.date(x.year, x.month, x.day) for x in netCDF4.num2date(tv[:], tv.units, getattr(tv, 'calendar', 'standard'), only_use_cftime_datetimes=False)]
        mi = np.ones(len(lat), bool)
        if latmin is not None: mi &= lat >= latmin - 1e-6
        if latmax is not None: mi &= lat <= latmax + 1e-6
        ii = np.where(mi)[0]; sl = slice(int(ii.min()), int(ii.max()) + 1)
        if levels is not None:
            lv = np.array(nc.variables['level'][:], float); A = np.stack([np.ma.filled(v[:, int(np.where(np.abs(lv - L) < 0.5)[0][0]), sl, :].astype(np.float32), np.nan) for L in levels], 1)
        else: A = np.ma.filled(v[:, sl, :].astype(np.float32), np.nan)
        la = lat[sl]
        if la[0] > la[-1]: la = la[::-1]; A = A[..., ::-1, :]
        if lon.min() < 0: o = np.argsort(np.mod(lon, 360)); lon = np.mod(lon, 360)[o]; A = A[..., o]
        return A, la, lon, days

def ncep_year(y, tmp='/tmp/idx'):
    os.makedirs(tmp, exist_ok=True); P = {}
    def get(k):
        rel, var = NCEP_FILES[k]; p = os.path.join(tmp, f'{k}_{y}.nc')
        if not download(rel.format(y=y), p): raise RuntimeError(f'{k} {y} non disponibile')
        return p, var
    Fd = {}; p, v = get('hgt'); H, la, lo, days = nc_read(p, v, LEVS, 20); Fd['hgt'] = (H, la, lo); os.remove(p)
    p, v = get('uwnd'); U, ula, ulo, _ = nc_read(p, v, [10, 100], 50, 70); Fd['u10'] = (U[:, 0], ula, ulo); Fd['u100'] = (U[:, 1], ula, ulo); os.remove(p)
    p, v = get('air'); T, tla, tlo, _ = nc_read(p, v, [10, 100], 40, 90); Fd['t10'] = (T[:, 0], tla, tlo); Fd['t100'] = (T[:, 1], tla, tlo); os.remove(p)
    p, v = get('vwnd'); V, vla, vlo, _ = nc_read(p, v, [100], 40, 90); Fd['v100'] = (V[:, 0], vla, vlo); os.remove(p)
    p, v = get('slp'); A, a, b, _ = nc_read(p, v, None, 20); Fd['slp'] = (A / 100.0 if np.nanmean(A) > 5000 else A, a, b); os.remove(p)
    p, v = get('t2m'); A, a, b, _ = nc_read(p, v, None, 15); Fd['t2m'] = (A - 273.15 if np.nanmean(A) > 150 else A, a, b); os.remove(p)
    p, v = get('prate'); A, a, b, _ = nc_read(p, v, None, 15); Fd['prate'] = (A * 86400.0, a, b); os.remove(p)     # kg/m2/s -> mm/day
    return reduce_year(Fd, days)

def stage_ncep(y0, y1):
    os.makedirs(OUT, exist_ok=True); t0 = time.time(); done = 0
    for y in range(y0, y1 + 1):
        f = os.path.join(OUT, f'ncep_{y}.npz')
        if os.path.exists(f) and y < dt.date.today().year - 1: continue        # the last two years are refreshed (the files grow)
        try: R = ncep_year(y)
        except Exception as e: log('anno', y, 'saltato:', str(e)[:200]); continue
        np.savez_compressed(f, **R); done += 1; log('anno', y, 'giorni', len(R['days']), 'kB', os.path.getsize(f) // 1024, 'minuti dall\'inizio', round((time.time() - t0) / 60, 1))
    log('anni scritti', done)

def stage_cpc(y0, y1, tmp='/tmp/idx'):
    """CPC global gauge analysis (0.5 degrees, land): precipitation, and (tmax+tmin)/2, means on 1 degree over Europe, by pentad"""
    os.makedirs(OUT, exist_ok=True); os.makedirs(tmp, exist_ok=True)
    for y in range(y0, y1 + 1):
        f = os.path.join(OUT, f'cpc_{y}.npz')
        if os.path.exists(f) and y < dt.date.today().year - 1: continue
        R = {}
        try:
            for k, (rel, var) in CPC_FILES.items():
                p = os.path.join(tmp, f'cpc_{k}_{y}.nc')
                if not download(rel.format(y=y), p): raise RuntimeError(f'{k} {y} non disponibile')
                A, la, lo, days = nc_read(p, var, None, 24, 73); os.remove(p); R[k] = cpc_box(A, la, lo); R['days'] = days
        except Exception as e: log('CPC anno', y, 'saltato:', str(e)[:200]); continue
        days = R['days']; np.savez_compressed(f, pr=i16(pentads(R['precip'], days), SC['pr']), tx=i16(pentads((R['tmax'] + R['tmin']) / 2, days), SC['tx']), year=y)
        log('CPC anno', y, 'kB', os.path.getsize(f) // 1024)
def cpc_box(A, lat, lon):
    """0.5 degree fields -> means on the 1 degree cells of the European box (NaN where the cell has no land value)"""
    out = np.full((A.shape[0], len(CP_LAT), len(CP_LON)), np.nan, np.float32); lo = np.where(lon > 180, lon - 360, lon)
    for i, y in enumerate(CP_LAT):
        mi = np.abs(lat - y) < 0.5
        for j, x in enumerate(CP_LON):
            mj = np.abs(lo - x) < 0.5
            if mi.any() and mj.any():
                with np.errstate(all='ignore'): out[:, i, j] = np.nanmean(A[:, mi][:, :, mj].reshape(A.shape[0], -1), 1)
    return out

# ---------------------------------------------------------------- the small text files
def stage_text():
    raw = os.path.join(OUT, 'raw'); os.makedirs(raw, exist_ok=True); rep = {}
    for k, urls in TEXT.items():
        b, u = fetch(urls)
        if b is None: log('fonte non disponibile', k, u); rep[k] = {'ok': False, 'err': u}; continue
        open(os.path.join(raw, k + ('.xlsx' if urls[0].endswith('.xlsx') else '.txt')), 'wb').write(b); rep[k] = {'ok': True, 'url': u, 'bytes': len(b)}; log(k, len(b), 'byte', u)
    json.dump(rep, open(os.path.join(OUT, 'text_sources.json'), 'w'), indent=1)
def nums(line): return [float(x) for x in re.findall(r'-?\d+\.?\d*(?:[eE][-+]?\d+)?', line)]
def p_daily(txt):
    """CPC daily index: 'yyyy mm dd value' or 'yyyy,mm,dd,value' -> {ordinal: value}"""
    out = {}
    for l in txt.splitlines():
        t = re.split(r'[,\s]+', l.strip())
        if len(t) >= 4 and t[0].isdigit() and len(t[0]) == 4:
            try: v = float(t[3]); out[dt.date(int(t[0]), int(t[1]), int(t[2])).toordinal()] = v if abs(v) < 90 else np.nan
            except ValueError: pass
    return out
def p_tele(txt):
    """CPC monthly teleconnections: 'yyyy mm NAO EA WP EP/NP PNA EA/WR SCA TNH POL PT ExplVar' -> {name: {(y, m): v}}"""
    names = ['NAO', 'EA', 'WP', 'EPNP', 'PNA', 'EAWR', 'SCAND', 'TNH', 'POL', 'PT']; out = {n: {} for n in names}
    for l in txt.splitlines():
        t = l.split()
        if len(t) >= 12 and t[0].isdigit() and len(t[0]) == 4 and t[1].isdigit():
            for n, x in zip(names, t[2:12]):
                v = float(x); out[n][(int(t[0]), int(t[1]))] = v if v > -90 else np.nan
    return out
def p_table(txt, bad=-90):
    """a year x 12 months table (QBO, solar flux): {(y, m): v}"""
    out = {}
    for l in txt.splitlines():
        t = l.split()
        if len(t) >= 13 and t[0].isdigit() and len(t[0]) == 4:
            try:
                for m in range(12):
                    v = float(t[1 + m]); out[(int(t[0]), m + 1)] = v if v > bad else np.nan
            except ValueError: pass
    return out
def p_nino(txt):
    """ersst5.nino.mth: 'YR MON NINO1+2 ANOM NINO3 ANOM NINO4 ANOM NINO3.4 ANOM' -> {(y, m): anomaly of Nino 3.4}"""
    out = {}
    for l in txt.splitlines():
        t = l.split()
        if len(t) >= 10 and t[0].isdigit() and len(t[0]) == 4: out[(int(t[0]), int(t[1]))] = float(t[9])
    return out
def p_rmm(txt):
    """BoM RMM: 'year month day RMM1 RMM2 phase amplitude ...' -> {ordinal: (phase, amplitude)}; missing values (1e36, 999) dropped"""
    out = {}
    for l in txt.splitlines():
        t = l.split()
        if len(t) >= 7 and t[0].isdigit() and len(t[0]) == 4:
            try:
                ph, am = int(float(t[5])), float(t[6])
                if 1 <= ph <= 8 and am < 50: out[dt.date(int(t[0]), int(t[1]), int(t[2])).toordinal()] = (ph, am)
            except ValueError: pass
    return out
def p_snow_wk(txt):
    """Rutgers weekly extent: 'year week km2' -> {ordinal of the Monday of that ISO-like week: km2}"""
    out = {}
    for l in txt.splitlines():
        t = l.split()
        if len(t) >= 3 and t[0].isdigit() and len(t[0]) == 4:
            try: y, w, v = int(t[0]), int(t[1]), float(t[2]); out[(dt.date(y, 1, 1) + dt.timedelta(days=7 * (w - 1))).toordinal()] = v
            except ValueError: pass
    return out
def p_ssw(html):
    """the dates of the NOAA CSL compendium table, by column where the page gives them: a list of ISO dates found in the page (dd-Mon-yy or dd Mon yyyy)"""
    M = {m: i + 1 for i, m in enumerate(['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'])}; out = set()
    for d, m, y in re.findall(r'(\d{1,2})[-\s]([A-Za-z]{3})[a-z]*[-\s](\d{2,4})', html):
        if m.lower() not in M: continue
        yy = int(y); yy = yy if yy > 100 else (1900 + yy if yy >= 40 else 2000 + yy)
        try: out.add(dt.date(yy, M[m.lower()], int(d)).isoformat())
        except ValueError: pass
    return sorted(out)

# ---------------------------------------------------------------- climatology by day of the year, events
def harm_fit(x, doy, base, nh=3):
    """mean and standard deviation by day of the year (1..366) from the days in `base`, the mean smoothed with nh harmonics, the spread with a 31-day running mean; returns (mean[366], sd[366])"""
    t = 2 * np.pi * np.arange(366) / 365.25; A = np.stack([np.ones(366)] + [f(k * t) for k in range(1, nh + 1) for f in (np.cos, np.sin)], 1)
    ok = base & np.isfinite(x); B = A[doy[ok] - 1]; c = np.linalg.lstsq(B, x[ok], rcond=None)[0]; mu = A @ c
    # the spread: mean squared departure by day of the year, then a 31-day circular running mean (a harmonic fit of a variance can go below zero where the summer spread is tiny)
    r2 = (x[ok] - B @ c) ** 2; s2 = np.bincount(doy[ok] - 1, r2, 366) / np.maximum(np.bincount(doy[ok] - 1, minlength=366), 1); s2[365] = s2[364] if not (doy[ok] == 366).any() else s2[365]
    k = np.concatenate([s2[-15:], s2, s2[:15]]); v = np.convolve(k, np.ones(31) / 31, 'valid'); return mu, np.sqrt(np.maximum(v, 1e-4 * max(v.max(), 1e-12)))
def runs(mask, n):
    """start indexes of the runs of at least n True values"""
    out = []; k = 0; N = len(mask)
    while k < N:
        if mask[k]:
            j = k
            while j < N and mask[j]: j += 1
            if j - k >= n: out.append(k)
            k = j
        else: k += 1
    return out
def major_ssw(ords, u):
    """Charlton-Polvani central dates. ords: day ordinals (consecutive), u: wind at 60N 10 hPa. Returns (dates of the major warmings, dates of the final warmings)"""
    D = [dt.date.fromordinal(int(o)) for o in ords]; ev = []; fin = []; last = None
    for i in range(1, len(u)):
        d = D[i]
        if d.month not in (11, 12, 1, 2, 3) or not (np.isfinite(u[i]) and np.isfinite(u[i - 1])) or not (u[i] < 0 <= u[i - 1]): continue
        if last is not None:      # 20 consecutive westerly days between this reversal and the end of the previous easterly spell
            j = last
            while j < i and not u[j] >= 0: j += 1
            seg = u[j:i]; ok20 = any(True for s in runs(seg >= 0, 20))
            if not ok20: continue
        # final warming: no return to westerlies for 10 consecutive days before 30 April
        end = dt.date(d.year if d.month <= 4 else d.year + 1, 4, 30).toordinal(); m = (ords > ords[i]) & (ords <= end)
        if not runs(u[m] >= 0, 10): fin.append(d.isoformat()); last = i; continue
        ev.append(d.isoformat()); last = i
    return ev, fin
def spaced(idx, gap):
    out = []
    for i in idx:
        if not out or i - out[-1] >= gap: out.append(i)
    return out
def events(ords, S):
    """S: daily series (u60_10, nam10, nam150, tcap10_z, z10w1, z10w2). Returns the lists of events with their properties"""
    D = [dt.date.fromordinal(int(o)) for o in ords]; pos = {int(o): i for i, o in enumerate(ords)}; u = S['u60_10']; cold = np.array([d.month in (11, 12, 1, 2, 3) for d in D])
    def after(i, n=45):
        v = S['nam150'][i:i + n + 1]; return float(np.nanmean(v)) if np.isfinite(v).sum() >= n // 2 else None
    maj, fin = major_ssw(ords, u); out = {'major': [], 'final': fin, 'minor': [], 'strong': []}
    for s in maj:
        i = pos[dt.date.fromisoformat(s).toordinal()]; w1, w2 = np.nanmean(S['z10w1'][max(0, i - 5):i + 6]), np.nanmean(S['z10w2'][max(0, i - 5):i + 6]); dp = after(i)
        out['major'].append({'date': s, 'type': 'split' if w2 > w1 else 'displacement', 'w2_w1': round(float(w2 / max(w1, 1e-6)), 2), 'depth150': None if dp is None else round(dp, 2), 'descended': None if dp is None else bool(dp <= -0.5)})
    mi = [pos[dt.date.fromisoformat(s).toordinal()] for s in maj]
    for i in spaced(runs((S['tcap10_z'] >= 2) & cold, 3), 20):
        if any(abs(i - j) <= 20 for j in mi): continue
        dp = after(i); out['minor'].append({'date': D[i].isoformat(), 'depth150': None if dp is None else round(dp, 2), 'descended': None if dp is None else bool(dp <= -0.5)})
    thr = float(np.nanpercentile(u[cold], 80))
    for i in spaced(runs((S['nam10'] >= 1.5) & (u >= thr) & cold, 5), 20):
        dp = after(i); out['strong'].append({'date': D[i].isoformat(), 'depth150': None if dp is None else round(dp, 2), 'descended': None if dp is None else bool(dp >= 0.5)})
    out['u_threshold_strong'] = round(thr, 1); return out

# ---------------------------------------------------------------- derive: one table of daily indices, the events, the targets
def stage_derive(base=(1991, 2020)):
    import glob
    Y = sorted(int(os.path.basename(f)[5:9]) for f in glob.glob(os.path.join(OUT, 'ncep_*.npz')))
    if not Y: raise SystemExit('nessun anno della rianalisi in ' + OUT)
    parts = [np.load(os.path.join(OUT, f'ncep_{y}.npz')) for y in Y]; ords = np.concatenate([p['days'] for p in parts]); o = np.argsort(ords); ords = ords[o]
    cat = lambda k: np.concatenate([p[k] for p in parts])[o]
    D = [dt.date.fromordinal(int(x)) for x in ords]; doy = np.array([d.timetuple().tm_yday for d in D]); yr = np.array([d.year for d in D]); mon = np.array([d.month for d in D])
    bs = (yr >= base[0]) & (yr <= base[1])
    if bs.sum() < 365 * 5: bs = np.ones(len(D), bool); log('base 1991-2020 incompleta: uso tutti gli anni presenti')
    S = {}; raw = {k: cat(k).astype(float) for k in parts[0].files if parts[0][k].ndim == 1 and k != 'days'}
    for L in LEVS:
        mu, sd = harm_fit(raw[f'pch{L}'], doy, bs); S[f'nam{L}'] = -(raw[f'pch{L}'] - mu[doy - 1]) / sd[doy - 1]
    for k in ('u60_10', 'u60_100', 'hf100', 'hf100_w1', 'hf100_w2', 'z10w1', 'z10w2'): S[k] = raw[k]
    for k in ('u60_10', 'u60_100', 'tcap10', 'hf100'):
        mu, sd = harm_fit(raw[k], doy, bs); S[k + '_z'] = (raw[k] - mu[doy - 1]) / sd[doy - 1]
    for k in ('hf100', 'hf100_w1', 'hf100_w2'):       # 40-day running sum of the anomaly (the push of the waves that the vortex has received)
        mu, _ = harm_fit(raw[k], doy, bs); a = np.nan_to_num(raw[k] - mu[doy - 1]); c = np.cumsum(np.concatenate([[0], a])); s = c[40:] - c[:-40]; S[k + '_40'] = np.concatenate([np.full(39, np.nan), s])
    for nm in BOX:
        for q in ('v', 'lat', 'lon'):
            x = raw[f'c_{nm}_{q}']; mu, sd = harm_fit(x, doy, bs); S[f'c_{nm}_{q}'] = x; S[f'c_{nm}_{q}_z'] = (x - mu[doy - 1]) / sd[doy - 1]
    meta = {'years': [int(Y[0]), int(Y[-1])], 'base': list(base), 'checks': {}, 'sources': {}}
    # ---- the text indices on the same daily axis
    rawd = os.path.join(OUT, 'raw'); rd = lambda k: open(os.path.join(rawd, k + '.txt'), encoding='utf-8', errors='replace').read() if os.path.exists(os.path.join(rawd, k + '.txt')) else None
    def daily(m): return np.array([m.get(int(x), np.nan) for x in ords], float)
    def monthly(m, shift=0): return np.array([m.get((d.year, d.month), np.nan) for d in D], float)
    for k in ('ao', 'nao', 'pna'):
        t = rd(k + '_d')
        if t: S[k + '_cpc'] = daily(p_daily(t)); meta['sources'][k + '_cpc'] = int(np.isfinite(S[k + '_cpc']).sum())
    t = rd('tele_m'); TEL = p_tele(t) if t else {}
    for n, m in TEL.items(): S[n.lower() + '_m'] = monthly(m)
    t = rd('nino_m'); S['nino34'] = monthly(p_nino(t)) if t else np.full(len(D), np.nan)
    for k in ('qbo30', 'qbo50', 'solar_m'):
        t = rd(k); S[k.replace('_m', '')] = monthly(p_table(t, bad=-900)) if t else np.full(len(D), np.nan)
    t = rd('mjo'); R = p_rmm(t) if t else {}
    S['mjo_phase'] = np.array([R.get(int(x), (np.nan, np.nan))[0] for x in ords], float); S['mjo_amp'] = np.array([R.get(int(x), (np.nan, np.nan))[1] for x in ords], float)
    t = rd('snow_wk')
    if t:
        W = p_snow_wk(t); ks = np.array(sorted(W)); vs = np.array([W[k] for k in ks]); x = np.interp(ords, ks, vs, left=np.nan, right=np.nan); S['snow_km2'] = x
        mu, sd = harm_fit(x, doy, bs & np.isfinite(x)); S['snow_z'] = (x - mu[doy - 1]) / sd[doy - 1]
        adv = np.full(len(D), np.nan); adv[28:] = x[28:] - x[:-28]; S['snow_adv28'] = adv                                   # advance in the last 4 weeks
        octm = {y: np.nanmean(x[(yr == y) & (mon == 10)]) for y in set(yr) if ((yr == y) & (mon == 10)).any()}; ov = np.array([v for v in octm.values() if np.isfinite(v)])
        S['snow_oct_z'] = np.array([(octm.get(d.year if d.month >= 10 else d.year - 1, np.nan) - ov.mean()) / ov.std() if len(ov) > 5 else np.nan for d in D])   # October extent of this cold season
    # ---- teleconnections projected on the daily 500 hPa height (pattern = regression of the monthly height on the monthly CPC index, by calendar month, 3-month window)
    Z = f16(cat('z500d'), SC['z500']); G = Z.reshape(len(D), -1); wq = np.sqrt(np.repeat(np.cos(np.radians(ZD_LAT)).clip(0.05), len(ZD_LON)))
    mu = np.stack([harm_fit(G[:, g], doy, bs)[0] for g in range(G.shape[1])], 1); A = (G - mu[doy - 1]) * wq
    ym = sorted(set(zip(yr.tolist(), mon.tolist()))); Am = np.stack([A[(yr == y) & (mon == m)].mean(0) for y, m in ym]); ymy = np.array([y for y, m in ym]); ymm = np.array([m for y, m in ym])
    for n in ('NAO', 'EA', 'SCAND', 'EAWR', 'POL', 'PNA'):
        if n not in TEL: continue
        idx = np.array([TEL[n].get(k, np.nan) for k in ym]); proj = np.full(len(D), np.nan)
        for m in range(1, 13):
            win = np.isin(ymm, [(m - 2) % 12 + 1, m, m % 12 + 1]) & np.isfinite(idx) & (ymy >= base[0]) & (ymy <= base[1])
            if win.sum() < 20: continue
            pat = (Am[win] * (idx[win] - idx[win].mean())[:, None]).sum(0) / ((idx[win] - idx[win].mean()) ** 2).sum(); dm = mon == m; proj[dm] = A[dm] @ pat / (pat @ pat)
        mu2, sd2 = harm_fit(proj, doy, bs & np.isfinite(proj)); S[n.lower() + '_z500'] = (proj - mu2[doy - 1]) / sd2[doy - 1]
        pm = np.array([np.nanmean(S[n.lower() + '_z500'][(yr == y) & (mon == m)]) for y, m in ym]); ok = np.isfinite(pm) & np.isfinite(idx) & np.isin(ymm, [10, 11, 12, 1, 2, 3, 4])
        meta['checks'][f'{n}: mesi Ott-Apr, correlazione tra indice proiettato e indice CPC'] = round(float(np.corrcoef(pm[ok], idx[ok])[0, 1]), 2) if ok.sum() > 20 else None
    for k in ('nao', 'pna'):
        if k + '_cpc' in S and k + '_z500' in S:
            ok = np.isfinite(S[k + '_cpc']) & np.isfinite(S[k + '_z500']); meta['checks'][f'{k.upper()}: correlazione giornaliera tra proiezione e CPC'] = round(float(np.corrcoef(S[k + '_cpc'][ok], S[k + '_z500'][ok])[0, 1]), 2)
    if 'ao_cpc' in S:
        ok = np.isfinite(S['ao_cpc']); meta['checks']['AO CPC contro NAM a 1000 hPa (giornaliera)'] = round(float(np.corrcoef(S['ao_cpc'][ok], S['nam1000'][ok])[0, 1]), 2)
    # ---- events, and the comparison with the published list
    E = events(ords, {'u60_10': S['u60_10'], 'nam10': S['nam10'], 'nam150': S['nam150'], 'tcap10_z': S['tcap10_z'], 'z10w1': S['z10w1'], 'z10w2': S['z10w2']})
    t = rd('ssw_csl')
    if t:
        ref = [dt.date.fromisoformat(x) for x in p_ssw(t)]; mine = [dt.date.fromisoformat(e['date']) for e in E['major']]; near = lambda d, L, n: any(abs((d - x).days) <= n for x in L)
        last = max(ref) if ref else None; mine_c = [d for d in mine if last and d <= last + dt.timedelta(days=30)]
        E['compare_csl'] = {'dates_in_page': len(ref), 'mine_until_last_listed': len(mine_c), 'mine_within_5_days_of_a_listed_date': sum(near(d, ref, 5) for d in mine_c),
                            'mine_not_in_page': [d.isoformat() for d in mine_c if not near(d, ref, 5)], 'note': 'the page lists the dates of several reanalyses: a date of mine counts as found when any column has one within 5 days'}
    else: E['compare_csl'] = None
    json.dump(E, open(os.path.join(OUT, 'events.json'), 'w'), indent=1)
    np.savez_compressed(os.path.join(OUT, 'daily.npz'), ords=ords, **{k: np.asarray(v, np.float32) for k, v in S.items()})
    # ---- targets: anomalies by pentad (base years), hemisphere and Europe, and the series of the regions
    T = {}; py = np.repeat(np.array(Y), 73); pp = np.tile(np.arange(73), len(Y)); pb = (py >= base[0]) & (py <= base[1])
    if pb.sum() < 73 * 5: pb = np.ones(len(py), bool)
    def anom(F):
        out = np.full(F.shape, np.nan, np.float32)
        for p in range(73):
            m = pp == p; c = np.nanmean(F[m & pb], 0); out[m] = F[m] - c
        return out
    for dom in ('nh', 'eu'):
        for v in ('z500', 'slp', 't2m', 'pr'):
            F = np.concatenate([f16(p[f'{dom}_{v}'], SC[v]) for p in parts]); T[f'{dom}_{v}'] = i16(anom(F), SC[v])
    cy = sorted(int(os.path.basename(f)[4:8]) for f in glob.glob(os.path.join(OUT, 'cpc_*.npz')))
    reg = {}
    def box_mean(F, lat, lon, b):
        mi = (lat >= b[0]) & (lat <= b[1]); mj = (lon >= b[2]) & (lon <= b[3]); w = np.cos(np.radians(lat[mi]))[:, None] * np.ones(mj.sum())
        Q = F[:, mi][:, :, mj]; ok = np.isfinite(Q); return np.where(ok.any((1, 2)), (np.where(ok, Q, 0) * w).sum((1, 2)) / np.maximum((ok * w).sum((1, 2)), 1e-9), np.nan)
    eu = {v: f16(T['eu_' + v], SC[v]) for v in ('z500', 'slp', 't2m', 'pr')}
    for r, b in REG.items():
        for v in ('t2m', 'pr', 'z500', 'slp'): reg[f'{r}|{v}|ncep'] = box_mean(eu[v], EU_LAT, EU_LON, b)
    if cy:
        cp = {y: np.load(os.path.join(OUT, f'cpc_{y}.npz')) for y in cy}
        for v, sc in (('pr', SC['pr']), ('tx', SC['tx'])):
            F = np.concatenate([f16(cp[y][v], sc) if y in cp else np.full((73, len(CP_LAT), len(CP_LON)), np.nan, np.float32) for y in Y]); An = anom(F); T['cpc_' + v] = i16(An, sc)
            for r, b in REG.items(): reg[f'{r}|{"t2m" if v == "tx" else "pr"}|cpc'] = box_mean(An, CP_LAT, CP_LON, b)
    np.savez_compressed(os.path.join(OUT, 'targets.npz'), year=py.astype(np.int16), pentad=pp.astype(np.int8), reg_names=np.array(sorted(reg)), reg=np.stack([reg[k] for k in sorted(reg)]).astype(np.float32),
                        nh_lat=NH_LAT, nh_lon=NH_LON, eu_lat=EU_LAT, eu_lon=EU_LON, cp_lat=CP_LAT, cp_lon=CP_LON, scale=json.dumps(SC), **T)
    meta['events'] = {k: len(v) for k, v in E.items() if isinstance(v, list)}; meta['series'] = sorted(S); meta['cpc_years'] = [cy[0], cy[-1]] if cy else None
    json.dump(meta, open(os.path.join(OUT, 'meta.json'), 'w'), indent=1, ensure_ascii=False); log('derive:', json.dumps(meta['events']), 'controlli', json.dumps(meta['checks'], ensure_ascii=False))

# ---------------------------------------------------------------- SEAS5 hindcasts (monthly ensemble means), to ask what the models miss
def stage_c3s():
    import cdsapi, eccodes
    c = cdsapi.Client(url='https://cds.climate.copernicus.eu/api', key=os.environ['CDSAPI_KEY'], quiet=True); os.makedirs(OUT, exist_ok=True)
    f = os.path.join(OUT, 'c3s_hind.npz'); done = dict(np.load(f)) if os.path.exists(f) else {}
    lat = np.arange(20, 90.01, 2.5)[::-1]; lon = np.arange(-180, 180, 2.5)
    for im in (10, 11, 12, 1, 2, 3):
        for kind, ds, var in (('sl', 'seasonal-monthly-single-levels', ['2m_temperature', 'mean_sea_level_pressure', 'total_precipitation']), ('pl', 'seasonal-monthly-pressure-levels', ['geopotential'])):
            key = f'{kind}_{im:02d}'
            if key in done: continue
            rq = {'originating_centre': 'ecmwf', 'system': '51', 'variable': var, 'product_type': ['ensemble_mean'], 'year': [str(y) for y in range(1993, 2017)], 'month': [f'{im:02d}'],
                  'leadtime_month': ['1', '2', '3', '4'], 'area': [90, -180, 20, 180], 'grid': ['2.5', '2.5'], 'data_format': 'grib'}
            if kind == 'pl': rq['pressure_level'] = ['500']
            p = f'/tmp/c3s_{key}.grib'; ok = False
            for k in range(20):
                try: c.retrieve(ds, rq, p); ok = True; break
                except Exception as e:
                    log('C3S', key, 'tentativo', k, str(e)[:160])
                    if 'queued' in str(e).lower(): time.sleep(300); continue
                    if k >= 2: break
                    time.sleep(60)
            if not ok: log('C3S', key, 'non scaricato'); continue
            A = {}
            with open(p, 'rb') as fh:
                while True:
                    g = eccodes.codes_grib_new_from_file(fh)
                    if g is None: break
                    sn = eccodes.codes_get(g, 'shortName'); y = eccodes.codes_get(g, 'dataDate') // 10000; ld = eccodes.codes_get(g, 'forecastMonth') if eccodes.codes_is_defined(g, 'forecastMonth') else 0
                    v = eccodes.codes_get_values(g).reshape(len(lat), len(lon)); A[(sn, y, ld)] = v.astype(np.float32); eccodes.codes_release(g)
            names = sorted({k[0] for k in A}); ys = sorted({k[1] for k in A}); lds = sorted({k[2] for k in A})
            arr = np.full((len(names), len(ys), len(lds), len(lat), len(lon)), np.nan, np.float32)
            for (sn, y, ld), v in A.items(): arr[names.index(sn), ys.index(y), lds.index(ld)] = v
            done[key] = arr.astype(np.float16) if kind == 'sl' else arr; done[key + '_names'] = np.array(names); done[key + '_years'] = np.array(ys); done[key + '_leads'] = np.array(lds)
            np.savez_compressed(f, lat=lat, lon=lon, **{k: v for k, v in done.items() if k not in ('lat', 'lon')}); log('C3S', key, arr.shape, 'kB', os.path.getsize(f) // 1024); os.remove(p)

# ---------------------------------------------------------------- probe
def stage_probe():
    # which copy of the daily pressure levels answers from here (real GET of the first bytes: some hosts refuse HEAD)
    for u in [h + p for h in ('https://psl.noaa.gov/thredds/fileServer/Datasets/', 'https://www.psl.noaa.gov/thredds/fileServer/Datasets/', 'https://downloads.psl.noaa.gov/Datasets/', 'http://downloads.psl.noaa.gov/Datasets/')
              for p in ('ncep.reanalysis/Dailies/pressure/hgt.2010.nc', 'ncep.reanalysis.dailyavgs/pressure/hgt.2010.nc', 'ncep.reanalysis2/Dailies/pressure/hgt.2010.nc', 'ncep.reanalysis2.dailyavgs/pressure/hgt.2010.nc', 'ncep.reanalysis2/pressure/hgt.2010.nc')] + [
              'https://psl.noaa.gov/thredds/dodsC/Datasets/ncep.reanalysis/Dailies/pressure/hgt.2010.nc.dds', 'https://psl.noaa.gov/thredds/dodsC/Datasets/ncep.reanalysis2/Dailies/pressure/hgt.2010.nc.dds',
              'https://storage.googleapis.com/gcp-public-data-arco-era5/ar/1959-2023_01_10-wb13-6h-64x32_equiangular_conservative.zarr/.zmetadata', 'https://storage.googleapis.com/weatherbench2/datasets/era5/1959-2023_01_10-6h-64x32_equiangular_conservative.zarr/.zmetadata', 'https://storage.googleapis.com/weatherbench2/datasets/era5/1959-2023_01_10-wb13-6h-1440x721.zarr/.zmetadata']:
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={**UA, 'Range': 'bytes=0-4095'}), timeout=40) as r: b = r.read(3000); print('  SI ', r.status, r.headers.get('Content-Range') or r.headers.get('Content-Length'), u, '' if b[:3] in (b'CDF', b'\x89HD') else b[:160], flush=True)
        except Exception as e: print('  no ', str(e)[:60], u, flush=True)
    tot = 0; y = 1990
    for grp, FL in (('rianalisi NCEP/NCAR (un anno)', NCEP_FILES), ('CPC pluviometri e temperature (un anno)', CPC_FILES)):
        s = 0
        for k, (rel, _) in FL.items():
            r = None
            for b in PSL:
                try: r = http(b + rel.format(y=y), 60, head=True); break
                except Exception as e: r = str(e)[:80]
            print(f'  {k:7s}', r if isinstance(r, str) else f'{r[0]} {r[1] / 1e6:.0f} MB'); s += 0 if isinstance(r, str) else r[1]
        print(grp, f'{s / 1e6:.0f} MB per anno'); tot += s
    for k, urls in TEXT.items():
        r = None
        for u in urls:
            try: r = http(u, 60, head=True); break
            except Exception as e: r = str(e)[:80]
        print(f'  {k:9s}', r if isinstance(r, str) else f'{r[0]} {r[1] / 1e3:.0f} kB')

# ---------------------------------------------------------------- tests on invented fields
def synth_year(y, rng, ssw=None, strong=None, final=None, nao=None):
    """one year of invented fields with known answers: a vortex whose wind follows a prescribed curve, waves 1 and 2 of known size, a low at a known place"""
    days = [dt.date(y, 1, 1) + dt.timedelta(days=i) for i in range((dt.date(y + 1, 1, 1) - dt.date(y, 1, 1)).days)]; n = len(days)
    lat = np.arange(20, 90.01, 2.5); lon = np.arange(0, 360, 2.5); lam = np.radians(lon)[None, None, :]; ph = lat[None, :, None]
    doy = np.arange(n); u = 5 + 25 * np.cos(2 * np.pi * (doy - 15) / 365.0) + rng.normal(0, 1.0, n)        # westerly in winter, weak easterly in summer
    for d0, d1, val in (ssw or []) + (strong or []) + (final or []): u[(doy >= d0) & (doy <= d1)] = val
    A, B, C, Dd = 6.0, 4.0, 3.0, 2.0     # v = A cos(l) + C cos(2l), T = B cos(l) + Dd cos(2l) + mean  ->  flux: wave 1 = AB/2, wave 2 = C Dd/2
    v100 = np.broadcast_to(A * np.cos(lam) + C * np.cos(2 * lam), (n, len(lat), len(lon))).copy(); t100 = np.broadcast_to(210 + B * np.cos(lam) + Dd * np.cos(2 * lam), (n, len(lat), len(lon))).copy()
    cap = np.clip((ph - 55) / 30, 0, 1)
    H = np.zeros((n, len(LEVS), len(lat), len(lon)), np.float32)
    for k, L in enumerate(LEVS):
        base = {1000: 100, 500: 5500, 250: 10300, 150: 13500, 100: 16000, 50: 20400, 10: 30500}[L]; amp = 40 * (1 + (k / 2))
        H[:, k] = base - (u[:, None, None] - 5) * amp / 25 * cap + (300 * np.cos(lam) + 150 * np.cos(2 * lam)) * (L == 10)
    if nao is not None:      # a north-south dipole over the Atlantic at 500 hPa, as large as the index of the day
        dip = (np.exp(-((ph - 65) / 10) ** 2) - np.exp(-((ph - 40) / 10) ** 2)) * np.exp(-((((lon[None, None, :] - 330 + 180) % 360) - 180) / 40) ** 2)
        H[:, LEVS.index(500)] -= (60 * np.asarray(nao)[:, None, None] * dip).astype(np.float32)
    u10 = np.broadcast_to(u[:, None, None], (n, len(lat), len(lon))).copy(); t10 = np.broadcast_to((220 - 0.8 * u)[:, None, None], (n, len(lat), len(lon))).copy()
    slp = 1015 + np.zeros((n, len(lat), len(lon)), np.float32); gauss = lambda la0, lo0, dep, w=1.0: dep * np.exp(-(((lat[None, :, None] - la0) / (6 * w)) ** 2 + ((((lon[None, None, :] - lo0 + 180) % 360) - 180) / (9 * w)) ** 2))
    slp = slp - gauss(62.5, 335, 30) + gauss(35, 330, 12) - gauss(50, 185, 25) + gauss(50, 100, 20) + gauss(60, 60, 8) - gauss(42.5, 10, 6, 0.3) - gauss(37.5, 20, 5, 0.3)
    t2 = 10 - 0.4 * (ph - 20) + np.zeros((n, len(lat), len(lon)), np.float32) + 8 * np.cos(2 * np.pi * (doy[:, None, None] - 200) / 365.0); pr = np.full((n, len(lat), len(lon)), 2.0, np.float32)
    return {'hgt': (H, lat, lon), 'u10': (u10, lat, lon), 'u100': (u10 * 0.5, lat, lon), 't10': (t10, lat, lon), 't100': (t100, lat, lon), 'v100': (v100, lat, lon), 'slp': (slp, lat, lon), 't2m': (t2, lat, lon), 'prate': (pr, lat, lon)}, days, u

def test():
    global OUT
    res = []
    def chk(c, m): res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + m)
    rng = np.random.default_rng(3)
    # 1. heat flux and waves
    Fd, days, u = synth_year(2001, rng); hf, w1, w2 = heatflux(Fd['v100'][0], Fd['t100'][0], Fd['v100'][1])
    chk(abs(hf[0] - 15) < 1e-3 and abs(w1[0] - 12) < 1e-3 and abs(w2[0] - 3) < 1e-3, f'heat flux: total {hf[0]:.3f} (15), wave 1 {w1[0]:.3f} (12), wave 2 {w2[0]:.3f} (3)')
    a1, a2 = waves(300 * np.cos(np.radians(np.arange(0, 360, 2.5))) + 150 * np.cos(2 * np.radians(np.arange(0, 360, 2.5)))); chk(abs(a1 - 300) < 1e-6 and abs(a2 - 150) < 1e-6, 'wave amplitudes 300 and 150 found')
    # 2. pressure centres at the known places
    R = reduce_year(Fd, days)
    exp = {'islanda': (62.5, -25), 'azzorre': (35, -30), 'aleutine': (50, -175), 'siberia': (50, 100), 'urali': (60, 60), 'genova': (42.5, 10), 'ionio': (37.5, 20)}
    chk(all(abs(R[f'c_{k}_lat'][10] - a) < 1e-3 and abs(R[f'c_{k}_lon'][10] - b) < 1e-3 for k, (a, b) in exp.items()), 'the seven pressure centres are found at their latitude and longitude')
    chk(abs(R['c_islanda_v'][10] - (1015 - 30)) < 1.0 and abs(R['c_siberia_v'][10] - 1035) < 1.0, 'depth of the Icelandic low and height of the Siberian high')
    chk(abs(R['u60_10'][40] - u[40]) < 1e-3 and R['z500d'].shape == (len(days), 15, 36) and R['nh_t2m'].shape == (73, 15, 72) and R['eu_slp'].shape == (73, 20, 29), 'wind at 60N read back; shapes of the small grids')
    chk(pentad_of(dt.date(2000, 2, 29)) == pentad_of(dt.date(2000, 2, 28)) == 11 and pentad_of(dt.date(2000, 12, 31)) == 72 and pentad_of(dt.date(2001, 1, 5)) == 0, 'pentads: 29 February with 28 February, 73 in a year')
    g = regrid(np.arange(8, dtype=float)[None, :] * np.ones((3, 1)), np.array([0., 10, 20]), np.arange(0, 360, 45.0), [5.0], [22.5, 337.5, -22.5]); chk(np.allclose(g, [[0.5, 3.5, 3.5]]), 'interpolation, also across Greenwich')
    # 3. events on a prescribed wind: 12 winters in a row
    import tempfile, shutil
    tmp = tempfile.mkdtemp(); old = OUT; OUT = tmp
    plan = {2003: dict(ssw=[(20, 35, -8.0)]),                                  # major warming, 21 January 2003
            2004: dict(ssw=[(40, 48, -5.0), (55, 60, -4.0)]),                  # two reversals 6 days apart: one event (10 February 2004)
            2005: dict(final=[(80, 200, -6.0)]),                               # reversal on 22 March with no return: final warming, not counted
            2006: dict(ssw=[(5, 12, -6.0), (45, 52, -7.0)]),                   # two events 32 westerly days apart: both counted (6 January, 15 February)
            2007: dict(strong=[(10, 40, 58.0)])}                               # a strong vortex in January
    os.makedirs(os.path.join(tmp, 'raw')); true = {}; tele = []; dly = []; r2 = np.random.default_rng(11); x = 0.0
    for y in range(1998, 2010):
        nd = (dt.date(y + 1, 1, 1) - dt.date(y, 1, 1)).days; nao = np.zeros(nd)
        for k in range(nd): x = 0.9 * x + r2.normal(0, 0.45); nao[k] = x          # a red-noise index, hidden in the 500 hPa height
        Fd, days, u = synth_year(y, np.random.default_rng(y), nao=nao, **plan.get(y, {})); np.savez_compressed(os.path.join(tmp, f'ncep_{y}.npz'), **reduce_year(Fd, days))
        for d, v in zip(days, nao): true[d.toordinal()] = v; dly.append(f'{d.year} {d.month} {d.day} {v:.3f}')
        for m in range(1, 13): tele.append(f"{y} {m:2d} {np.mean([v for d, v in zip(days, nao) if d.month == m]):6.2f} " + ' '.join(['0.00'] * 9) + ' 50.0')
    open(os.path.join(tmp, 'raw', 'tele_m.txt'), 'w').write('\n'.join(tele)); open(os.path.join(tmp, 'raw', 'nao_d.txt'), 'w').write('\n'.join(dly))
    open(os.path.join(tmp, 'raw', 'ssw_csl.txt'), 'w').write('<td>21-JAN-03</td><td>12 Feb 2004</td><td>6-JAN-06</td><td>15-FEB-06</td><td>24-FEB-84</td>')
    stage_derive(base=(1998, 2009)); E = json.load(open(os.path.join(tmp, 'events.json'))); mj = [e['date'] for e in E['major']]
    chk(mj == ['2003-01-21', '2004-02-10', '2006-01-06', '2006-02-15'], f'major warmings: {mj}')
    chk(E['final'] == ['2005-03-22'], f"final warming kept apart: {E['final']}")
    chk(len(E['strong']) == 1 and E['strong'][0]['date'][:7] == '2007-01', f"strong vortex: {[e['date'] for e in E['strong']]}")
    chk(all(e['type'] == 'displacement' and e['w2_w1'] == 0.5 for e in E['major']), 'wave 1 twice wave 2 in the invented fields: every event is a displacement, ratio 0.5')
    c = E['compare_csl']; chk(c['dates_in_page'] == 5 and c['mine_within_5_days_of_a_listed_date'] == 4 and not c['mine_not_in_page'], f'comparison with a published list: {c["mine_within_5_days_of_a_listed_date"]} of {c["mine_until_last_listed"]} within 5 days')
    Dl = np.load(os.path.join(tmp, 'daily.npz')); o = Dl['ords']; i = int(np.where(o == dt.date(2003, 1, 25).toordinal())[0][0]); j = int(np.where(o == dt.date(2007, 1, 25).toordinal())[0][0])
    chk(Dl['nam10'][i] < -2 and Dl['nam10'][j] > 1.5 and abs(np.nanmean(Dl['nam10'])) < 0.2, f"NAM10 during the warming {Dl['nam10'][i]:.1f}, during the strong vortex {Dl['nam10'][j]:.1f}, mean {np.nanmean(Dl['nam10']):.2f}")
    chk(abs(np.nanmean(Dl['hf100_40'][200:])) < 1e-3, 'heat flux constant in the invented fields: its 40-day anomaly sum is zero')
    tv = np.array([true[int(q)] for q in o]); cc = float(np.corrcoef(tv, Dl['nao_z500'])[0, 1]); mt = json.load(open(os.path.join(tmp, 'meta.json')))
    chk(cc > 0.97 and np.allclose(Dl['nao_cpc'], tv, atol=1e-3), f'an index hidden in the 500 hPa height is found again by the daily projection: correlation {cc:.3f}; checks written: {list(mt["checks"].values())}')
    Tg = np.load(os.path.join(tmp, 'targets.npz')); chk(Tg['nh_t2m'].shape == (12 * 73, 15, 72) and Tg['reg'].shape[0] == len(REG) * 4 and float(np.nanmax(np.abs(f16(Tg['eu_t2m'], SC['t2m'])))) < 0.2 and float(np.nanstd(f16(Tg['nh_z500'], SC['z500']))) > 1, 'targets: shapes, 12 regions x 4 fields, anomalies of a repeating year are zero')
    # 4. resumable: a year already there is not read again
    t0 = os.path.getmtime(os.path.join(tmp, 'ncep_2001.npz')); stage_ncep(2001, 2001); chk(os.path.getmtime(os.path.join(tmp, 'ncep_2001.npz')) == t0, 'a year already written is skipped')
    # 5. parsers
    chk(p_daily('1950  1  1 -2.511\n1950,1,2,0.5\n2020 02 29 -99.9\n')[dt.date(1950, 1, 2).toordinal()] == 0.5 and len(p_daily('year,month,day,ao\n1950,1,1,-2.5')) == 1, 'daily index: spaces or commas, header ignored')
    tl = p_tele('yyyy mm   NAO    EA    WP   EP/NP  PNA  EA/WR  SCA   TNH   POL   PT  Expl.Var.\n1950  1  0.56 -3.45 -1.44 -0.02 -2.82  3.17  0.28  1.32 -1.07 -99.90  61.1\n'); chk(tl['SCAND'][(1950, 1)] == 0.28 and tl['EAWR'][(1950, 1)] == 3.17 and np.isnan(tl['PT'][(1950, 1)]), 'monthly teleconnections: columns in place, -99.9 is missing')
    chk(p_table('1979  -3.5 1.2 3 4 5 6 7 8 9 10 11 -999.0\n', bad=-900)[(1979, 2)] == 1.2 and p_nino('1982  12  24.1  1.5  27.9  2.9  29.2  0.7  29.0  2.4\n')[(1982, 12)] == 2.4, 'year x month tables and the Nino file')
    r = p_rmm('1974 6 1 1.63 0.20 5 1.64 Final_value\n1978 3 17 1.E36 1.E36 999 1.E36 Missing\n'); chk(list(r.values()) == [(5, 1.64)], 'MJO: phase and amplitude, missing days dropped')
    chk(list(p_snow_wk('1979 2 27000000\n').keys()) == [dt.date(1979, 1, 8).toordinal()], 'weekly snow: week 2 starts on 8 January')
    # 6. a real file in the layout of NOAA PSL (latitudes from north to south, packed shorts), if netCDF4 is installed
    try:
        import netCDF4
        p = os.path.join(tmp, 'hgt.2001.nc'); lat = np.arange(90, -90.01, -2.5); lon = np.arange(0, 360, 2.5); lev = [1000, 925, 850, 700, 600, 500, 400, 300, 250, 200, 150, 100, 70, 50, 30, 20, 10]
        with netCDF4.Dataset(p, 'w') as nc:
            for d, n in (('time', 3), ('level', len(lev)), ('lat', len(lat)), ('lon', len(lon))): nc.createDimension(d, n)
            nc.createVariable('lat', 'f4', ('lat',))[:] = lat; nc.createVariable('lon', 'f4', ('lon',))[:] = lon; nc.createVariable('level', 'f4', ('level',))[:] = lev
            tv = nc.createVariable('time', 'f8', ('time',)); tv.units = 'hours since 1800-01-01 00:00:0.0'; tv[:] = [(dt.date(2001, 1, 1 + k) - dt.date(1800, 1, 1)).days * 24 for k in range(3)]
            v = nc.createVariable('hgt', 'i2', ('time', 'level', 'lat', 'lon'), zlib=True); v.scale_factor = 1.0; v.add_offset = 16000.0
            v[:] = np.broadcast_to((np.array(lev)[None, :, None, None] * 0 + 5000) + lat[None, None, :, None] * 10 + np.arange(3)[:, None, None, None], (3, len(lev), len(lat), len(lon)))
        A, la, lo, dd = nc_read(p, 'hgt', [500, 10], 20); chk(A.shape == (3, 2, 29, 144) and la[0] == 20 and la[-1] == 90 and abs(A[1, 0, -1, 0] - (5000 + 900 + 1)) < 1e-3 and dd[2] == dt.date(2001, 1, 3), 'a file in the PSL layout is read: levels by value, latitudes turned to ascending, dates')
    except ImportError: print('SKIP netCDF4 non installato: la lettura dei file non è stata provata')
    OUT = old; shutil.rmtree(tmp); print(f'RESULT {sum(res)}/{len(res)} passed'); return all(res)

if __name__ == '__main__':
    a = sys.argv[1:]
    if not a or a[0] in ('-h', '--help'): print(__doc__)
    elif a[0] == '--test': sys.exit(0 if test() else 1)
    elif a[0] == 'probe': stage_probe()
    elif a[0] == 'text': stage_text()
    elif a[0] == 'ncep': stage_ncep(int(a[1]), int(a[2]))
    elif a[0] == 'cpc': stage_cpc(int(a[1]), int(a[2]))
    elif a[0] == 'c3s': stage_c3s()
    elif a[0] == 'derive': stage_derive()
    else: raise SystemExit('fase sconosciuta: ' + a[0])

"""High-resolution maps from the DWD models: ICON-D2 for Germany, Austria, Switzerland and Benelux (MODEL=d2, 2.2 km, 48 h)
and ICON-EU for France, Spain, Portugal, the UK and Ireland (MODEL=eu, 6.5 km, 72 h). Based on ICON-D2 (Deutscher Wetterdienst, about 2.2 km, open data,
CC BY 4.0, "Datenbasis: Deutscher Wetterdienst"): accumulated precipitation (mm) and fresh snow (cm) per day and over the whole
run (+48 h), for the whole area and four zoomed areas. Same drawing as the Italian ICON-2I maps (tools/icon2i.py).
Writes OUT/{var}_{area}_{period}.png and OUT/index.json; published on the branch 'icond2'.
Usage: python tools/icon_d2.py OUTDIR"""
import os, sys, json, time, bz2, datetime as dt, urllib.request, urllib.error
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1] if len(sys.argv) > 1 else '/tmp/icond2'
# drawing helpers of the Italian maps, run with this area's geography
os.environ['DEM'] = '/nonexistent'   # no Copernicus relief outside Italy yet
NS = {'__name__': 'icon2i_shared', '__file__': os.path.join(HERE, 'icon2i.py')}
argv = sys.argv[:]; sys.argv = [sys.argv[0], OUT]
exec(compile(open(os.path.join(HERE, 'icon2i.py')).read().split('\ndef main():')[0], 'icon2i.py', 'exec'), NS); sys.argv = argv
log = lambda *a: print('[icon-d2]', *a, flush=True)
UA = {'User-Agent': 'Foreclime/1.0 (github.com/massimilianovitulli/stagionale)'}
def get(u, timeout=300, tries=3):
    if 'weather.gc.ca' in u:   # the MSC Datamart answers GitHub runners reliably only over IPv4
        import subprocess
        for k in range(tries):
            r = subprocess.run(['curl', '-4', '-s', '-f', '-m', str(timeout), '-A', UA['User-Agent'], u], capture_output=True)
            if r.returncode == 0: return r.stdout
            if r.returncode == 22: return None   # 404: not there (yet)
            log('riprovo', u[-60:], 'curl', r.returncode); time.sleep(10 * (k + 1))
        return None
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=timeout) as r: return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            log('riprovo', u[-60:], e); time.sleep(10 * (k + 1))
        except Exception as e: log('riprovo', u[-60:], str(e)[:80]); time.sleep(10 * (k + 1))
    return None
NE = 'https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/'
def gj(n):   # Natural Earth from GitHub: a busy minute is waited out rather than losing the whole run
    for k in range(5):
        raw = get(NE + n)
        if raw: return json.loads(raw)
        log('Natural Earth non letto, riprovo', n); time.sleep(30 * (k + 1))
    raise RuntimeError('Natural Earth non disponibile: ' + n)
MODEL = os.environ.get('MODEL', 'd2')   # d2 = ICON-D2 (2.2 km, 48 h): Germany, Austria, Switzerland, Benelux; eu = ICON-EU (6.5 km, 72 h): western Europe
if MODEL == 'ukv':   # Met Office UKV, 2 km, 54 h runs at 00/06/12/18 on AWS open data (British Crown copyright, CC BY-SA 4.0)
    CC = ('GBR', 'IRL', 'IMN')
    AREAS = {'regnounito': ('Regno Unito e Irlanda', (-10.8, 2.0, 49.8, 59.0)), 'inghilterra': ('Inghilterra e Galles', (-5.9, 2.0, 49.8, 55.9)),
             'scozia': ('Scozia', (-7.9, -0.6, 54.6, 59.0)), 'irlanda': ('Irlanda', (-10.8, -5.3, 51.3, 55.5))}
    HOURS, RUN_STEP, GRID_STEP, BBOX, LABEL, PATH = 48, 6, 0.02, (-11.0, 2.5, 49.5, 60.0), 'UKV', ''
elif MODEL == 'smn':   # WRF of the Servicio Meteorológico Nacional (Argentina), 4 km, 72 h runs at 00/06/12/18 on AWS open data (CC BY 2.5 AR)
    CC = ('ARG', 'CHL', 'URY', 'PRY', 'BOL', 'BRA')
    AREAS = {'argentina': ('Argentina, Cile, Uruguay e Paraguay', (-75.0, -53.0, -55.5, -21.5)), 'buenosaires': ('Buenos Aires, La Plata e Pampa', (-63.5, -56.0, -39.5, -32.5)),
             'cordoba': ('Córdoba e Santa Fe', (-66.5, -59.5, -35.0, -29.0)), 'cuyo': ('Mendoza, San Juan e Cordigliera', (-71.0, -64.5, -37.5, -28.0)),
             'nordovest': ('Nord-ovest (Salta, Jujuy, Tucumán)', (-68.5, -62.0, -28.5, -21.8)), 'nordest': ('Nord-est (Misiones, Corrientes, Chaco)', (-62.0, -53.5, -30.5, -22.0)),
             'patagonia': ('Patagonia (Bariloche, El Calafate, Ushuaia)', (-74.5, -62.0, -55.5, -38.0)), 'santiago': ('Cile centrale (Santiago, Valparaíso)', (-73.0, -69.0, -37.5, -31.5)),
             'uruguay': ('Uruguay', (-58.6, -53.0, -35.2, -29.8)), 'paraguay': ('Paraguay', (-62.7, -54.2, -27.7, -19.2))}
    HOURS, RUN_STEP, GRID_STEP, BBOX, LABEL, PATH = 72, 6, 0.04, (-76.0, -52.0, -56.0, -18.5), 'WRF SMN', ''
elif MODEL == 'hrdps':   # ECCC HRDPS continental, 2.5 km, 48 h runs at 00/06/12/18 on the MSC Datamart (Open Government Licence – Canada)
    CC = ('CAN', 'USA')
    AREAS = {'canada': ('Canada (tutto il paese a sud del 60° parallelo)', (-134.5, -52.0, 41.5, 60.0)), 'canadaovest': ('Canada occidentale (BC e Alberta)', (-134.0, -109.5, 48.2, 60.0)), 'vancouver': ('Vancouver, Whistler e isola di Vancouver', (-128.6, -120.6, 48.2, 51.4)),
             'rocciose': ('Montagne Rocciose (Banff, Jasper, Calgary)', (-121.5, -112.5, 49.0, 54.0)), 'prateria': ('Praterie (Alberta, Saskatchewan, Manitoba)', (-120.0, -88.5, 48.8, 60.0)),
             'ontario': ('Ontario e Grandi Laghi', (-95.5, -74.0, 41.6, 52.0)), 'toronto': ('Toronto, Ottawa e Montréal', (-81.5, -72.5, 42.7, 46.8)),
             'quebec': ('Québec', (-80.0, -63.5, 44.8, 53.0)), 'atlantico': ('Province atlantiche', (-68.5, -52.5, 43.2, 52.0))}
    HOURS, RUN_STEP, GRID_STEP, BBOX, LABEL, PATH = 48, 6, 0.025, (-134.5, -52.0, 41.5, 60.0), 'HRDPS', ''
elif MODEL == 'hrrr':   # NOAA HRRR, 3 km, 48 h runs at 00/06/12/18 on AWS open data (public domain)
    CC = ('USA', 'CAN', 'MEX')
    AREAS = {'usa': ('Stati Uniti (48 stati)', (-125.0, -66.5, 24.3, 49.5)), 'nordovest': ('Nord-ovest (Seattle, Portland)', (-125.0, -116.0, 41.5, 49.2)),
             'california': ('California e Nevada', (-124.6, -114.0, 32.4, 42.1)), 'rocciose': ('Montagne Rocciose (Colorado, Utah, Wyoming)', (-114.2, -102.0, 36.5, 45.2)),
             'sudovest': ('Sud-ovest (Arizona, Nuovo Messico)', (-115.0, -102.5, 30.5, 37.5)), 'pianure': ('Grandi Pianure', (-104.5, -93.0, 33.5, 49.2)),
             'texas': ('Texas e Golfo', (-107.0, -88.5, 25.5, 34.5)), 'midwest': ('Midwest e Grandi Laghi', (-97.5, -80.0, 37.0, 49.2)),
             'nordest': ('Nord-est (New York, Boston, Washington)', (-81.0, -66.5, 38.0, 47.6)), 'sudest': ('Sud-est e Florida', (-92.0, -75.0, 24.3, 37.0))}
    HOURS, RUN_STEP, GRID_STEP, BBOX, LABEL, PATH = 48, 6, 0.03, (-125.5, -66.0, 24.0, 50.0), 'HRRR', ''
elif MODEL == 'hrrrak':   # NOAA HRRR Alaska, 3 km, 48 h runs at 00/06/12/18 (public domain)
    CC = ('USA', 'CAN')
    AREAS = {'alaska': ('Alaska', (-168.0, -129.5, 52.0, 71.5)), 'anchorage': ('Anchorage e Kenai', (-154.5, -145.0, 58.8, 63.2)), 'fairbanks': ('Fairbanks e interno', (-153.0, -140.0, 62.0, 67.5)),
             'juneau': ('Alaska sud-orientale (Juneau)', (-138.5, -129.8, 54.6, 60.2))}
    HOURS, RUN_STEP, GRID_STEP, BBOX, LABEL, PATH = 48, 6, 0.03, (-168.5, -129.0, 51.5, 72.0), 'HRRR Alaska', ''
elif MODEL == 'eu':
    CC = ('FRA', 'ESP', 'PRT', 'GBR', 'IRL', 'AND', 'MCO', 'NOR', 'SWE', 'FIN', 'DNK', 'ISL', 'EST', 'LVA', 'LTU', 'POL', 'CZE', 'SVK', 'HUN', 'SVN', 'HRV',
          'BIH', 'SRB', 'MNE', 'MKD', 'ALB', 'KOS', 'ROU', 'BGR', 'MDA', 'GRC', 'CYP', 'MLT', 'TUR', 'UKR', 'BLR', 'MAR', 'DZA', 'TUN')
    AREAS = {'francia': ('Francia', (-5.2, 9.7, 41.3, 51.2)), 'iberica': ('Spagna e Portogallo', (-9.9, 4.5, 35.8, 44.0)),
             'regnounito': ('Regno Unito e Irlanda', (-10.8, 2.0, 49.8, 59.0)), 'scandinavia': ('Scandinavia e Finlandia', (4.0, 32.0, 54.5, 71.2)),
             'europacentrale': ('Polonia, Cechia, Slovacchia, Ungheria', (12.0, 24.5, 45.6, 55.0)), 'balcani': ('Balcani, Romania e Bulgaria', (13.2, 30.0, 39.6, 48.4)),
             'grecia': ('Grecia, Cipro e Turchia occidentale', (19.2, 35.0, 34.4, 42.2)), 'baltici': ('Paesi baltici', (20.5, 28.6, 53.6, 60.0)),
             'islanda': ('Islanda', (-24.6, -13.2, 63.2, 66.7)), 'marocco': ('Marocco', (-13.4, -0.9, 29.6, 36.0))}
    HOURS, RUN_STEP, GRID_STEP, BBOX, LABEL, PATH = 72, 6, 0.05, (-25.0, 36.0, 29.5, 71.5), 'ICON-EU', 'icon-eu'
    if os.environ.get('ICON_EU_BBOX'): BBOX = tuple(float(x) for x in os.environ['ICON_EU_BBOX'].split(','))   # MV Deep Europa reaches Turkey
else:
    CC = ('DEU', 'AUT', 'CHE', 'LIE', 'BEL', 'NLD', 'LUX')
    HOURS, RUN_STEP, GRID_STEP, BBOX, LABEL, PATH = 48, 3, 0.02, (2.3, 17.7, 45.3, 55.5), 'ICON-D2', 'icon-d2'
    AREAS = {'dach': ('Germania, Austria, Svizzera', (5.6, 17.3, 45.7, 55.1)), 'germanianord': ('Germania nord', (5.8, 15.0, 50.6, 55.1)),
         'germaniasud': ('Germania sud', (5.8, 13.9, 47.2, 50.9)), 'austria': ('Austria', (9.4, 17.2, 46.3, 49.1)), 'svizzera': ('Svizzera', (5.9, 10.6, 45.8, 47.9)), 'benelux': ('Belgio, Paesi Bassi, Lussemburgo', (2.4, 7.3, 49.3, 53.7))}

def geography():
    rings = []
    for f in gj('ne_10m_land.geojson')['features']:
        g = f['geometry']
        if not g: continue
        P = [g['coordinates']] if g['type'] == 'Polygon' else g['coordinates']
        for poly in P:
            r = poly[0]
            ins = lambda q: BBOX[0] - 2 <= q[0] <= BBOX[1] + 2 and BBOX[2] - 2 <= q[1] <= BBOX[3] + 2
            if any(ins(q) for q in r[::10]):   # full detail inside the map, thinned outside (the Eurasia outline is huge)
                rings.append([[round(x, 3), round(y, 3)] for k, (x, y) in enumerate(r) if ins((x, y)) or k % 50 == 0])
    reg = []
    for f in gj('ne_10m_admin_1_states_provinces_lines.geojson')['features']:
        p = f['properties']
        if (p.get('adm0_a3') or p.get('ADM0_A3')) not in CC: continue
        g = f['geometry']
        if not g: continue   # a few Natural Earth lines have no geometry (Oceania)
        parts = [g['coordinates']] if g['type'] == 'LineString' else g['coordinates']
        reg += [[[round(x, 3), round(y, 3)] for x, y in l] for l in parts]
    cities = []
    for f in gj('ne_10m_populated_places_simple.geojson')['features']:
        p = f['properties']
        if p.get('adm0_a3') not in CC or (p.get('pop_max') or 0) < 40000: continue
        cities.append([p['name'], p['latitude'], p['longitude'], p.get('pop_max') or 0, 1 if p.get('adm0cap') == 1 or p.get('pop_max', 0) > 900000 else 0])
    border = []
    for f in gj('ne_10m_admin_0_boundary_lines_land.geojson')['features']:
        g = f['geometry']
        if not g: continue
        parts = [g['coordinates']] if g['type'] == 'LineString' else g['coordinates']
        border += [[[round(x, 3), round(y, 3)] for x, y in l] for l in parts if any(BBOX[0] - 1 <= q[0] <= BBOX[1] + 1 and BBOX[2] - 1 <= q[1] <= BBOX[3] + 1 for q in l)]
    log('geografia', len(rings), 'coste', len(reg), 'confini regionali', len(border), 'confini nazionali', len(cities), 'città')
    return rings, {'reg': reg, 'cities': cities, 'coast': rings, 'border': border}

def periods(run, hours=None):
    hours = hours or HOURS
    P, t, end = [], run, run + dt.timedelta(hours=hours)
    while t < end:
        nxt = min(end, (t + dt.timedelta(days=1)).replace(hour=0))
        if (nxt - t).total_seconds() >= 6 * 3600: P.append((int((t - run).total_seconds() // 3600), int((nxt - run).total_seconds() // 3600)))
        t = nxt
    return P + [(0, hours)]

B = f'https://opendata.dwd.de/weather/nwp/v1/m/{PATH}/p/'   # new layout since 2026: PARAM/r/RUN/s/PTxxxHxxM.grib2
def url(run, var, step): return f'{B}{var.upper()}/r/{run:%Y-%m-%dT%H}%3A00/s/PT{step:03d}H00M.grib2'
# ICON-D2 comes on its native triangular grid: cell centres from the DWD grid file, nearest cell for every point of a 0.02° grid
LAT = np.arange(BBOX[2], BBOX[3], GRID_STEP); LON = np.arange(BBOX[0], BBOX[1], GRID_STEP); _IDX = None
def regrid_index(n):
    global _IDX
    if _IDX is None:
        from scipy.spatial import cKDTree
        def gvals(par):
            import eccodes
            raw = get(f'{B}{par}/r/{RUN:%Y-%m-%dT%H}%3A00/s/PT000H00M.grib2')
            if not raw: return None
            open('/tmp/g.grib2', 'wb').write(raw)
            with open('/tmp/g.grib2', 'rb') as fh:
                g = eccodes.codes_grib_new_from_file(fh)
                try: return eccodes.codes_get_values(g)
                finally: eccodes.codes_release(g)
        clat, clon = gvals('CLAT'), gvals('CLON')
        if clat is None or clon is None:
            import netCDF4
            raw = get('https://opendata.dwd.de/weather/lib/cdo/icon_grid_0047_R19B07_L.nc.bz2', timeout=600) or b''
            log('file griglia', len(raw), raw[:8])
            open('/tmp/d2grid.nc', 'wb').write(bz2.decompress(raw) if raw[:3] == b'BZh' else raw)
            g = netCDF4.Dataset('/tmp/d2grid.nc'); clat, clon = np.degrees(g['clat'][:]), np.degrees(g['clon'][:])
        log('griglia', LABEL, clat.size, 'celle')
        xyz = lambda la, lo: np.c_[np.cos(np.radians(la)) * np.cos(np.radians(lo)), np.cos(np.radians(la)) * np.sin(np.radians(lo)), np.sin(np.radians(la))]
        GLO, GLA = np.meshgrid(LON, LAT); _, idx = cKDTree(xyz(clat, clon)).query(xyz(GLA.ravel(), GLO.ravel()))
        _IDX = (idx.reshape(GLA.shape), clat.size)
    if n != _IDX[1]: raise SystemExit(f'griglia inattesa: {n} punti invece di {_IDX[1]}')
    return _IDX[0]
HRB = 'https://dd.weather.gc.ca/today/model_hrdps/continental/2.5km/'
HRV = {'tot_prec': 'APCP', 'snow_gsp': 'WEASN'}
def hr_url(run, var, step): return f'{HRB}{run:%H}/{step:03d}/{run:%Y%m%dT%H}Z_MSC_HRDPS_{HRV.get(var, var)}_Sfc_RLatLon0.0225_PT{step:03d}H.grib2'
_HRI = None
def hr_field(run, var, step):
    """HRDPS on its rotated lat/lon grid: nearest point for every point of our grid (indices from the first file)"""
    global _HRI
    import eccodes
    if var not in HRV: return None
    raw = get(hr_url(run, var, step), timeout=180)
    if raw is None: return None
    open('/tmp/hr.grib2', 'wb').write(raw)
    with open('/tmp/hr.grib2', 'rb') as fh:
        g = eccodes.codes_grib_new_from_file(fh)
        try:
            v = eccodes.codes_get_values(g).astype(np.float32); v[v > 1e19] = np.nan
            if _HRI is None:
                from scipy.spatial import cKDTree
                la, lo = eccodes.codes_get_array(g, 'latitudes'), eccodes.codes_get_array(g, 'longitudes'); lo = np.where(lo > 180, lo - 360, lo)
                xyz = lambda a, o: np.c_[np.cos(np.radians(a)) * np.cos(np.radians(o)), np.cos(np.radians(a)) * np.sin(np.radians(o)), np.sin(np.radians(a))]
                GLO, GLA = np.meshgrid(LON, LAT); d_, idx = cKDTree(xyz(la, lo)).query(xyz(GLA.ravel(), GLO.ravel()))
                _HRI = (idx.reshape(GLA.shape), d_.reshape(GLA.shape) > 0.0012, v.size); log('griglia HRDPS', v.size, 'punti')
        finally: eccodes.codes_release(g)
    out = v[_HRI[0]]; out[_HRI[1]] = np.nan   # outside the model domain
    return LAT, LON, out
SMB = 'https://smn-ar-wrf.s3.us-west-2.amazonaws.com/DATA/WRF/DET/'
def smn_url(run, step): return f'{SMB}{run:%Y/%m/%d/%H}/WRFDETAR_01H_{run:%Y%m%d_%H}_{step:03d}.nc'
_SMI, _SMC = None, {}
def smn_step(run, step):
    """(accumulated rain, 2 m temperature) of one hourly file, on our grid (nearest WRF point; indices from the first file)"""
    global _SMI
    if step in _SMC: return _SMC[step]
    raw = get(smn_url(run, step), timeout=300)
    if raw is None: return None
    import netCDF4
    p = f'/tmp/smn_{step}.nc'; open(p, 'wb').write(raw); n = netCDF4.Dataset(p)
    try:
        if _SMI is None:
            from scipy.spatial import cKDTree
            la, lo = np.asarray(n.variables['lat'][:]).ravel(), np.asarray(n.variables['lon'][:]).ravel()
            xyz = lambda a, o: np.c_[np.cos(np.radians(a)) * np.cos(np.radians(o)), np.cos(np.radians(a)) * np.sin(np.radians(o)), np.sin(np.radians(a))]
            GLO, GLA = np.meshgrid(LON, LAT); d_, idx = cKDTree(xyz(la, lo)).query(xyz(GLA.ravel(), GLO.ravel()))
            _SMI = (idx.reshape(GLA.shape), d_.reshape(GLA.shape) > 0.0012); log('griglia WRF SMN', la.size, 'punti')
        rd = lambda v: np.ma.filled(n.variables[v][0], np.nan).astype(np.float32).ravel()[_SMI[0]]
        pp, t2 = rd('PP'), rd('T2'); pp[_SMI[1]] = np.nan; t2[_SMI[1]] = np.nan
    finally: n.close(); os.remove(p)
    _SMC[step] = (pp, t2); return _SMC[step]
_SMA = {}
def smn_acc(run, step):
    """rain and snow accumulated from the start of the run: PP of the 01H files is the rain of that hour; snow = the hourly rain
    where the 2 m temperature is at or below 1 °C (WRF SMN has no snowfall field)"""
    if step in _SMA: return _SMA[step]
    k0 = max([k for k in _SMA if k < step], default=0); r, sn = (_SMA[k0] if k0 else (None, None))
    for h in range(k0 + 1, step + 1):
        cur = smn_step(run, h)
        if cur is None: return None
        pp = np.nan_to_num(cur[0]); r = pp if r is None else r + pp; inc = pp * (np.nan_to_num(cur[1], nan=9) <= 1.0); sn = inc if sn is None else sn + inc
        _SMA[h] = (r.copy(), sn.copy()); _SMC.pop(h, None)
    return _SMA[step]
def smn_field(run, var, step):
    if var not in ('tot_prec', 'snow_gsp'): return None
    a = smn_acc(run, step)
    if a is None: return None
    return LAT, LON, a[0] if var == 'tot_prec' else a[1]
HRR = 'https://noaa-hrrr-bdp-pds.s3.amazonaws.com/'
def hrrr_url(run, step): return f'{HRR}hrrr.{run:%Y%m%d}/alaska/hrrr.t{run:%H}z.wrfsfcf{step:02d}.ak.grib2' if MODEL == 'hrrrak' else f'{HRR}hrrr.{run:%Y%m%d}/conus/hrrr.t{run:%H}z.wrfsfcf{step:02d}.grib2'
_RRI = None
def hrrr_field(run, var, step):
    """HRRR on its Lambert grid, one message read by byte range through the .idx: total precipitation (APCP) and snowfall (ASNOW, m of snow) from the start of the run"""
    global _RRI
    import eccodes
    want = {'tot_prec': 'APCP', 'snow_gsp': 'ASNOW'}.get(var)
    if not want: return None
    idx = get(hrrr_url(run, step) + '.idx', timeout=60)
    if not idx: return None
    L = idx.decode().splitlines(); tags = [f':{want}:surface:0-{step} hour acc'] + ([f':{want}:surface:0-{step // 24} day acc'] if step % 24 == 0 else [])   # 24/48 h written as days
    k = next((i for i, l in enumerate(L) if any(t_ in l for t_ in tags)), None)
    if k is None: return None
    a = int(L[k].split(':')[1]); b = int(L[k + 1].split(':')[1]) - 1 if k + 1 < len(L) else ''
    req = urllib.request.Request(hrrr_url(run, step), headers=dict(UA, Range=f'bytes={a}-{b}'))
    raw = urllib.request.urlopen(req, timeout=120).read(); open('/tmp/hrrr.grib2', 'wb').write(raw)
    with open('/tmp/hrrr.grib2', 'rb') as fh:
        g = eccodes.codes_grib_new_from_file(fh)
        try:
            v = eccodes.codes_get_values(g).astype(np.float32); v[v > 1e19] = np.nan
            if want == 'ASNOW': v = v * 100.0   # m of snow -> cm (drawn on the fresh-snow scale)
            if _RRI is None:
                from scipy.spatial import cKDTree
                la, lo = eccodes.codes_get_array(g, 'latitudes'), eccodes.codes_get_array(g, 'longitudes'); lo = np.where(lo > 180, lo - 360, lo)
                xyz = lambda a_, o: np.c_[np.cos(np.radians(a_)) * np.cos(np.radians(o)), np.cos(np.radians(a_)) * np.sin(np.radians(o)), np.sin(np.radians(a_))]
                GLO, GLA = np.meshgrid(LON, LAT); d_, ix = cKDTree(xyz(la, lo)).query(xyz(GLA.ravel(), GLO.ravel()))
                _RRI = (ix.reshape(GLA.shape), d_.reshape(GLA.shape) > 0.0015); log('griglia HRRR', v.size, 'punti')
        finally: eccodes.codes_release(g)
    out = v[_RRI[0]]; out[_RRI[1]] = np.nan
    return LAT, LON, out
def field(run, var, step):
    if MODEL == 'smn': return smn_field(run, var, step)
    if MODEL == 'hrdps': return hr_field(run, var, step)
    if MODEL in ('hrrr', 'hrrrak'): return hrrr_field(run, var, step)
    import eccodes
    raw = get(url(run, var, step))
    if raw is None: return None
    p = f'/tmp/d2_{var}_{step}.grib2'; open(p, 'wb').write(bz2.decompress(raw) if raw[:3] == b'BZh' else raw)
    v = None
    with open(p, 'rb') as fh:
        g = eccodes.codes_grib_new_from_file(fh)
        try: v = eccodes.codes_get_values(g).astype(np.float32); v[v > 1e19] = np.nan
        finally: eccodes.codes_release(g)
    os.remove(p)
    return LAT, LON, v[regrid_index(v.size)]

UKB = 'https://met-office-atmospheric-model-data.s3.eu-west-2.amazonaws.com/uk-deterministic-2km/'
def ukv_url(run, var, step): return f'{UKB}{run:%Y%m%dT%H%MZ}/{run + dt.timedelta(hours=step):%Y%m%dT%H%MZ}-PT{step:04d}H00M-{var}_accumulation-PT01H.nc'
_UKI = None
def ukv_hour(run, var, step):
    """one hourly accumulation of the UKV (metres of water) on our lat/lon grid, in mm"""
    global _UKI
    import netCDF4
    raw = get(ukv_url(run, var, step), timeout=120, tries=2)
    if raw is None: return None
    open('/tmp/ukv.nc', 'wb').write(raw); d = netCDF4.Dataset('/tmp/ukv.nc')
    v = next(k for k in d.variables if d[k].dimensions == ('projection_y_coordinate', 'projection_x_coordinate'))
    if _UKI is None:
        from pyproj import CRS, Transformer
        g = d['lambert_azimuthal_equal_area']; crs = CRS.from_cf({a: g.getncattr(a) for a in g.ncattrs()})
        x, y = d['projection_x_coordinate'][:], d['projection_y_coordinate'][:]
        GLO, GLA = np.meshgrid(LON, LAT); X, Y = Transformer.from_crs('EPSG:4326', crs, always_xy=True).transform(GLO, GLA)
        ix = np.rint((X - x[0]) / (x[1] - x[0])).astype(int); iy = np.rint((Y - y[0]) / (y[1] - y[0])).astype(int)
        ok = (ix >= 0) & (ix < len(x)) & (iy >= 0) & (iy < len(y)); _UKI = (np.clip(iy, 0, len(y) - 1), np.clip(ix, 0, len(x) - 1), ok)
    a = np.ma.filled(d[v][:].astype(np.float32), np.nan) * 1000.0; d.close()
    out = a[_UKI[0], _UKI[1]]; out[~_UKI[2]] = np.nan
    return out
def ukv_acc(run, want):
    """cumulated rain and snow (mm of water) from the start of the run to each step in want"""
    acc = {'pioggia': {}, 'neve': {}}; cp = cn = None
    for h in range(1, max(want) + 1):
        r = ukv_hour(run, 'precipitation', h)
        if r is None: log('manca la pioggia oraria', h); return None
        sn = ukv_hour(run, 'snowfall', h)
        cp = r if cp is None else cp + r; cn = (sn if sn is not None else np.zeros_like(r)) + (0 if cn is None else cn)
        if h in want: acc['pioggia'][h] = cp.copy(); acc['neve'][h] = cn.copy()
    return acc

def main():
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None, minute=0, second=0, microsecond=0)
    old = json.load(open(os.path.join(OUT, 'index.json'))) if os.path.exists(os.path.join(OUT, 'index.json')) else {}
    cand = [(now - dt.timedelta(hours=h)).replace(hour=(now - dt.timedelta(hours=h)).hour // RUN_STEP * RUN_STEP) for h in (2, 2 + RUN_STEP, 2 + 2 * RUN_STEP, 2 + 3 * RUN_STEP)]
    chk = (lambda r: smn_url(r, HOURS)) if MODEL == 'smn' else (lambda r: ukv_url(r, 'precipitation', HOURS)) if MODEL == 'ukv' else (lambda r: hr_url(r, 'tot_prec', HOURS)) if MODEL == 'hrdps' else (lambda r: hrrr_url(r, HOURS) + '.idx') if MODEL in ('hrrr', 'hrrrak') else (lambda r: url(r, 'tot_prec', HOURS))
    run = next((r for r in cand if get(chk(r), timeout=60, tries=1) is not None), None)
    if run is None: log('nessuna corsa completa', chk(cand[0])); return
    if old.get('run') == run.strftime('%Y-%m-%dT%HZ') and not os.environ.get('FORCE'): log('già aggiornata alla corsa', run); return
    log('corsa', run); global RUN; RUN = run
    P = periods(run); want = sorted({x for p in P for x in p}); acc = {'pioggia': {}, 'neve': {}}; lat = lon = None
    if MODEL == 'ukv':
        acc = ukv_acc(run, [w for w in want if w]); lat, lon = LAT, LON
        if acc is None: return
    for s in (want if MODEL != 'ukv' else []):
        if s == 0: continue
        r = field(run, 'tot_prec', s)
        if r is None: log('manca tot_prec', s); return
        lat, lon, acc['pioggia'][s] = r
        sn = [field(run, v, s) for v in ('snow_gsp', 'snow_con')]
        acc['neve'][s] = sum(x[2] for x in sn if x is not None and x[2] is not None) if any(x is not None for x in sn) else np.zeros_like(r[2])
    acc['pioggia'][0] = np.zeros_like(acc['pioggia'][want[-1]]); acc['neve'][0] = np.zeros_like(acc['pioggia'][want[-1]])
    rings, geo = geography()
    COAST = {'coast': geo['coast'], 'border': geo['border']}   # coasts from the 1:10m land outline, national borders 1:10m
    NS.update(AREAS=AREAS, GEO=geo, LAND=rings, COAST=COAST, GEO_CREDIT='WRF · Servicio Meteorológico Nacional, Argentina (CC BY 2.5 AR)' if MODEL == 'smn' else 'UKV · Met Office (British Crown copyright, CC BY-SA 4.0)' if MODEL == 'ukv' else 'HRDPS · Environment and Climate Change Canada (Open Government Licence – Canada)' if MODEL == 'hrdps' else 'HRRR · NOAA (pubblico dominio)' if MODEL in ('hrrr', 'hrrrak') else f'{LABEL} · Datenbasis: Deutscher Wetterdienst (CC BY 4.0)')
    os.makedirs(OUT, exist_ok=True); per = []; VARS = NS['VARS']; lab = {'pioggia': 'Precipitazione cumulata', 'neve': 'Neve fresca'}
    for a, b in P:
        t0, t1 = run + dt.timedelta(hours=a), run + dt.timedelta(hours=b); key = f'{a:02d}_{b:02d}'; mx = {}
        for var in VARS:
            F = np.maximum(acc[var][b] - acc[var][a], 0); mx[var] = round(float(np.nanmax(F)), 1)
            ttl = f'{lab[var]} ({VARS[var][1]}) · {t0:%d/%m %H}:00 → {t1:%d/%m %H}:00 UTC · {LABEL} {run:%d/%m %H}Z'
            for ar in AREAS: NS['draw'](lat, lon, F, var, ar, os.path.join(OUT, f'{var}_{ar}_{key}.png'), ttl, relief=False)
        per.append({'k': key, 'from': t0.strftime('%Y-%m-%dT%H:00Z'), 'to': t1.strftime('%Y-%m-%dT%H:00Z'), 'max': mx, 'all': (a, b) == (0, HOURS)}); log('periodo', key, mx)
    json.dump({'run': run.strftime('%Y-%m-%dT%HZ'), 'model': 'WRF · SMN Argentina' if MODEL == 'smn' else 'UKV · Met Office' if MODEL == 'ukv' else 'HRDPS · Environment Canada' if MODEL == 'hrdps' else 'HRRR · NOAA' if MODEL in ('hrrr', 'hrrrak') else f'{LABEL} · Deutscher Wetterdienst', 'hours': HOURS, 'periods': per, 'areas': {k: v[0] for k, v in AREAS.items()}, 'bb': {k: v[1] for k, v in AREAS.items()},
               'legend': {v: [VARS[v][2][:-1], VARS[v][3]] for v in VARS}}, open(os.path.join(OUT, 'index.json'), 'w'))
    log('fatto', len(per), 'periodi')
if __name__ == '__main__': main()

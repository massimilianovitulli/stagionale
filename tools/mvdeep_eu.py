"""MV Deep Europa: high-resolution multi-model consensus for the next 3 days over Spain and Portugal, France and Benelux,
the United Kingdom and Ireland, the Balkans, Scandinavia, Finland and the Baltic states, and Iceland (one map each). Same method as MV Deep Italy (tools/mvdeep.py):
  - precipitation = probability-matched weighted mean: placed where the weighted mean puts it, with the intensities of the members;
  - fresh snow = the same on the snowfall of the members that give it (1 mm of water = 1 cm of snow);
  - probability of at least 20 mm (days) / 50 mm (72 h) = weighted share of the members above the threshold.
Members (open data): DWD ICON-EU 6.5 km, last two runs (the older one is a time-lagged member; "Datenbasis: Deutscher Wetterdienst",
CC BY 4.0), ECMWF IFS 0.25° (CC BY 4.0), NOAA GFS 0.25° (rain only, public domain) and, over the UK and Ireland, the Met Office UKV 2 km
(first 48 h, British Crown copyright, CC BY-SA 4.0) and, over the Nordic and Baltic countries, MET Norway MEPS 2.5 km (~66 h, CC BY 4.0) and, over the Alps, GeoSphere Austria AROME 1 km (~60 h, CC BY 4.0). Each area and period uses the members that cover it.
Writes OUT/{var}_{area}_{period}.png + OUT/index.json; published on the branch 'mvdeepeu'.
Usage: python tools/mvdeep_eu.py OUTDIR"""
import os, sys, json, time, datetime as dt, urllib.request, importlib.util
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1] if len(sys.argv) > 1 else '/tmp/mvdeepeu'
def log(*a): print('[mvdeep-eu]', *a, flush=True)
UA = {'User-Agent': 'Foreclime/1.0 (github.com/massimilianovitulli/stagionale)'}
REGION = os.environ.get('REGION', 'eu')   # eu = Europe, africa = Morocco and Egypt, asia = Indochina
AREAS = {'iberica': ('Spagna e Portogallo', (-10.5, 5.3, 35.5, 44.3)), 'franciabenelux': ('Francia e Benelux', (-5.2, 7.4, 41.3, 53.6)),
         'regnounito': ('Regno Unito e Irlanda', (-11.3, 2.6, 49.2, 61.5)), 'balcani': ('Balcani', (13.2, 30.0, 39.6, 48.4)),
         'scandinavia': ('Scandinavia e Finlandia', (4.0, 32.0, 54.4, 71.3)), 'finlandiabaltici': ('Finlandia e Paesi baltici', (19.5, 31.8, 53.8, 70.2)),
         'islanda': ('Islanda', (-25.3, -12.7, 62.9, 67.0)), 'egeoturchia': ('Egeo, Turchia e Cipro', (17.9, 46.6, 34.1, 42.6)),
         'ucraina': ('Ucraina, Bielorussia e Moldavia', (20.9, 41.4, 44.4, 56.9)), 'russiaovest': ('Russia europea (Mosca, San Pietroburgo)', (27.0, 45.3, 50.0, 61.5)),
         'alpi': ('Alpi: Svizzera, Austria e Baviera', (5.8, 17.2, 45.7, 49.0))}
LAT = np.round(np.arange(33.5, 71.6 + 1e-9, 0.05), 3); LON = np.round(np.arange(-25.2, 45.4 + 1e-9, 0.05), 3)   # common grid
TZH, CCX, BR = 0, None, 'mvdeepeu'   # local offset of the days (h), extra countries for the map, branch
if REGION == 'africa':   # Morocco: ICON-EU reaches it (down to ~29.5°N)
    AREAS = {'marocco': ('Marocco', (-13.3, -0.9, 29.0, 36.0))}
    LAT = np.round(np.arange(27.5, 37.0 + 1e-9, 0.05), 3); LON = np.round(np.arange(-14.0, 0.5 + 1e-9, 0.05), 3); TZH = 0   # day boundaries on 6-hourly steps: UTC is closest
    CCX = ('MAR', 'ESH', 'DZA', 'ESP', 'PRT'); BR = 'mvdeepafr'
elif REGION == 'jk':     # Japan and South Korea: JMA MSM 5 km (78 h runs at 00/12 UTC, through the Kyoto University RISH archive)
    AREAS = {'giappone': ('Giappone', (128.5, 146.5, 30.0, 46.0)), 'giapponecentro': ('Tokyo, Osaka e Giappone centrale', (132.0, 141.5, 33.0, 38.5)),
             'hokkaido': ('Hokkaido e Tohoku', (139.0, 146.0, 37.5, 45.6)), 'corea': ('Corea del Sud', (125.6, 130.1, 32.7, 39.1))}
    LAT = np.round(np.arange(29.5, 46.5 + 1e-9, 0.05), 3); LON = np.round(np.arange(124.5, 147.0 + 1e-9, 0.05), 3); TZH = 6   # UTC+9: days from 18 UTC (03 local)
    CCX = ('JPN', 'KOR', 'PRK', 'CHN', 'RUS'); BR = 'mvdeepjk'
elif REGION == 'g10':    # no open high-resolution model: 10 days of the global models (ECMWF, GFS, GEM), in the "10 days" section
    AREAS = {'egitto': ('Egitto', (23.8, 37.8, 21.3, 32.3)), 'india': ('India', (66.1, 99.4, 4.7, 37.5)), 'srilanka': ('Sri Lanka', (79.2, 82.4, 5.4, 10.3)),
             'madagascar': ('Madagascar, Mauritius e Riunione', (42.5, 58.5, -26.5, -11.5)), 'indocina': ('Thailandia, Laos, Cambogia e Vietnam', (96.5, 110.3, 4.4, 24.6)),
             'thailandia': ('Thailandia', (96.8, 106.2, 4.6, 21.5)), 'vietnam': ('Vietnam, Laos e Cambogia', (99.4, 110.1, 7.5, 24.4)),
             'malesia': ('Malesia, Singapore e Brunei', (98.3, 120.7, 0.4, 7.9)), 'indonesia': ('Indonesia', (92.0, 144.2, -12.1, 6.8))}
    LAT = np.round(np.arange(-27.5, 37.5 + 1e-9, 0.1), 3); LON = np.round(np.arange(23.5, 142.0 + 1e-9, 0.1), 3); TZH = 0
    CCX = ('EGY', 'LBY', 'SDN', 'ISR', 'PSE', 'JOR', 'SAU', 'IND', 'LKA', 'PAK', 'NPL', 'BGD', 'BTN', 'CHN', 'MMR', 'MDG', 'MUS', 'COM', 'MOZ', 'FRA', 'THA', 'LAO', 'KHM', 'VNM', 'MYS', 'SGP', 'BRN', 'IDN', 'TLS', 'PNG', 'PHL'); BR = 'mvg10'
elif REGION == 'g10m':   # Mexico and Central America: as g10, 10 days of the global models
    AREAS = {'messico': ('Messico', (-120.6, -84.5, 13.3, 34.0)), 'messicocentro': ('Città del Messico e Messico centrale', (-105.5, -95.5, 17.0, 22.8)),
             'yucatan': ('Yucatán, Cancún e Riviera Maya', (-92.5, -86.4, 17.6, 22.0)), 'centroamerica': ('America centrale', (-93.3, -76.1, 6.4, 19.3)),
             'caraibi': ('Caraibi (Cuba, Hispaniola, Porto Rico, Antille)', (-85.5, -59.0, 10.0, 24.0))}
    LAT = np.round(np.arange(6.5, 33.5 + 1e-9, 0.1), 3); LON = np.round(np.arange(-119.0, -58.5 + 1e-9, 0.1), 3); TZH = -6
    CCX = ('MEX', 'USA', 'GTM', 'BLZ', 'SLV', 'HND', 'NIC', 'CRI', 'PAN', 'CUB', 'COL', 'VEN', 'JAM', 'HTI', 'DOM', 'PRI', 'BHS', 'TTO', 'BRB', 'GLP', 'MTQ'); BR = 'mvg10m'
elif REGION == 'g10as':  # China, Mongolia, Taiwan, Philippines and Central Asia: 10 days of the global models
    AREAS = {'cina': ('Cina', (69.3, 139.1, 15.7, 56.0)), 'cinaest': ('Cina orientale (Pechino, Shanghai, Canton, Hong Kong)', (105.0, 123.5, 20.0, 42.5)),
             'mongolia': ('Mongolia', (85.5, 122.2, 40.8, 52.9)), 'taiwan': ('Taiwan', (119.6, 122.5, 21.4, 25.8)), 'filippine': ('Filippine', (116.3, 127.3, 4.1, 19.6)),
             'asiacentrale': ('Asia centrale (Kazakistan, Uzbekistan, Kirghizistan, Tagikistan, Turkmenistan)', (43.6, 90.2, 33.7, 56.9))}
    LAT = np.round(np.arange(3.5, 57.0 + 1e-9, 0.1), 3); LON = np.round(np.arange(45.5, 136.0 + 1e-9, 0.1), 3); TZH = 8
    CCX = ('CHN', 'TWN', 'HKG', 'MAC', 'MNG', 'PHL', 'KAZ', 'UZB', 'KGZ', 'TJK', 'TKM', 'AFG', 'RUS', 'PRK', 'KOR', 'JPN', 'VNM', 'LAO', 'MMR', 'IND', 'NPL', 'BTN', 'PAK', 'IRN'); BR = 'mvg10as'
elif REGION == 'g10oc':  # Australia and New Zealand
    AREAS = {'australia': ('Australia', (110.1, 156.5, -45.9, -8.4)), 'australiasud': ('Australia sud-orientale (Sydney, Melbourne, Adelaide, Tasmania)', (135.0, 154.0, -44.0, -27.0)),
             'australianord': ('Australia settentrionale e Queensland (Brisbane, Cairns, Darwin)', (128.0, 154.0, -29.0, -10.0)), 'perth': ('Australia occidentale (Perth)', (112.0, 129.0, -36.0, -20.0)),
             'nuovazelanda': ('Nuova Zelanda', (165.0, 179.5, -48.0, -33.2))}
    LAT = np.round(np.arange(-48.0, -9.0 + 1e-9, 0.1), 3); LON = np.round(np.arange(111.5, 179.5 + 1e-9, 0.1), 3); TZH = 10
    CCX = ('AUS', 'NZL', 'PNG', 'IDN', 'TLS', 'NCL', 'FJI', 'VUT', 'SLB'); BR = 'mvg10oc'
elif REGION == 'g10sa':  # South America
    AREAS = {'sudamerica': ('America del Sud', (-82.0, -34.0, -56.0, 13.0)), 'brasile': ('Brasile', (-76.8, -32.0, -36.5, 8.0)),
             'brasilesud': ('Brasile sud-orientale (San Paolo, Rio de Janeiro)', (-54.0, -39.0, -30.0, -18.5)), 'argentina': ('Argentina, Uruguay e Paraguay', (-75.0, -51.7, -57.6, -16.8)),
             'cile': ('Cile e Ande meridionali', (-76.3, -66.2, -58.6, -14.8)), 'andinord': ('Colombia, Venezuela, Ecuador e Perù', (-82.8, -58.3, -20.5, 14.6))}
    LAT = np.round(np.arange(-56.5, 13.5 + 1e-9, 0.1), 3); LON = np.round(np.arange(-82.5, -33.5 + 1e-9, 0.1), 3); TZH = -3
    CCX = ('BRA', 'ARG', 'CHL', 'URY', 'PRY', 'BOL', 'PER', 'ECU', 'COL', 'VEN', 'GUY', 'SUR', 'GUF', 'PAN', 'FLK'); BR = 'mvg10sa'
elif REGION == 'g10af':  # Africa (Egypt and Madagascar are in g10)
    AREAS = {'nordafrica': ('Algeria, Tunisia e Libia', (-11.1, 27.5, 17.7, 38.6)), 'africaovest': ('Africa occidentale (Senegal, Mali, Ghana, Nigeria)', (-18.0, 16.0, 3.0, 27.0)),
             'africacentro': ('Africa centrale (Camerun, Congo, RD Congo, Angola)', (8.0, 32.0, -14.0, 8.0)), 'africaest': ('Africa orientale (Etiopia, Kenya, Tanzania, Uganda)', (28.0, 52.0, -12.0, 18.0)),
             'africasud': ('Africa australe (Sudafrica, Namibia, Botswana, Zimbabwe, Mozambico)', (11.0, 41.0, -35.0, -15.0))}
    LAT = np.round(np.arange(-35.5, 38.5 + 1e-9, 0.1), 3); LON = np.round(np.arange(-18.5, 52.5 + 1e-9, 0.1), 3); TZH = 1
    CCX = ('DZA', 'TUN', 'LBY', 'MAR', 'ESH', 'MRT', 'SEN', 'GMB', 'GNB', 'GIN', 'SLE', 'LBR', 'CIV', 'MLI', 'BFA', 'GHA', 'TGO', 'BEN', 'NER', 'NGA', 'TCD', 'CMR', 'CAF', 'GNQ', 'GAB', 'COG',
           'COD', 'AGO', 'ZMB', 'MWI', 'MOZ', 'TZA', 'KEN', 'UGA', 'RWA', 'BDI', 'ETH', 'ERI', 'DJI', 'SOM', 'SDN', 'SSD', 'EGY', 'ZAF', 'NAM', 'BWA', 'ZWE', 'LSO', 'SWZ', 'MDG'); BR = 'mvg10af'
elif REGION == 'g10me':  # Middle East, Caucasus, Iran and Pakistan
    AREAS = {'mediooriente': ('Medio Oriente e penisola arabica', (25.0, 63.0, 12.0, 42.0)), 'levante': ('Israele, Palestina, Libano, Giordania e Siria', (33.7, 42.9, 28.6, 37.9)),
             'golfo': ('Golfo Persico (Emirati, Qatar, Bahrein, Kuwait, Oman)', (45.6, 60.8, 15.7, 31.0)), 'iran': ('Iran e Iraq', (37.1, 65.0, 24.0, 40.8)),
             'caucaso': ('Caucaso (Georgia, Armenia, Azerbaigian)', (39.3, 51.1, 37.9, 44.1)), 'pakistan': ('Pakistan e Afghanistan', (59.3, 78.2, 22.7, 39.5))}
    LAT = np.round(np.arange(11.5, 45.0 + 1e-9, 0.1), 3); LON = np.round(np.arange(24.5, 78.5 + 1e-9, 0.1), 3); TZH = 3
    CCX = ('SAU', 'YEM', 'OMN', 'ARE', 'QAT', 'BHR', 'KWT', 'IRQ', 'IRN', 'SYR', 'LBN', 'ISR', 'PSE', 'JOR', 'TUR', 'GEO', 'ARM', 'AZE', 'PAK', 'AFG', 'TKM', 'EGY', 'IND', 'CYP'); BR = 'mvg10me'
HOURS = 72
if os.environ.get('REGION', '').startswith('g10'): HOURS = 240
LB = 'MV 10 giorni' if os.environ.get('REGION', '').startswith('g10') else 'MV Deep'
if os.environ.get('REGION', '').startswith('g10'):   # very wide areas (Indonesia, Malaysia...): more sea and land above and below, not a thin strip
    for k_, (n_, (a0, a1, b0, b1)) in list(AREAS.items()):
        asp_ = 1 / np.cos(np.radians((b0 + b1) / 2)); need = (a1 - a0) / 1.9 / asp_ - (b1 - b0)
        if need > 0: c0, c1 = max(float(LAT[0]) + 0.4, b0 - need / 2), min(float(LAT[-1]) - 0.4, b1 + need / 2); AREAS[k_] = (n_, (a0, a1, round(c0, 2), round(c1, 2)))

def load_icon(model):
    """tools/icon_d2.py as a module for one model (it reads MODEL at import)"""
    os.environ['MODEL'] = model; argv = sys.argv[:]; sys.argv = [sys.argv[0], OUT]
    spec = importlib.util.spec_from_file_location('icon_' + model, os.path.join(HERE, 'icon_d2.py')); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    sys.argv = argv; return m
def get(u, rng=None, tries=3, timeout=120):
    for k in range(tries):
        try:
            h = dict(UA); h.update({'Range': f'bytes={rng[0]}-{rng[1]}'} if rng else {})
            with urllib.request.urlopen(urllib.request.Request(u, headers=h), timeout=timeout) as r: return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(3 * (k + 1))
        except Exception: time.sleep(3 * (k + 1))
    return None
def regrid(lat, lon, A):
    """a regular lat/lon field onto the common grid (bilinear); NaN outside its domain"""
    from scipy.interpolate import RegularGridInterpolator
    lat = np.asarray(lat); lon = ((np.asarray(lon) + 180) % 360) - 180
    if lat[0] > lat[-1]: lat, A = lat[::-1], A[::-1]
    o = np.argsort(lon); lon, A = lon[o], A[:, o]
    f = RegularGridInterpolator((lat, lon), A, bounds_error=False, fill_value=np.nan)
    LA, LO = np.meshgrid(LAT, LON, indexing='ij'); return f(np.stack([LA.ravel(), LO.ravel()], -1)).reshape(LA.shape).astype(np.float32)
def grib_ll(raw):
    """one GRIB message on a regular lat/lon grid -> (lat, lon, values)"""
    import eccodes
    open('/tmp/mde.grib2', 'wb').write(raw)
    with open('/tmp/mde.grib2', 'rb') as fh:
        g = eccodes.codes_grib_new_from_file(fh)
        try:
            k = lambda n: eccodes.codes_get(g, n); ni, nj = k('Ni'), k('Nj')
            lat = np.linspace(k('latitudeOfFirstGridPointInDegrees'), k('latitudeOfLastGridPointInDegrees'), nj)
            lon = k('longitudeOfFirstGridPointInDegrees') + np.arange(ni) * k('iDirectionIncrementInDegrees')   # ECMWF starts at 180°: the 'last' longitude wraps
            v = eccodes.codes_get_values(g).reshape(nj, ni).astype(np.float32); v[v > 1e19] = np.nan
        finally: eccodes.codes_release(g)
    # keep only our part of the globe before interpolating (much faster)
    lo_ = ((lon + 180) % 360) - 180; sel = (lo_ >= LON[0] - 1) & (lo_ <= LON[-1] + 1); la_ = (lat >= LAT[0] - 1) & (lat <= LAT[-1] + 1)
    return lat[la_], lo_[sel], v[np.ix_(la_, sel)]

# ---------------- members: {name, run, w, rain: {h: field}, snow: {h: field} | None} on the common grid
def icon_eu_members(IE, now):
    out = []
    cand = [(now - dt.timedelta(hours=h)).replace(minute=0, second=0, microsecond=0) for h in range(3, 40, 3)]
    cand = [c.replace(hour=c.hour // 6 * 6) for c in cand]; seen = []
    for r in cand:
        if r in seen: continue
        seen.append(r)
        if IE.get(IE.url(r, 'tot_prec', HOURS + 6), timeout=60, tries=1) is None: continue
        IE.RUN = r; rain, snow = {}, {}
        steps = sorted({h for h in range(0, HOURS + 7, 6)})
        ok = True
        for s in steps:
            if s == 0: rain[0] = snow[0] = None; continue
            f = IE.field(r, 'tot_prec', s)
            if f is None: ok = False; break
            rain[s] = regrid(f[0], f[1], f[2])
            sn = [IE.field(r, v, s) for v in ('snow_gsp', 'snow_con')]; sn = [x for x in sn if x is not None]
            snow[s] = regrid(sn[0][0], sn[0][1], sum(x[2] for x in sn)) if sn else None
        if not ok: continue
        z = np.zeros_like(rain[6]); rain[0] = z; snow[0] = z
        if any(v is None for v in snow.values()): snow = None
        out.append(dict(name='ICON-EU', run=r, w=0.3 if not out else 0.15, rain=rain, snow=snow)); log('membro ICON-EU', r)
        if len(out) == 2: break
    return out
EC = ['https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com', 'https://data.ecmwf.int/forecasts']
def ifs_member(now):
    for h in range(6, 48, 6):
        r = (now - dt.timedelta(hours=h)).replace(minute=0, second=0, microsecond=0); r = r.replace(hour=r.hour // 12 * 12)
        for base in EC:
            u = lambda s, ext: f'{base}/{r:%Y%m%d}/{r:%H}z/ifs/0p25/oper/{r:%Y%m%d%H}0000-{s}h-oper-fc.{ext}'
            if get(u(min(HOURS + 12, 240), 'index'), tries=3, timeout=60) is None: log('ECMWF', r, base, 'non ancora completo'); continue
            rain, snow = {0: None}, {0: None}
            try:
                for s in range(6, min(HOURS + 12, 240) + 1, 6):
                    L = [json.loads(l) for l in get(u(s, 'index')).decode().strip().split('\n')]
                    for p_, D in (('tp', rain), ('sf', snow)):
                        x = next((x for x in L if x.get('param') == p_), None)
                        if x is None: continue
                        D[s] = regrid(*grib_ll(get(u(s, 'grib2'), (x['_offset'], x['_offset'] + x['_length'] - 1)))) * 1000.0   # m of water -> mm
                z = np.zeros_like(rain[6]); rain[0] = z; snow[0] = z
                if len(snow) < len(rain): snow = None
                log('membro ECMWF IFS', r, base); return [dict(name='ECMWF IFS', run=r, w=0.3, rain=rain, snow=snow)]
            except Exception as e: log('ECMWF', r, str(e)[:100])
    return []
def gfs_member(now):
    B = 'https://noaa-gfs-bdp-pds.s3.amazonaws.com/'
    for h in range(4, 30, 6):
        r = (now - dt.timedelta(hours=h)).replace(minute=0, second=0, microsecond=0); r = r.replace(hour=r.hour // 6 * 6)
        u = lambda s: f'{B}gfs.{r:%Y%m%d}/{r:%H}/atmos/gfs.t{r:%H}z.pgrb2.0p25.f{s:03d}'
        if get(u(HOURS + 6) + '.idx', tries=2, timeout=30) is None: continue
        rain = {}
        try:
            for s in range(6, HOURS + 7, 6):
                L = get(u(s) + '.idx').decode().splitlines(); tags = [f':APCP:surface:0-{s} hour acc'] + ([f':APCP:surface:0-{s // 24} day acc'] if s % 24 == 0 else [])
                k = next(i for i, l in enumerate(L) if any(t in l for t in tags)); a = int(L[k].split(':')[1]); b = int(L[k + 1].split(':')[1]) - 1
                rain[s] = regrid(*grib_ll(get(u(s), (a, b))))
            rain[0] = np.zeros_like(rain[6]); log('membro GFS', r); return [dict(name='GFS', run=r, w=0.15, rain=rain, snow=None)]
        except Exception as e: log('GFS', r, str(e)[:100])
    return []
def gem_member(now):
    """ECCC GDPS (GEM global, 15 km, 0.15° lat/lon, Open Government Licence – Canada): total precipitation and snowfall from the start"""
    import subprocess
    B = 'https://dd.weather.gc.ca/today/model_gdps/15km/'
    def cg(u):
        r = subprocess.run(['curl', '-4', '-s', '-f', '-m', '240', '-A', UA['User-Agent'], u], capture_output=True); return r.stdout if r.returncode == 0 else None
    for h in (5, 17):
        r = (now - dt.timedelta(hours=h)).replace(minute=0, second=0, microsecond=0); r = r.replace(hour=r.hour // 12 * 12)
        u = lambda v, s: f'{B}{r:%H}/{s:03d}/{r:%Y%m%dT%H}Z_MSC_GDPS_{v}_Sfc_LatLon0.15_PT{s:03d}H.grib2'
        raw = cg(u('Precip-Accum', min(HOURS + 6, 240)))
        if raw is None: log('GEM', r, 'non pronto'); continue
        rain, snow = {}, {}
        try:
            for s in range(6, min(HOURS + 6, 240) + 1, 6):
                rain[s] = regrid(*grib_ll(cg(u('Precip-Accum', s))))
                sn = cg(u('Snow-Accum', s)); snow[s] = regrid(*grib_ll(sn)) if sn else None
            if any(v is None for v in snow.values()): snow = None
            else:
                mx = max(float(np.nanmax(v)) for v in snow.values()); f_ = 1000.0 if mx < 5 else 1.0   # metres or mm of water
                snow = {k: v * f_ for k, v in snow.items()}; log('GEM neve: massimo', round(mx, 3), '× ', f_)
            z = np.zeros_like(rain[6]); rain[0] = z
            if snow: snow[0] = z
            log('membro GEM', r, 'pioggia max', round(float(np.nanmax(rain[max(rain)])), 1)); return [dict(name='GEM', run=r, w=0.2, rain=rain, snow=snow)]
        except Exception as e: log('GEM', r, repr(e)[:120])
    return []
def msm_member(now):
    """JMA MSM 5 km (Japan, Korea; 78 h at 00/12 UTC) from the Kyoto University RISH archive: hourly / 3-hourly precipitation summed from the start"""
    import eccodes
    eccodes.codes_grib_multi_support_on()   # JMA packs several fields in one GRIB message
    B = 'http://database.rish.kyoto-u.ac.jp/arch/jmadata/data/gpv/original/'
    for h in (4, 16, 28):
        r = (now - dt.timedelta(hours=h)).replace(minute=0, second=0, microsecond=0); r = r.replace(hour=r.hour // 12 * 12)
        fn = lambda part: f'{B}{r:%Y/%m/%d}/Z__C_RJTD_{r:%Y%m%d%H}0000_MSM_GPV_Rjp_Lsurf_FH{part}_grib2.bin'
        parts = ['00-15', '16-33', '34-39', '40-51', '52-78']
        if get(fn(parts[-1]), rng=(0, 10), tries=2, timeout=60) is None: log('MSM', r, 'non pronto'); continue
        inc, lat, lon = {}, None, None
        try:
            for part in parts:
                raw = get(fn(part), tries=3, timeout=600); open('/tmp/msm.bin', 'wb').write(raw)
                with open('/tmp/msm.bin', 'rb') as fh:
                    while True:
                        g = eccodes.codes_grib_new_from_file(fh)
                        if g is None: break
                        try:
                            if eccodes.codes_get(g, 'shortName') not in ('tp', 'prate') and eccodes.codes_get(g, 'parameterName') not in ('Total precipitation',): continue
                            a_, b_ = (int(x) for x in str(eccodes.codes_get(g, 'stepRange')).split('-')) if '-' in str(eccodes.codes_get(g, 'stepRange')) else (None, None)
                            if a_ is None: continue
                            if lat is None:
                                k = lambda n: eccodes.codes_get(g, n); ni, nj = k('Ni'), k('Nj')
                                lat = k('latitudeOfFirstGridPointInDegrees') - np.arange(nj) * k('jDirectionIncrementInDegrees'); lon = k('longitudeOfFirstGridPointInDegrees') + np.arange(ni) * k('iDirectionIncrementInDegrees')
                            inc[(a_, b_)] = eccodes.codes_get_values(g).reshape(len(lat), len(lon)).astype(np.float32)
                        finally: eccodes.codes_release(g)
            cum, t = {0: np.zeros((len(lat), len(lon)), np.float32)}, 0
            for (a_, b_) in sorted(inc):
                if a_ in cum: cum[b_] = cum[a_] + inc[(a_, b_)]
            rain = {s: regrid(lat, lon, cum[s]) for s in cum if s % 6 == 0 and s <= HOURS + 6}
            if 6 not in rain: continue
            log('membro MSM', r, 'fino a', max(rain), 'h'); return [dict(name='JMA MSM', run=r, w=0.45, rain=rain, snow=None)]
        except Exception as e: log('MSM', r, repr(e)[:150])
    return []
def ukv_member(UK, now):
    for h in (4, 10, 16, 22):
        r = (now - dt.timedelta(hours=h)).replace(minute=0, second=0, microsecond=0); r = r.replace(hour=r.hour // 6 * 6)
        if UK.get(UK.ukv_url(r, 'precipitation', 48), timeout=60, tries=1) is None: continue
        A = UK.ukv_acc(r, list(range(6, 49, 6)))
        if not A: continue
        rain = {s: regrid(UK.LAT, UK.LON, A['pioggia'][s]) for s in A['pioggia']}; snow = {s: regrid(UK.LAT, UK.LON, A['neve'][s]) for s in A['neve']}
        z = np.zeros_like(rain[6]); rain[0] = z; snow[0] = z
        log('membro UKV', r); return [dict(name='UKV', run=r, w=0.4, rain=rain, snow=snow)]
    return []

def meps_member(now):
    """MET Norway MEPS 2.5 km (Nordic countries and the Baltics, ~66 h; CC BY 4.0), latest deterministic run through OPeNDAP"""
    import netCDF4
    import re
    cat = (get('https://thredds.met.no/thredds/catalog/mepslatest/catalog.xml', timeout=60) or b'').decode('utf8', 'ignore')
    N = sorted(set(re.findall(r'name="(meps_det_2_5km_\d{8}T\d{2}Z\.nc)"', cat))) or sorted(set(re.findall(r'name="(meps_lagged_6_h_latest_2_5km_\d{8}T\d{2}Z\.nc)"', cat)))
    N = [n for n in N if int(n[-6:-4]) % 6 == 0] or N   # main runs: the longest forecasts
    if not N: log('MEPS: catalogo vuoto'); return []
    try: ds = netCDF4.Dataset('https://thredds.met.no/thredds/dodsC/mepslatest/' + N[-1])
    except Exception as e: log('MEPS non raggiungibile', N[-1], str(e)[:100]); return []
    try:
        tv = ds.variables['time']; T = netCDF4.num2date(tv[:], tv.units, only_use_cftime_datetimes=False)
        r = dt.datetime(T[0].year, T[0].month, T[0].day, T[0].hour)
        la, lo = np.asarray(ds.variables['latitude'][:]), np.asarray(ds.variables['longitude'][:])
        from scipy.spatial import cKDTree
        xyz = lambda a_, o: np.c_[np.cos(np.radians(a_)) * np.cos(np.radians(o)), np.cos(np.radians(a_)) * np.sin(np.radians(o)), np.sin(np.radians(a_))]
        GLA, GLO = np.meshgrid(LAT, LON, indexing='ij'); d_, ix = cKDTree(xyz(la.ravel(), lo.ravel())).query(xyz(GLA.ravel(), GLO.ravel()))
        far = (d_ > 0.0006).reshape(GLA.shape); ix = ix.reshape(GLA.shape)
        rain, snow = {}, {}
        hrs = [int(round((datetime_(t) - r).total_seconds() / 3600)) for t in T]
        for k, h in enumerate(hrs):
            if h % 6 or h > HOURS + 6: continue
            for nm, D in (('precipitation_amount_acc', rain), ('snowfall_amount_acc', snow)):
                if nm not in ds.variables: continue
                V = ds.variables[nm]; v = np.asarray(V[(k,) + (0,) * (V.ndim - 3)], np.float32).ravel()[ix]; v[far] = np.nan; D[h] = v   # height 0, control member
        if 0 not in rain or 6 not in rain: return []
        if len(snow) < len(rain): snow = None
        log('membro MEPS', r, 'fino a', max(rain), 'h'); return [dict(name='MEPS', run=r, w=0.4, rain=rain, snow=snow)]
    except Exception as e: log('MEPS non letto', repr(e)[:150]); return []
    finally: ds.close()
def geosphere_member(now):
    """GeoSphere Austria AROME 1 km (Alps, ~60 h; hourly amounts summed into totals), latest run through the Dataset API"""
    B = 'https://dataset.api.hub.geosphere.at/v1/grid/forecast/nwp-v2-1h-1km'
    meta = get(B + '/metadata', timeout=60)
    if not meta: log('GeoSphere: metadati non letti'); return []
    m = json.loads(meta); r = dt.datetime.fromisoformat(m['last_forecast_reftime']).replace(tzinfo=None)
    hmax = min(int(m.get('forecast_length', 61)) - 1, HOURS)
    import netCDF4
    la = lo = None; TPs, SFs, hrs = [], [], []
    for a in range(0, hmax + 1, 12):   # the API refuses large requests: 12 hours at a time
        b = min(a + 11, hmax)
        q = f"?parameters=tp&parameters=sf&start={r + dt.timedelta(hours=a):%Y-%m-%dT%H:%M}&end={r + dt.timedelta(hours=b):%Y-%m-%dT%H:%M}&bbox=45.4,5.5,49.3,17.5&output_format=netcdf"
        raw = get(B + q, timeout=180)
        if not raw: log('GeoSphere: dati non letti', a, b); break
        open('/tmp/geosphere.nc', 'wb').write(raw); ds = netCDF4.Dataset('/tmp/geosphere.nc')
        try:
            la, lo = np.asarray(ds.variables['lat'][:]), np.asarray(ds.variables['lon'][:])
            tv = ds.variables['time']   # each chunk counts its own time from its own start: turn it into hours from the run
            ts = netCDF4.num2date(tv[:], tv.units, only_use_cftime_datetimes=False, only_use_python_datetimes=True)
            hrs += [int(round((datetime_(t) - r).total_seconds() / 3600)) for t in ts]
            TPs.append(np.nan_to_num(np.asarray(ds.variables['tp'][:], np.float32))); SFs.append(np.nan_to_num(np.asarray(ds.variables['sf'][:], np.float32)))
        finally: ds.close()
    if not TPs: return []
    tp, sf = np.concatenate(TPs), np.concatenate(SFs); tp[0] = 0; sf[0] = 0; TP, SF = np.cumsum(tp, 0), np.cumsum(sf, 0)
    rain = {h: regrid(la, lo, TP[k]) for k, h in enumerate(hrs) if h % 6 == 0}
    snow = {h: regrid(la, lo, SF[k]) for k, h in enumerate(hrs) if h % 6 == 0}
    if 0 not in rain or 6 not in rain: return []
    log('membro AROME GeoSphere', r, 'fino a', max(rain), 'h'); return [dict(name='AROME', run=r, w=0.5, rain=rain, snow=snow)]
def datetime_(t): return dt.datetime(t.year, t.month, t.day, t.hour, t.minute)
def pm_mean(Fs, W):
    """probability-matched mean: ranks of the weighted mean, values from the pooled members"""
    S = np.stack(Fs); fill = np.nanmean(S, 0); S = np.where(np.isfinite(S), S, fill[None]); Fs = list(np.nan_to_num(S))   # a member short of the area edge: the others there
    W = np.array(W) / np.sum(W); mean = np.tensordot(W, np.stack([np.nan_to_num(f) for f in Fs]), 1)
    pool = np.sort(np.concatenate([np.nan_to_num(f).ravel() for f in Fs]))[::-1]; n = len(Fs); G = mean.size
    pick = pool[(np.arange(G) * n + n // 2).clip(0, pool.size - 1)]
    out = np.empty(G, np.float32); out[np.argsort(-mean.ravel(), kind='stable')] = pick; return out.reshape(mean.shape)
def period_field(m, kind, t0, t1, sl):
    D = m[kind]
    if D is None: return None
    a, b = int((t0 - m['run']).total_seconds() // 3600), int((t1 - m['run']).total_seconds() // 3600)
    if a < 0 or a not in D or b not in D: return None
    F = np.maximum(D[b][sl] - D[a][sl], 0)
    return F if np.isfinite(F).mean() > 0.8 else None   # the member must cover (almost) the whole area: holes are filled by the others

def periods_local(run, hours):
    """local days of the region (UTC + TZH) inside the window, the first partial, the last if >= 6 h, then the whole window.
    The members are every 6 h, so each local midnight goes to the nearest 6-hour step (TZH 8: days from 18 UTC; 10: 12 UTC; -3: 06 UTC)"""
    loc0 = run + dt.timedelta(hours=TZH); m = loc0.replace(hour=0, minute=0, second=0, microsecond=0) - dt.timedelta(hours=TZH)
    cut = {0, hours}
    while m < run + dt.timedelta(hours=hours):
        h_ = int(round((m - run).total_seconds() / 3600 / 6)) * 6
        if 0 < h_ < hours: cut.add(h_)
        m += dt.timedelta(days=1)
    c = sorted(cut); P = [(a, b) for a, b in zip(c, c[1:]) if b - a >= 6]
    return P + [(0, hours)]
# ---- every 3 hours from the latest ICON-EU run (6.5 km): 850 hPa temperature with 500 hPa heights, 2 m temperature, the two anomalies,
# low, mid and high clouds, rain and snow in 3 hours. Europe and Morocco only (the ICON-EU domain).
H3_STEPS = list(range(3, 25, 3)) + list(range(30, 73, 6))
H3_AREAS = [a for a in os.environ.get('H3_AREAS', 'iberica,franciabenelux,regnounito,balcani,scandinavia,alpi,marocco,egitto').split(',')]
T_LEV = list(range(-30, 41, 2)); T_COL = ['#3b0a5c', '#4b1a85', '#3d2fb0', '#2e4fd0', '#2f74e0', '#3a97e8', '#56b6ec', '#7fd0ee', '#a8e3ec', '#cfeee6', '#e6f5d0',
      '#d5ecaa', '#bfe08a', '#a6d36d', '#8fc556', '#f3e98a', '#f7d86a', '#f9c350', '#f9ab3c', '#f78f2f', '#f2722a', '#e85628', '#d93d27', '#c42726', '#a91a2a', '#8d1230',
      '#730d36', '#5c0a3b', '#460a3e', '#33093d', '#26083a', '#1d0837', '#160733', '#10062e', '#0b0529']
A_LEV = [-30, -10, -8, -6, -5, -4, -3, -2, -1, -0.5, 0.5, 1, 2, 3, 4, 5, 6, 8, 10, 12]
A_COL = ['#08306b', '#0d4a94', '#1764ab', '#2b7bba', '#4a98c9', '#6aaed6', '#94c4df', '#bcd8ec', '#dbe9f6', '#f5f5f5', '#fde0d2', '#fcc1a6', '#fc9d7d', '#f87a5a', '#ef4f3b', '#d92b2a', '#bb151c', '#96101a', '#6d0d14', '#4a0a0e']
C_LEV = [10, 25, 50, 75, 90, 101]; C_COL = ['#e9edf2', '#cfd6df', '#adb7c4', '#8a95a5', '#6b7586']
START = time.time()
_DRAW = None
def _draw_task(a):
    try: _DRAW(*a[0], **a[1]); return None
    except Exception as e: return repr(e)[:120]
def h3(IE, NS, M):
    """returns the 'h3' block of index.json, or None"""
    run = max((m['run'] for m in M if m['name'] == 'ICON-EU'), default=None)
    if run is None: return None
    B = IE.B; orig = IE.url
    def url(r, var, step):   # pressure levels live under lvt1/100/lv1/<Pa>
        if '@' in var: v, pa = var.split('@'); return f'{B}{v.upper()}/lvt1/100/lv1/{pa}/r/{r:%Y-%m-%dT%H}%3A00/s/PT{step:03d}H00M.grib2'
        return orig(r, var, step)
    IE.url = url
    VARS = NS['VARS']
    VARS.update({'t850': ('Temperatura a 850 hPa (°C) e geopotenziale a 500 hPa (dam)', '°C', T_LEV[:-1] + [1e9], T_COL[:len(T_LEV) - 1]),
                 't2m': ('Temperatura a 2 m (°C)', '°C', [-40] + T_LEV[1:-1] + [1e9], T_COL[:len(T_LEV) - 1]),
                 't8a': ('Anomalia della temperatura a 850 hPa (°C)', '°C', A_LEV + [1e9], A_COL), 't2a': ('Anomalia della temperatura a 2 m (°C)', '°C', A_LEV + [1e9], A_COL),
                 'nubib': ('Nubi basse (%)', '%', C_LEV, C_COL), 'nubim': ('Nubi medie (%)', '%', C_LEV, C_COL), 'nubia': ('Nubi alte (%)', '%', C_LEV, C_COL),
                 'pioggia3': ('Precipitazione in 3 ore (mm)', 'mm', VARS['pioggia'][2], VARS['pioggia'][3]), 'neve3': ('Neve fresca in 3 ore (cm)', 'cm', VARS['neve'][2], VARS['neve'][3])})
    # climate (ERA5): 850 hPa and 2 m temperature by month, the 2 m one brought to the model relief (6.5 °C per km)
    st = os.path.join(os.path.dirname(HERE), 'pipeline', 'static'); from scipy.interpolate import RegularGridInterpolator as RGI
    hc = np.load(os.path.join(st, 'hind_clim.npz')); V_ = list(hc['vars']); c8 = hc['c'][V_.index('t850')]; hla, hlo = hc['lat'], hc['lon']
    t5 = np.load(os.path.join(st, 't2m_clim05.npz')); t5la = t5['lat'][::-1]; t5lo = np.where(t5['lon'] > 180, t5['lon'] - 360, t5['lon']); oi = np.argsort(t5lo); t5lo = t5lo[oi]
    t5t = t5['t'][:, ::-1, :][:, :, oi].astype(np.float32); z5 = t5['z'][::-1, :][:, oi].astype(np.float32); z5 = z5 / 9.80665 if z5.max() > 9000 else z5
    def clim(arr, la_, lo_, when, LA, LO):
        m = when.month - 1; f = (when.day - 15) / 30.0; m2 = (m + (1 if f >= 0 else -1)) % 12; w = abs(f)
        A = (1 - w) * arr[m] + w * arr[m2]; P = np.stack([LA.clip(la_[0], la_[-1]), LO.clip(lo_[0], lo_[-1])], -1)
        return RGI((la_, lo_), A, bounds_error=False, fill_value=None)(P)
    hs = IE.field(run, 'hsurf', 0)
    global _DRAW; _DRAW = NS['draw']
    import multiprocessing; pool = multiprocessing.get_context('fork').Pool(os.cpu_count() or 2)
    budget = float(os.environ.get('H3_MIN', '120')) * 60
    done, have = 0, []
    prev = {}
    for s in H3_STEPS:
        if time.time() - START > budget: log('h3: tempo finito, mi fermo a', s - 3, 'h'); break
        when = run + dt.timedelta(hours=s); key = f'{s:03d}'; F = {}
        for v in ('t@85000', 'fi@50000', 't_2m', 'clcl', 'clcm', 'clch', 'tot_prec', 'snow_gsp', 'snow_con'):
            f = IE.field(run, v, s)
            if f is not None: F[v] = f
        if 't@85000' not in F: log('h3: manca il passo', s); continue
        lat, lon = F['t@85000'][0], F['t@85000'][1]; LA, LO = np.meshgrid(lat, lon, indexing='ij')
        sh = lambda a: np.asarray(a, np.float32).reshape(len(lat), len(lon))
        T8 = sh(F['t@85000'][2]) - 273.15; Z5 = sh(F['fi@50000'][2]) / 98.0665 if 'fi@50000' in F else None
        T2 = sh(F['t_2m'][2]) - 273.15 if 't_2m' in F else None
        out = {'t850': ({'t': T8, 'z': Z5} if Z5 is not None else T8), 't2m': T2}
        out['t8a'] = T8 - clim(c8, hla, hlo, when, LA, LO)
        if T2 is not None:
            C2 = clim(t5t, t5la, t5lo, when, LA, LO)
            if hs is not None: C2 = C2 - 0.0065 * (sh(hs[2]) - clim(np.repeat(z5[None], 12, 0), t5la, t5lo, when, LA, LO))
            out['t2a'] = T2 - C2
        for v, n in (('clcl', 'nubib'), ('clcm', 'nubim'), ('clch', 'nubia')):
            if v in F: out[n] = sh(F[v][2])
        acc = {'r': sh(F['tot_prec'][2]) if 'tot_prec' in F else None, 's': (sh(F['snow_gsp'][2]) + (sh(F['snow_con'][2]) if 'snow_con' in F else 0)) if 'snow_gsp' in F else None}
        for k_, n in (('r', 'pioggia3'), ('s', 'neve3')):
            if acc[k_] is not None:
                p0 = prev.get(k_); out[n] = np.maximum(acc[k_] - (p0 if p0 is not None else 0), 0) * (1 if k_ == 'r' else 1.0); prev[k_] = acc[k_]
        hrs = 3 if s <= 24 else 6; tasks = []
        for ar in [a for a in AREAS if a in H3_AREAS]:
            for n, A in out.items():
                if A is None: continue
                ttl = f'ICON-EU · {VARS[n][0]}{" in " + str(hrs) + " ore" if n in ("pioggia3", "neve3") and hrs == 6 else ""} · corsa {run:%d/%m %H}Z · +{s} h · valida {when:%d/%m %H}:00 UTC'
                ct = ('z', list(range(480, 600, 4)), 4, 1.3) if n == 't850' and isinstance(A, dict) else None
                tasks.append(((lat, lon, A, n, ar, os.path.join(OUT, f'h3_{n}_{ar}_{key}.png'), ttl), {'contour': ct, 'relief': n in ('t2m', 't2a')}))
        for e in pool.map(_draw_task, tasks):
            if e: log('h3 non disegnata', s, e)
        have.append({'k': key, 't': when.strftime('%Y-%m-%dT%H:00Z'), 'h': hrs}); done += 1; log('h3 passo', s)
    pool.close(); pool.join(); IE.url = orig
    if not have: return None
    return {'run': run.strftime('%Y-%m-%dT%HZ'), 'steps': have, 'areas': [a for a in AREAS if a in H3_AREAS], 'vars': ['t850', 't2m', 't2a', 't8a', 'pioggia3', 'neve3', 'nubib', 'nubim', 'nubia'],
            'legend': {v: [VARS[v][2][:-1], VARS[v][3]] for v in ('t850', 't2m', 't2a', 't8a', 'pioggia3', 'neve3', 'nubib')}}
def main():
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    os.environ['ICON_EU_BBOX'] = '-25.0,45.5,29.5,71.5'; IE = load_icon('eu')
    M = icon_eu_members(IE, now) if REGION in ('eu', 'africa') else []
    if REGION == 'eu' and not M: log('nessuna corsa ICON-EU completa'); return
    UK = load_icon('ukv') if REGION == 'eu' else None
    extra = [lambda: ukv_member(UK, now), lambda: meps_member(now), lambda: geosphere_member(now)] if REGION == 'eu' else []
    if REGION == 'jk': extra = [lambda: msm_member(now)]
    for f in [lambda: ifs_member(now), lambda: gfs_member(now), lambda: gem_member(now)] + extra:
        try: M += f()
        except Exception as e: log('membro non letto', repr(e)[:150])
    if len(M) < 2: log('troppo pochi membri', [m['name'] for m in M]); return
    ref = max(m['run'] for m in M); old = {}
    try: old = json.load(open(os.path.join(OUT, 'index.json')))
    except Exception: pass
    sig = ' · '.join(f"{m['name']} {m['run']:%d/%m %HZ}" for m in M)
    if old.get('sig') == sig and not os.environ.get('FORCE'): log('niente di nuovo', sig); return
    NS = IE.NS; IE.AREAS.clear(); IE.AREAS.update(AREAS)
    if REGION == 'eu': IE.CC = tuple(IE.CC) + ('RUS', 'GEO', 'ARM', 'AZE')
    if CCX: IE.CC = CCX; IE.BBOX = (float(LON[0]), float(LON[-1]), float(LAT[0]), float(LAT[-1]))
    rings, geo = IE.geography(); NS.update(AREAS=AREAS, GEO=geo, LAND=rings, COAST={'coast': geo['coast'], 'border': geo['border']},
                                        GEO_CREDIT=('MV · modelli globali · ' if REGION.startswith('g10') else 'MV Deep · ') + ', '.join(sorted({m['name'] for m in M})) + ' · ' + ', '.join(o for n, o in (('ICON-EU', 'DWD'), ('ECMWF IFS', 'ECMWF'), ('GFS', 'NOAA'), ('GEM', 'ECCC'), ('JMA MSM', 'JMA'), ('UKV', 'Met Office'), ('MEPS', 'MET Norway'), ('AROME', 'GeoSphere Austria')) if any(m['name'] == n for m in M)) + ' (open data)')
    VARS = NS['VARS']; VARS['prob'] = ('Probabilità di almeno 20 mm (50 mm sulle 72 h)', '%', [10, 20, 30, 40, 50, 60, 70, 80, 90, 1e9],
                                       ['#e2eef9', '#b9d6f2', '#86b8e8', '#4f93d8', '#2f6cc0', '#6d4bb3', '#9c3aa6', '#c4317f', '#e2425a'])
    os.makedirs(OUT, exist_ok=True); per = []
    SL = {}
    for ar, (_, (lo0, lo1, la0, la1)) in AREAS.items():
        i0, i1 = np.searchsorted(LAT, la0 - 0.3), np.searchsorted(LAT, la1 + 0.3); j0, j1 = np.searchsorted(LON, lo0 - 0.3), np.searchsorted(LON, lo1 + 0.3)
        SL[ar] = (slice(i0, i1), slice(j0, j1))
    for a, b in periods_local(ref, HOURS):
        t0, t1 = ref + dt.timedelta(hours=a), ref + dt.timedelta(hours=b); key = f'{a:02d}_{b:02d}'; mx, used = {}, {}
        for ar, sl in SL.items():
            lat, lon = LAT[sl[0]], LON[sl[1]]
            for var, kind in (('pioggia', 'rain'), ('neve', 'snow')):
                Fs, W, N = [], [], []
                for m in M:
                    F = period_field(m, kind, t0, t1, sl)
                    if F is not None: Fs.append(F); W.append(m['w']); N.append(m['name'] + ' ' + m['run'].strftime('%d/%m %HZ'))
                if not Fs: continue
                C = pm_mean(Fs, W); mx.setdefault(var, {})[ar] = round(float(np.nanmax(C)), 1); used.setdefault(var, {})[ar] = N
                ttl = f'{LB} · {VARS[var][0]} ({VARS[var][1]}) · {t0:%d/%m %H}:00 → {t1:%d/%m %H}:00 UTC · {len(Fs)} membri'
                NS['draw'](lat, lon, C, var, ar, os.path.join(OUT, f'{var}_{ar}_{key}.png'), ttl, relief=False)
                if var == 'pioggia' and len(Fs) >= 2:
                    th = (50 if HOURS <= 72 else 100) if (a, b) == (0, HOURS) else 20; Wn = np.array(W) / np.sum(W)
                    P = np.tensordot(Wn, np.stack([(np.nan_to_num(f) >= th).astype(np.float32) for f in Fs]), 1) * 100
                    mx.setdefault('prob', {})[ar] = int(round(float(P.max())))
                    ttl = f'{LB} · probabilità di almeno {th} mm (%) · {t0:%d/%m %H}:00 → {t1:%d/%m %H}:00 UTC · {len(Fs)} membri'
                    NS['draw'](lat, lon, P, 'prob', ar, os.path.join(OUT, f'prob_{ar}_{key}.png'), ttl, relief=False)
        per.append({'k': key, 'from': t0.strftime('%Y-%m-%dT%H:00Z'), 'to': t1.strftime('%Y-%m-%dT%H:00Z'), 'max': mx, 'all': (a, b) == (0, HOURS), 'members': used}); log('periodo', key, mx)
    P6 = []
    if REGION.startswith('g10') and os.environ.get('P6', '1') == '1':   # the same consensus every 6 hours: the slider moves in quarters of a day
        global _DRAW; _DRAW = NS['draw']; import multiprocessing; pool = multiprocessing.get_context('fork').Pool(os.cpu_count() or 2); jobs = []
        budget = float(os.environ.get('P6_MIN', '100')) * 60
        for a in range(0, HOURS, 6):
            if time.time() - START > budget: log('6 ore: tempo finito, mi fermo a', a, 'h'); break
            t0, t1 = ref + dt.timedelta(hours=a), ref + dt.timedelta(hours=a + 6); key = f'6h{a:03d}'; mx = {}
            for ar, sl in SL.items():
                lat, lon = LAT[sl[0]], LON[sl[1]]
                for var, kind in (('pioggia', 'rain'), ('neve', 'snow')):
                    Fs, W = [], []
                    for m in M:
                        F = period_field(m, kind, t0, t1, sl)
                        if F is not None: Fs.append(F); W.append(m['w'])
                    if not Fs: continue
                    C = pm_mean(Fs, W); mx.setdefault(var, {})[ar] = round(float(np.nanmax(C)), 1)
                    ttl = f'{LB} · {VARS[var][0]} in 6 ore ({VARS[var][1]}) · {t0:%d/%m %H}:00 → {t1:%d/%m %H}:00 UTC · {len(Fs)} membri'
                    jobs.append(pool.apply_async(_draw_task, (((lat, lon, C, var, ar, os.path.join(OUT, f'{var}_{ar}_{key}.png'), ttl), {'relief': False}),)))
            if mx: P6.append({'k': key, 'from': t0.strftime('%Y-%m-%dT%H:00Z'), 'to': t1.strftime('%Y-%m-%dT%H:00Z'), 'max': mx})
            jobs = [j for j in jobs if not j.ready() or (j.get() and log('disegno non riuscito', j.get()))]
        for j in jobs:
            e = j.get()
            if e: log('disegno non riuscito', e)
        pool.close(); log('6 ore:', len(P6), 'passi')
    H3 = None
    if REGION in ('eu', 'africa') and os.environ.get('H3', '1') == '1':
        try: H3 = h3(IE, NS, M)
        except Exception as e: log('h3 non fatta', repr(e)[:200])
    json.dump({'h3': H3, 'run': ref.strftime('%Y-%m-%dT%HZ'), 'model': 'MV 10 giorni' if REGION.startswith('g10') else 'MV Deep', 'region': REGION, 'tz': TZH, 'hours': HOURS, 'periods': per, 'p6': P6, 'sig': sig, 'areas': {k: v[0] for k, v in AREAS.items()},
               'bb': {k: v[1] for k, v in AREAS.items()}, 'legend': {v: [VARS[v][2][:-1], VARS[v][3]] for v in ('pioggia', 'neve', 'prob')}, 'credit': NS['GEO_CREDIT']},
              open(os.path.join(OUT, 'index.json'), 'w'))
    log('fatto', len(per), 'periodi ·', sig)
if __name__ == '__main__': main()

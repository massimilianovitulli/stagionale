"""Premium high-resolution maps for the next 72 hours, every 3 hours (ItaliaMeteo-ARPAE ICON-2I via Open-Meteo; reduced
grid of 0.15°): föhn (north-west), garbino (Emilia–Puglia), Adriatic snow effect, north-west snow, hail risk.
Writes data/premium.json."""
import os, json, math, datetime as dt, numpy as np
import fetch as F
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); OUT = os.path.join(ROOT, 'data', 'premium.json')
FC = 'https://api.open-meteo.com/v1/forecast'
ICON2I = 'italia_meteo_arpae_icon_2i'
VA = 'temperature_2m,dew_point_2m,wind_direction_10m,wind_gusts_10m,precipitation,snowfall,freezing_level_height,temperature_850hPa,wind_direction_850hPa,cloud_cover,snowfall_height,temperature_500hPa,wind_speed_850hPa,cape,wind_speed_10m,rain'
VB = 'cape,lifted_index,freezing_level_height,wind_speed_10m,wind_speed_500hPa,precipitation,temperature_2m'
BOX = {'sar': (7.6, 10.4, 38.6, 43.3), 'fvg': (11.9, 15.4, 43.4, 46.7), 'nw': (6.6, 10.2, 43.6, 46.75), 'adr': (11.4, 19.1, 39.2, 44.6), 'emi': (9.2, 12.9, 43.6, 45.2)}
VR = {'sar': 'wind_direction_10m,wind_gusts_10m,wind_speed_10m,cloud_cover,precipitation,temperature_2m',
      'fvg': 'wind_direction_10m,wind_gusts_10m,wind_speed_10m,cloud_cover,precipitation,temperature_2m,snowfall,rain,cape,temperature_850hPa',   # the last four: what the bora brings (bora_extra)
      'nw': 'temperature_2m,dew_point_2m,wind_direction_10m,wind_gusts_10m,precipitation,snowfall,freezing_level_height,temperature_850hPa,wind_direction_850hPa,snowfall_height,wind_speed_850hPa,wind_speed_10m,rain',
      'emi': 'temperature_2m,dew_point_2m,wind_direction_10m,wind_gusts_10m,precipitation,snowfall,freezing_level_height,temperature_850hPa,wind_direction_850hPa,snowfall_height,wind_speed_850hPa,wind_speed_10m,rain',
      'adr': 'temperature_2m,dew_point_2m,wind_direction_10m,wind_gusts_10m,precipitation,snowfall,freezing_level_height,temperature_850hPa,wind_direction_850hPa,cloud_cover,snowfall_height,temperature_500hPa,wind_speed_850hPa,cape,wind_speed_10m,cloud_cover_low,cloud_cover_mid,cloud_cover_high'}
GARB_TOWNS = [('Cesena', 12.24, 44.14), ('Rimini', 12.57, 44.06), ('Pesaro', 12.91, 43.91), ('Fano', 13.02, 43.84), ('Senigallia', 13.22, 43.71), ('Ancona', 13.52, 43.62),
              ('Urbino', 12.64, 43.73), ('Macerata', 13.45, 43.3), ('Civitanova', 13.73, 43.31), ('San Benedetto', 13.88, 42.95), ('Ascoli Piceno', 13.58, 42.85), ('Teramo', 13.7, 42.66),
              ('Pescara', 14.21, 42.46), ('Chieti', 14.17, 42.35), ('Vasto', 14.71, 42.11), ('Termoli', 14.99, 42.0), ('Campobasso', 14.66, 41.56), ('Foggia', 15.55, 41.46),
              ('Barletta', 16.28, 41.32), ('Bari', 16.87, 41.12), ('Matera', 16.6, 40.67), ('Potenza', 15.8, 40.64), ('Taranto', 17.24, 40.47), ('Brindisi', 17.94, 40.63), ('Lecce', 18.17, 40.35)]
def wt(v): return max(1.0, len(v.split(',')) / 10)      # Open-Meteo weight per location: more than 10 variables count as several calls
STEP = 0.15   # about 15 km: clouds and snow bands much sharper than at 0.3°
TOWNS = {'nw': [('Cuneo', 7.55, 44.39), ('Mondovì', 7.82, 44.39), ('Ceva', 8.03, 44.39), ('Alessandria', 8.62, 44.91), ('Novi Ligure', 8.79, 44.76), ('Ovada', 8.64, 44.64), ('Acqui Terme', 8.47, 44.68),
                 ('Asti', 8.21, 44.9), ('Torino', 7.69, 45.07), ('Savona', 8.48, 44.31), ('Genova', 8.93, 44.41), ('Passo dei Giovi', 8.95, 44.55),
                 ('Domodossola', 8.29, 46.12), ('Verbania', 8.55, 45.92), ('Locarno', 8.79, 46.17), ('Bellinzona', 9.02, 46.19), ('Lugano', 8.95, 46.0), ('Varese', 8.83, 45.82), ('Como', 9.08, 45.81), ('Novara', 8.62, 45.45), ('Milano', 9.19, 45.46), ('Biella', 8.05, 45.57), ('Aosta', 7.32, 45.74)],
         'emi': [('Piacenza', 9.69, 45.05), ('Bobbio', 9.39, 44.77), ('Borgo Val di Taro', 9.77, 44.49), ('Parma', 10.33, 44.8), ('Castelnovo ne\' Monti', 10.4, 44.43), ('Reggio Emilia', 10.63, 44.7),
                 ('Modena', 10.93, 44.65), ('Pavullo', 10.83, 44.33), ('Sestola', 10.77, 44.23), ('Bologna', 11.34, 44.49), ('Porretta Terme', 10.97, 44.15), ('Ferrara', 11.62, 44.84),
                 ('Imola', 11.71, 44.35), ('Faenza', 11.88, 44.29), ('Forlì', 12.04, 44.22), ('Cesena', 12.24, 44.14), ('Ravenna', 12.2, 44.42), ('Mantova', 10.79, 45.16), ('Cremona', 10.02, 45.13)],
         'sar': [('Cagliari', 9.11, 39.22), ('Oristano', 8.59, 39.9), ('Alghero', 8.32, 40.56), ('Sassari', 8.56, 40.73), ('Olbia', 9.5, 40.92), ('Nuoro', 9.33, 40.32), ('Carloforte', 8.31, 39.14),
                  ('Santa Teresa Gallura', 9.19, 41.24), ('Bonifacio', 9.16, 41.39), ('Ajaccio', 8.74, 41.92), ('Calvi', 8.76, 42.57), ('Bastia', 9.45, 42.7)],
         'fvg': [('Trieste', 13.77, 45.65), ('Monfalcone', 13.53, 45.81), ('Gorizia', 13.62, 45.94), ('Udine', 13.23, 46.06), ('Grado', 13.39, 45.68), ('Lignano', 13.14, 45.68), ('Pordenone', 12.66, 45.96),
                  ('Venezia', 12.33, 45.44), ('Capodistria', 13.73, 45.55), ('Pola', 13.85, 44.87), ('Fiume', 14.44, 45.33), ('Senj', 14.9, 44.99), ('Ravenna', 12.2, 44.42), ('Rimini', 12.57, 44.06), ('Pesaro', 12.91, 43.91), ('Ancona', 13.52, 43.62), ('Zara', 15.23, 44.12)],
         'adr': [('Urbino', 12.64, 43.73), ('Ancona', 13.52, 43.62), ('Perugia', 12.39, 43.11), ('Macerata', 13.45, 43.3), ('Ascoli Piceno', 13.58, 42.85), ('Teramo', 13.7, 42.66), ('L\'Aquila', 13.4, 42.35),
                 ('Pescara', 14.21, 42.46), ('Chieti', 14.17, 42.35), ('Campobasso', 14.66, 41.56), ('Isernia', 14.23, 41.59), ('Foggia', 15.54, 41.46), ('Bari', 16.87, 41.12), ('Potenza', 15.8, 40.64), ('Matera', 16.6, 40.67), ('Lecce', 18.17, 40.35)]}
def log(*a): print('[premium]', *a, flush=True)
def grid(box):
    x0, x1, y0, y1 = box; xs = np.round(np.arange(x0, x1 + 1e-6, STEP), 2); ys = np.round(np.arange(y0, y1 + 1e-6, STEP), 2)
    return xs, ys, [(float(x), float(y)) for y in ys[::-1] for x in xs]          # row-major from north to south
def arr(r, k, n=72):
    a = [np.nan if v is None else v for v in (r.get('hourly', {}).get(k) or [])][:n]
    return np.array(a + [np.nan] * (n - len(a)), float)
def f3(a, how='mean'):
    a = a[:72].reshape(24, 3)
    with np.errstate(all='ignore'): return np.nanmax(a, 1) if how == 'max' else np.nanmean(a, 1)
def rh(t, td): return 100 * np.exp(17.625 * td / (243.04 + td)) / np.exp(17.625 * t / (243.04 + t))
def dirin(d, a, b): return ((d - a) % 360) <= ((b - a) % 360)
cl = lambda x: np.clip(x, 0, 1)
def lev(s): return np.where(s >= 0.75, 3, np.where(s >= 0.5, 2, np.where(s >= 0.25, 1, 0)))
def ase_index(SST, T85, T2, D85, W85=None, LR=None, CAPE=None):
    """Adriatic Snow Effect intensity 0..1 per cell: needs a cold north-easterly flow over the warm sea.
    45 % sea-air contrast SST - T850 (13 °C = start, 20 °C = full), 20 % heat flux from the sea SST - T2m,
    20 % instability (lapse rate 850-500 hPa or CAPE), 15 % wind at 850 hPa (longer fetch, stronger bands)."""
    nz = lambda a, d=0.5: np.nan_to_num(a, nan=d) if a is not None else d
    dT = SST - T85
    inst = cl((nz(LR, 25) - 24) / 8) if LR is not None else 0.5
    if CAPE is not None: inst = np.maximum(inst, cl(nz(CAPE, 0) / 400))
    I = (0.45 * cl((dT - 12) / 8) + 0.2 * cl((SST - T2 - 6) / 10) + 0.2 * inst + 0.15 * (cl((nz(W85, 25) - 10) / 40) if W85 is not None else 0.4))
    return np.nan_to_num(I * (dT >= 11) * dirin(D85, 330, 120))
def snow_levels(FL, SH, P3, conv):
    """minimum snow level (model snowfall limit when available, otherwise freezing level - 300 m, lower with heavy precipitation)
    and graupel / sleet level ('nevischio'): in convective showers the pellets reach about 700 m below the freezing level"""
    SL = np.where(np.isfinite(SH), SH, FL - 300 - 150 * cl(np.nan_to_num(P3) / 4))
    GL = np.minimum(np.where(conv > 0, FL - 700, SL - 150), SL)
    q = lambda a: np.where(np.isfinite(a), np.clip(np.round(a / 50) * 50, 0, None), np.nan)
    return q(SL), q(GL)
CREST = [(39.8, 16.25), (40.2, 16.0), (40.7, 15.6), (41.2, 15.0), (41.7, 14.25), (42.2, 13.75), (42.8, 13.2), (43.4, 12.55), (43.9, 11.7), (44.4, 10.0), (45.0, 9.0)]   # Apennine watershed (lat, lon)
def adriatic_side(pts):
    """1 east of the Apennine watershed (garbino = downslope wind on the Adriatic side), 0 elsewhere"""
    la_, lo_ = zip(*CREST); return np.array([1.0 if x > np.interp(y, la_, lo_) else 0.0 for x, y in pts])
VT = 'cape,lifted_index,precipitation,temperature_2m,dew_point_2m,wind_speed_10m,wind_direction_10m,wind_speed_850hPa,wind_direction_850hPa,temperature_850hPa'
def tornado_map(out, FCU, TP, model='icon_seamless', box=(6.6, 18.8, 36.6, 47.0), st=0.4, key='tornado', tz='Europe/Rome', towns=None):
    """tornado / landspout risk: convective energy, low-level wind shear (10 m to about 1.500 m), low cloud base and showers;
    waterspout risk (sea): warm sea under cold air (sea - 850 hPa temperature, Szilagyi), light winds and showers"""
    xs = np.round(np.arange(box[0], box[1] + 1e-6, st), 2); ys = np.round(np.arange(box[2], box[3] + 1e-6, st), 2)
    pts = [(float(x), float(y)) for y in ys[::-1] for x in xs]
    res = F.om_points(FCU, pts, {'models': model, 'hourly': VT, **TP, 'timezone': tz}, weight=wt(VT))
    G = {k: np.array([f3(arr(r, k), 'max' if k in ('cape', 'precipitation') else 'mean') for r in res]) for k in VT.split(',')}
    def uv(sk, dk):
        U, V = [], []
        for r in res:
            w, d = arr(r, sk) / 3.6, np.radians(arr(r, dk))
            with np.errstate(all='ignore'): U.append(np.nanmean((-w * np.sin(d))[:72].reshape(24, 3), 1)); V.append(np.nanmean((-w * np.cos(d))[:72].reshape(24, 3), 1))
        return np.array(U), np.array(V)
    u1, v1 = uv('wind_speed_10m', 'wind_direction_10m'); u8, v8 = uv('wind_speed_850hPa', 'wind_direction_850hPa')
    shear = np.hypot(u8 - u1, v8 - v1)                                   # m/s between 10 m and ~1.500 m
    CAPE, LI, PR, T, TD, W10, T85 = (np.nan_to_num(G[k], nan=v) for k, v in (('cape', 0), ('lifted_index', 5), ('precipitation', 0), ('temperature_2m', 10), ('dew_point_2m', 0), ('wind_speed_10m', 20), ('temperature_850hPa', 5)))
    LCL = 125 * np.clip(T - TD, 0, None)                                 # cloud base (m)
    tor = (CAPE >= 100) * (PR >= 0.3) * (0.35 * cl(CAPE / 1500) + 0.35 * cl((shear - 8) / 12) + 0.15 * cl((1500 - LCL) / 1000) + 0.15 * cl(-LI / 5))
    EL = np.array([r.get('elevation') if r.get('elevation') is not None else 0 for r in res], float); SEA = EL < 0.5
    SST = np.full(len(pts), np.nan); si = [k for k in range(len(pts)) if SEA[k]]
    if si:
        try: sr = F.om_points('https://marine-api.open-meteo.com/v1/marine', [pts[k] for k in si], {'hourly': 'sea_surface_temperature', **TP, 'timezone': 'Europe/Rome'}, weight=1.0)
        except Exception as e: log('mare non disponibile:', str(e)[:120]); sr = []
        for k, r in zip(si, sr):
            with np.errstate(all='ignore'): SST[k] = np.nanmean(arr(r, 'sea_surface_temperature'))
    dTs = SST[:, None] - T85
    wsp = SEA[:, None] * np.nan_to_num(cl((dTs - 10) / 8) * cl((45 - W10) / 30) * ((PR >= 0.2) | (CAPE >= 50)) * (0.6 + 0.4 * cl(CAPE / 800)))
    out['maps'][key] = dict(box={'x0': float(xs[0]), 'y1': float(ys[-1]), 'nx': len(xs), 'ny': len(ys), 'step': st}, tl=lev(tor).T.tolist(), wl=lev(wsp).T.tolist(),
                                  cape=np.round(CAPE).astype(int).T.tolist(), shear=np.round(shear).astype(int).T.tolist(), **({'times': res[0]['hourly']['time'][:72:3], 'towns': [[n, x, y] for n, x, y in towns]} if towns else {}))
    log(key, len(pts), 'punti · celle tornado', int((lev(tor) > 0).sum()), '· trombe marine', int((lev(wsp) > 0).sum()))
US_TOR = [('Oklahoma City', -97.52, 35.47), ('Tulsa', -95.99, 36.15), ('Dallas', -96.8, 32.78), ('Wichita', -97.34, 37.69), ('Kansas City', -94.58, 39.1), ('Omaha', -95.94, 41.26),
          ('Des Moines', -93.61, 41.59), ('St. Louis', -90.2, 38.63), ('Memphis', -90.05, 35.15), ('Nashville', -86.78, 36.16), ('Birmingham', -86.8, 33.52), ('Jackson', -90.18, 32.3),
          ('Little Rock', -92.29, 34.75), ('Houston', -95.37, 29.76), ('Chicago', -87.63, 41.88), ('Indianapolis', -86.16, 39.77), ('Denver', -104.99, 39.74), ('Atlanta', -84.39, 33.75), ('New Orleans', -90.07, 29.95)]
# Mediterranean cyclones and medicanes: closed lows over the sea, wind around them, and how "tropical" they look (warm sea under cold air aloft, symmetric strong wind, convection)
VM = 'pressure_msl,wind_gusts_10m,wind_speed_10m,temperature_500hPa,precipitation,cape'
MED_TOWNS = [('Roma', 12.5, 41.9), ('Napoli', 14.27, 40.85), ('Palermo', 13.36, 38.12), ('Catania', 15.09, 37.5), ('Cagliari', 9.11, 39.22), ('Bari', 16.87, 41.12), ('Atene', 23.73, 37.98),
             ('Tunisi', 10.18, 36.8), ('Tripoli', 13.19, 32.89), ('Bengasi', 20.07, 32.12), ('Malta', 14.51, 35.9), ('Marsiglia', 5.37, 43.3), ('Barcellona', 2.17, 41.39), ('Algeri', 3.06, 36.75), ('Heraklion', 25.14, 35.34), ('Genova', 8.93, 44.41)]
def medicane_map(out, FCU, TP, model='icon_seamless'):
    st = 0.75; xs = np.round(np.arange(-5.5, 36.0 + 1e-6, st), 2); ys = np.round(np.arange(30.0, 46.0 + 1e-6, st), 2)   # 0.75°: about 1,200 points, enough to find the lows
    pts = [(float(x), float(y)) for y in ys[::-1] for x in xs]; nx, ny = len(xs), len(ys)
    LAND = _land50(pts)
    res = F.om_points(FCU, pts, {'models': model, 'hourly': VM, **TP, 'timezone': 'Europe/Rome'}, weight=wt(VM))
    times = res[0]['hourly']['time'][:72:3]
    P3 = np.array([f3(arr(r, 'pressure_msl')) for r in res]); GU = np.array([f3(arr(r, 'wind_gusts_10m'), 'max') for r in res]); W = np.array([f3(arr(r, 'wind_speed_10m')) for r in res])
    T5 = np.array([f3(arr(r, 'temperature_500hPa')) for r in res]); CA = np.array([f3(arr(r, 'cape'), 'max') for r in res]); PR = np.array([np.nansum(arr(r, 'precipitation')[:72].reshape(24, 3), 1) for r in res])
    try:
        sea = [k for k in range(len(pts)) if not LAND[k]][::2]
        sr = F.om_points('https://marine-api.open-meteo.com/v1/marine', [pts[k] for k in sea], {'hourly': 'sea_surface_temperature', 'forecast_days': 1, 'timezone': 'Europe/Rome'}, weight=1.0)
        SST = float(np.nanmean([np.nanmean(arr(r, 'sea_surface_temperature')) for r in sr]))
    except Exception as e: log('mare non disponibile:', str(e)[:120]); SST = 17.0
    lows = []
    for j in range(24):
        G = P3[:, j].reshape(ny, nx); L = []
        for a in range(2, ny - 2):
            for b in range(2, nx - 2):
                v = G[a, b]
                if not np.isfinite(v) or v > 1008 or v > np.nanmin(G[a - 2:a + 3, b - 2:b + 3]): continue
                ring = np.concatenate([G[a - 2, b - 2:b + 3], G[a + 2, b - 2:b + 3], G[a - 1:a + 2, b - 2], G[a - 1:a + 2, b + 2]]); depth = float(np.nanmean(ring) - v)
                if depth < 2.0: continue
                k = a * nx + b; near = [(a + da) * nx + (b + db) for da in range(-3, 4) for db in range(-3, 4) if 0 <= a + da < ny and 0 <= b + db < nx]
                wq = [W[q, j] for q in near if np.isfinite(W[q, j])]; quad = [np.nanmax([W[(a + da) * nx + (b + db), j] for da in r1_ for db in r2_ if 0 <= a + da < ny and 0 <= b + db < nx] or [0]) for r1_, r2_ in ((range(-3, 0), range(-3, 0)), (range(-3, 0), range(1, 4)), (range(1, 4), range(-3, 0)), (range(1, 4), range(1, 4)))]
                sym = float(min(quad) / max(1, max(quad))); gmax = float(np.nanmax([GU[q, j] for q in near])); seafrac = float(np.mean([not LAND[q] for q in near]))
                warm = SST - float(np.nan_to_num(T5[k, j], nan=-20))   # sea minus 500 hPa: above ~40 °C the column is very unstable over the sea
                trop = (seafrac >= 0.6) * (0.35 * cl((gmax - 60) / 50) + 0.25 * cl((sym - 0.3) / 0.4) + 0.2 * cl((warm - 38) / 8) + 0.2 * cl(float(np.nanmax([CA[q, j] for q in near])) / 600))
                L.append([float(xs[b]), float(ys[::-1][a]), int(round(v)), int(round(gmax)), round(float(trop), 2), round(depth, 1)])
        L.sort(key=lambda z: z[2]); lows.append(L[:6])
    iv = lambda a: [None if not np.isfinite(v) else int(round(v)) for v in a]
    out['maps']['medicane'] = dict(box={'x0': float(xs[0]), 'y1': float(ys[-1]), 'nx': nx, 'ny': ny, 'step': st}, times=times, g=[iv(GU[:, j]) for j in range(24)], p=[iv(P3[:, j]) for j in range(24)],
                                   lows=lows, sst=round(SST, 1), towns=[[n, x, y] for n, x, y in MED_TOWNS])
    log('medicane', len(pts), 'punti · minimi', sum(len(l) for l in lows), '· tropicali', sum(1 for l in lows for z in l if z[4] >= 0.6), '· mare', round(SST, 1), '°C')
CEV_TOWNS = [('Nîmes', 4.36, 43.84), ('Alès', 4.08, 44.12), ('Montpellier', 3.88, 43.61), ('Avignon', 4.81, 43.95), ('Privas', 4.6, 44.73), ('Aubenas', 4.39, 44.62),
             ('Mende', 3.5, 44.52), ('Le Vigan', 3.6, 43.99), ('Béziers', 3.22, 43.34), ('Valence', 4.89, 44.93), ('Marseille', 5.37, 43.3), ('Nice', 7.26, 43.7)]
VW = 'wind_speed_10m,wind_direction_10m,wind_gusts_10m,cloud_cover,precipitation'
WINDS = {
    # mistral down the Rhône valley (N-NW) and tramontane in Languedoc-Roussillon (NW): high pressure over France, low over the Gulf of Genoa
    'mistral': dict(box=(1.6, 7.6, 42.2, 45.8), st=0.12, model='meteofrance_arome_france', tz='Europe/Paris',
                    parts=[(-99, 3.6, -99, 44.0, 280, 345, ((1.44, 43.6), (2.9, 42.7))), (-99, 99, -99, 99, 315, 30, ((4.85, 45.76), (5.37, 43.3)))],
                    towns=[('Lione', 4.85, 45.76), ('Valence', 4.89, 44.93), ('Montélimar', 4.75, 44.56), ('Avignon', 4.81, 43.95), ('Marsiglia', 5.37, 43.3), ('Tolone', 5.93, 43.12),
                           ('Montpellier', 3.88, 43.61), ('Narbonne', 3.0, 43.18), ('Perpignan', 2.9, 42.7), ('Nizza', 7.26, 43.7), ('Carcassonne', 2.35, 43.21)]),
    # cierzo down the Ebro valley (W-NW, Bilbao high vs Mediterranean low) and tramontana over Empordà and the Balearics (N-NE)
    'cierzo': dict(box=(-2.6, 4.6, 38.8, 43.4), st=0.15, model='meteofrance_arome_france', tz='Europe/Madrid',
                   parts=[(-99, 0.8, -99, 99, 260, 335, ((-2.93, 43.26), (2.17, 41.39))), (0.8, 99, -99, 99, 310, 60, ((1.44, 43.6), (2.17, 41.39)))],
                   towns=[('Saragozza', -0.88, 41.65), ('Logroño', -2.45, 42.47), ('Huesca', -0.41, 42.14), ('Lleida', 0.62, 41.62), ('Tortosa', 0.52, 40.81), ('Figueres', 2.96, 42.27),
                          ('Girona', 2.82, 41.98), ('Barcellona', 2.17, 41.39), ('Palma', 2.65, 39.57), ('Maó', 4.26, 39.89), ('Tarragona', 1.25, 41.12)]),
    # Santa Ana: dry NE wind down the passes of southern California (high over the Great Basin, Tonopah, vs the coast, Los Angeles); fire weather
    'santaana': dict(box=(-120.4, -115.8, 32.5, 35.0), st=0.08, model='gfs_seamless', tz='America/Los_Angeles',
                     parts=[(-99, 99, -99, 99, 0, 100, ((-117.23, 38.07), (-118.24, 34.05)))],
                     towns=[('Los Angeles', -118.24, 34.05), ('Malibu', -118.78, 34.03), ('Santa Clarita', -118.54, 34.39), ('Ventura', -119.23, 34.27), ('Santa Barbara', -119.7, 34.42),
                            ('San Bernardino', -117.29, 34.11), ('Riverside', -117.4, 33.95), ('Anaheim', -117.91, 33.84), ('San Diego', -117.16, 32.72), ('Palm Springs', -116.55, 33.83), ('Pasadena', -118.14, 34.15)]),
    # chinook: warm W-SW wind falling from the Rockies onto the Alberta and Montana plains (higher pressure on the Pacific side, lee trough on the plains)
    'chinook': dict(box=(-116.5, -110.0, 47.2, 52.6), st=0.15, model='gfs_seamless', tz='America/Edmonton',
                    parts=[(-99, 99, -99, 99, 200, 300, ((-123.1, 49.25), (-112.84, 49.69)))],
                    towns=[('Calgary', -114.07, 51.05), ('Lethbridge', -112.84, 49.69), ('Pincher Creek', -113.95, 49.49), ('Medicine Hat', -110.68, 50.04), ('Canmore', -115.35, 51.09),
                           ('Red Deer', -113.81, 52.27), ('High River', -113.87, 50.58), ('Cardston', -113.3, 49.2), ('Browning', -113.01, 48.56), ('Great Falls', -111.3, 47.5)]),
    # pampero: cold S-SW wind behind a cold front over the Pampas and the Río de la Plata (high to the south, Bahía Blanca, low to the north, Resistencia)
    'pampero': dict(box=(-65.0, -53.8, -39.2, -30.5), st=0.25, model='gfs_seamless', tz='America/Argentina/Buenos_Aires',
                    parts=[(-99, 99, -99, 99, 170, 260, ((-62.27, -38.72), (-58.98, -27.45)))],
                    towns=[('Buenos Aires', -58.38, -34.6), ('La Plata', -57.95, -34.92), ('Montevideo', -56.16, -34.9), ('Rosario', -60.64, -32.95), ('Mar del Plata', -57.55, -38.0),
                           ('Bahía Blanca', -62.27, -38.72), ('Santa Rosa', -64.29, -36.62), ('Córdoba', -64.18, -31.42), ('Punta del Este', -54.95, -34.96), ('Colonia', -57.84, -34.46), ('Paraná', -60.53, -31.73)]),
    # meltemi: N-NE summer wind over the Aegean (high over the Balkans, Sofia, thermal low over Anatolia, Adana); NW in the southern Aegean
    'meltemi': dict(box=(22.5, 28.5, 35.0, 41.0), st=0.15, model='icon_seamless', tz='Europe/Athens',
                    parts=[(-99, 99, -99, 99, 300, 50, ((23.32, 42.7), (35.32, 37.0)))],
                    towns=[('Atene', 23.73, 37.98), ('Salonicco', 22.94, 40.64), ('Mykonos', 25.33, 37.45), ('Santorini', 25.43, 36.42), ('Naxos', 25.38, 37.1), ('Paros', 25.15, 37.08),
                           ('Rodi', 28.22, 36.43), ('Kos', 27.29, 36.89), ('Mitilene', 26.55, 39.11), ('Chio', 26.14, 38.37), ('Heraklion', 25.14, 35.34), ('Bodrum', 27.43, 37.03), ('Smirne', 27.14, 38.42), ('Skiathos', 23.49, 39.16)]),
    # levante (E) and poniente (W) through the Strait of Gibraltar: the strait funnels them; Tarifa is the kitesurf capital
    'levante': dict(box=(-7.0, -2.5, 35.4, 37.2), st=0.08, model='icon_seamless', tz='Europe/Madrid',
                    parts=[(-99, 99, -99, 99, 45, 135, ((-0.48, 38.35), (-6.95, 37.26))), (-99, 99, -99, 99, 225, 315, ((-6.95, 37.26), (-0.48, 38.35)))],
                    towns=[('Tarifa', -5.6, 36.01), ('Algeciras', -5.45, 36.13), ('Gibilterra', -5.35, 36.14), ('Cadice', -6.29, 36.53), ('Barbate', -5.92, 36.19), ('Bolonia', -5.77, 36.09),
                           ('Málaga', -4.42, 36.72), ('Marbella', -4.88, 36.51), ('Tangeri', -5.83, 35.77), ('Ceuta', -5.32, 35.89), ('Conil', -6.09, 36.28)]),
    # zonda: hot dry W-NW wind falling from the Andes on Mendoza and San Juan (higher pressure on the Chilean side)
    'zonda': dict(box=(-70.5, -66.5, -35.5, -31.0), st=0.1, model='gfs_seamless', tz='America/Argentina/Mendoza',
                  parts=[(-99, 99, -99, 99, 240, 340, ((-70.67, -33.45), (-68.84, -32.89)))],
                  towns=[('Mendoza', -68.84, -32.89), ('San Juan', -68.54, -31.54), ('San Rafael', -68.33, -34.62), ('Uspallata', -69.35, -32.59), ('Tunuyán', -69.02, -33.58),
                         ('Malargüe', -69.59, -35.48), ('Potrerillos', -69.2, -32.96), ('Santiago del Cile', -70.67, -33.45)]),
    # scirocco: warm humid SE wind over Italy (low to the west, Sardinia-Balearics, higher pressure to the east, Greece); with it, high water in Venice and storm surges in the Adriatic
    'scirocco': dict(box=(7.0, 19.0, 36.5, 46.5), st=0.25, model='icon_seamless', tz='Europe/Rome',
                     parts=[(-99, 99, -99, 99, 100, 170, ((23.73, 37.98), (9.11, 39.22)))],
                     towns=[('Venezia', 12.33, 45.44), ('Trieste', 13.77, 45.65), ('Ancona', 13.52, 43.62), ('Pescara', 14.21, 42.46), ('Bari', 16.87, 41.12), ('Lecce', 18.17, 40.35),
                            ('Reggio Calabria', 15.65, 38.11), ('Palermo', 13.36, 38.12), ('Catania', 15.09, 37.5), ('Napoli', 14.27, 40.85), ('Roma', 12.5, 41.9), ('Genova', 8.93, 44.41), ('Cagliari', 9.11, 39.22)])}
def wind_map(out, FCU, TP, key, model=None):
    """regional wind map (gusts, direction, pressure push), like the mistral over Sardinia: one direction sector and one pressure pair per part of the map"""
    W_ = WINDS[key]; b = W_['box']; st = W_['st']
    xs = np.round(np.arange(b[0], b[1] + 1e-6, st), 2); ys = np.round(np.arange(b[2], b[3] + 1e-6, st), 2); pts = [(float(x), float(y)) for y in ys[::-1] for x in xs]
    res = F.om_points(FCU, pts, {'models': model or W_['model'], 'hourly': VW, **TP, 'timezone': W_['tz']}, weight=wt(VW))
    pp = F.om_points(FCU, [q for part in W_['parts'] for q in part[6]], {'hourly': 'pressure_msl', **TP, 'timezone': W_['tz']}, weight=1.0)
    PP = [f3(arr(r, 'pressure_msl')) for r in pp]
    Gu = np.array([f3(arr(r, 'wind_gusts_10m'), 'max') for r in res]); W10 = np.array([f3(arr(r, 'wind_speed_10m')) for r in res])
    CC = np.array([f3(arr(r, 'cloud_cover')) for r in res]); PR = np.array([np.nansum(arr(r, 'precipitation')[:72].reshape(24, 3), 1) for r in res])
    U, V = [], []
    for r in res:
        w, d = arr(r, 'wind_speed_10m') / 3.6, np.radians(arr(r, 'wind_direction_10m'))
        with np.errstate(all='ignore'): U.append(np.nanmean((-w * np.sin(d))[:72].reshape(24, 3), 1)); V.append(np.nanmean((-w * np.cos(d))[:72].reshape(24, 3), 1))
    U, V = np.array(U), np.array(V); D10 = (np.degrees(np.arctan2(-U, -V)) + 360) % 360
    # each wind is scored everywhere with its own direction and pressure push, full weight in its home area and 60% outside it; the map keeps the stronger one,
    # so there is no hard edge between the two winds; gusts under 45 km/h never count (hills and coasts are gusty anyway)
    lv = np.zeros_like(Gu)
    for j, (x0, x1, y0, y1, da, db, _) in enumerate(W_['parts']):
        home = np.array([(x0 <= x < x1) and (y0 <= y < y1) for x, y in pts], float)[:, None]; dP = PP[2 * j] - PP[2 * j + 1]
        s = dirin(D10, da, db) * (np.nan_to_num(Gu) >= 45) * (0.45 * cl((np.nan_to_num(Gu) - 40) / 60) + 0.2 * cl((np.nan_to_num(W10) - 25) / 45) + 0.35 * cl((dP[None, :] - 3) / 10))
        lv = np.maximum(lv, s * (0.6 + 0.4 * home))
    out['maps'][key] = dict(box={'x0': float(xs[0]), 'y1': float(ys[-1]), 'nx': len(xs), 'ny': len(ys), 'step': st}, times=res[0]['hourly']['time'][:72:3], u10=np.round(np.nan_to_num(U)).astype(int).T.tolist(), v10=np.round(np.nan_to_num(V)).astype(int).T.tolist(),
                            lev=lev(lv).T.tolist(), g=np.round(np.nan_to_num(Gu)).astype(int).T.tolist(), dark=((np.nan_to_num(CC) >= 60) | (PR >= 0.2)).astype(int).T.tolist(), towns=[[n, x, y] for n, x, y in W_['towns']])
    log(key, len(pts), 'punti · raffica max', int(np.nanmax(Gu)), 'km/h · celle', int((lev(lv) > 0).sum()))
VL = 'snowfall,precipitation,temperature_850hPa,wind_speed_850hPa,wind_direction_850hPa,temperature_2m,surface_temperature,cape,cloud_cover_low,cloud_cover_mid,cloud_cover_high'
LES_TOWNS = [('Buffalo', -78.88, 42.89), ('Erie', -80.09, 42.13), ('Cleveland', -81.69, 41.5), ('Rochester', -77.61, 43.16), ('Syracuse', -76.15, 43.05), ('Watertown', -75.91, 43.97),
             ('Toronto', -79.38, 43.65), ('Detroit', -83.05, 42.33), ('Chicago', -87.63, 41.88), ('Grand Rapids', -85.67, 42.96), ('Traverse City', -85.62, 44.76),
             ('Marquette', -87.4, 46.54), ('Sault Ste. Marie', -84.35, 46.5), ('Duluth', -92.1, 46.79), ('Barrie', -79.69, 44.39), ('Owen Sound', -80.94, 44.57)]
def _inpoly(x, y, ring):
    ins = False; n = len(ring); j = n - 1
    for i in range(n):
        xi, yi = ring[i]; xj, yj = ring[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi: ins = not ins
        j = i
    return ins
def les_map(out, FCU, TP, model='gfs_seamless'):
    """Lake-effect snow on the Great Lakes: cold air (850 hPa) crossing much warmer lake water. Like the Adriatic snow effect:
    intensity on the lakes = 50% lake-air difference at 1,500 m (from 13 °C), 20% heat from the lake to the air, 15% convective energy, 15% wind at 1,500 m."""
    st = 0.2; xs = np.round(np.arange(-92.4, -75.0 + 1e-6, st), 2); ys = np.round(np.arange(41.0, 49.0 + 1e-6, st), 2)
    pts = [(float(x), float(y)) for y in ys[::-1] for x in xs]
    lakes = [r for r in json.load(open(os.path.join(ROOT, 'data', 'geo', 'na_lakes.json')))['lakes'] if len(r) > 60]
    bb = [(min(q[0] for q in r), max(q[0] for q in r), min(q[1] for q in r), max(q[1] for q in r)) for r in lakes]
    LAKE = np.array([any(b[0] <= x <= b[1] and b[2] <= y <= b[3] and _inpoly(x, y, r) for r, b in zip(lakes, bb)) for x, y in pts], float)[:, None]
    res = F.om_points(FCU, pts, {'models': model, 'hourly': VL, **TP, 'timezone': 'America/New_York'}, weight=wt(VL))
    times = res[0]['hourly']['time'][:72:3]
    SN = np.array([np.nansum(arr(r, 'snowfall')[:72].reshape(24, 3), 1) for r in res]); PR = np.array([np.nansum(arr(r, 'precipitation')[:72].reshape(24, 3), 1) for r in res])
    G = {k: np.array([f3(arr(r, k), 'max' if k == 'cape' else 'mean') for r in res]) for k in ('temperature_850hPa', 'temperature_2m', 'surface_temperature', 'cape', 'wind_speed_850hPa')}
    U, V = [], []
    for r in res:
        w, d = arr(r, 'wind_speed_850hPa') / 3.6, np.radians(arr(r, 'wind_direction_850hPa'))
        with np.errstate(all='ignore'): U.append(np.nanmean((-w * np.sin(d))[:72].reshape(24, 3), 1)); V.append(np.nanmean((-w * np.cos(d))[:72].reshape(24, 3), 1))
    U, V = np.array(U), np.array(V)
    TL = G['surface_temperature']; TL = np.where(np.isfinite(TL), TL, np.nanmean(TL[LAKE[:, 0] > 0]) if (LAKE > 0).any() else 4.0)
    dT = TL - G['temperature_850hPa']
    I = (dT >= 13) * (0.5 * cl((dT - 13) / 12) + 0.2 * cl((TL - G['temperature_2m']) / 10) + 0.15 * cl(np.nan_to_num(G['cape']) / 300) + 0.15 * cl((np.nan_to_num(G['wind_speed_850hPa']) - 15) / 40)) * LAKE
    ix = lambda x, y: int(np.argmin([(px - x) ** 2 + (py - y) ** 2 for px, py in pts]))
    towns = [[n, x, y, [round(float(v), 1) for v in SN[ix(x, y)]]] for n, x, y in LES_TOWNS]
    CL3 = [np.round(np.nan_to_num(np.array([f3(arr(r, k)) for r in res]))).astype(int).T.tolist() for k in ('cloud_cover_low', 'cloud_cover_mid', 'cloud_cover_high')]
    out['maps']['les'] = dict(box={'x0': float(xs[0]), 'y1': float(ys[-1]), 'nx': len(xs), 'ny': len(ys), 'step': st}, times=times, cl=CL3, lesi=np.round(np.nan_to_num(I) * 100).astype(int).T.tolist(),
                              snow=np.round(np.nan_to_num(SN), 1).T.tolist(), prec=np.round(np.clip(np.nan_to_num(PR) - np.nan_to_num(SN) * 0.7, 0, None), 1).T.tolist(),
                              u85=np.round(np.nan_to_num(U)).astype(int).T.tolist(), v85=np.round(np.nan_to_num(V)).astype(int).T.tolist(), towns=towns)
    log('les', len(pts), 'punti · laghi', int(LAKE.sum()), '· neve max', round(float(np.nanmax(SN)), 1), 'cm/3h · intensità max', int(np.nanmax(I) * 100), '· acqua dei laghi', round(float(np.nanmean(TL[LAKE[:, 0] > 0])), 1), '°C')
# Sea of Japan and Yellow Sea, rough outlines: the land mask cuts the coast, these only keep out the Pacific and the East China Sea
JSEA = [(127.5, 34.0), (129.5, 33.6), (131.0, 34.4), (133.0, 35.6), (136.0, 35.8), (137.5, 37.0), (139.5, 38.2), (140.0, 40.0), (140.0, 41.3), (140.2, 42.4), (141.3, 43.4), (141.6, 45.5),
        (142.2, 46.5), (140.0, 48.0), (132.0, 43.0), (129.0, 41.0), (129.5, 37.5), (128.5, 35.2)]
YSEA = [(119.0, 35.0), (121.0, 40.5), (124.5, 40.0), (126.8, 37.5), (126.4, 34.3), (126.0, 33.0), (122.0, 31.0)]
JK_TOWNS = [('Niigata', 139.02, 37.92), ('Toyama', 137.21, 36.7), ('Kanazawa', 136.65, 36.56), ('Fukui', 136.22, 36.06), ('Tottori', 134.24, 35.5), ('Matsue', 133.05, 35.47),
            ('Akita', 140.1, 39.72), ('Aomori', 140.74, 40.82), ('Sapporo', 141.35, 43.06), ('Asahikawa', 142.36, 43.77), ('Niseko', 140.69, 42.8), ('Yamagata', 140.36, 38.24),
            ('Hakuba', 137.86, 36.7), ('Tokyo', 139.69, 35.69), ('Seul', 126.98, 37.57), ('Gangneung', 128.9, 37.75), ('Gwangju', 126.85, 35.16), ('Jeonju', 127.15, 35.82), ('Fukuoka', 130.4, 33.59)]
def _land50(pts):
    rings = json.load(open(os.path.join(ROOT, 'data', 'geo', 'land50.json'))); x0 = min(p[0] for p in pts) - 1; x1 = max(p[0] for p in pts) + 1; y0 = min(p[1] for p in pts) - 1; y1 = max(p[1] for p in pts) + 1
    R = [(r, (min(q[0] for q in r), max(q[0] for q in r), min(q[1] for q in r), max(q[1] for q in r))) for r in rings]
    R = [(r, b) for r, b in R if b[1] >= x0 and b[0] <= x1 and b[3] >= y0 and b[2] <= y1]
    return np.array([any(b[0] <= x <= b[1] and b[2] <= y <= b[3] and _inpoly(x, y, r) for r, b in R) for x, y in pts])
def jk_snow(out, FCU, TP, model='gfs_seamless'):
    """Sea-effect snow on Japan and Korea (the winter monsoon from Siberia over the warm Sea of Japan and Yellow Sea): same index as the Great Lakes.
    Snow on land, intensity on the two seas only; the Pacific side stays dry with the NW monsoon."""
    st = 0.25; xs = np.round(np.arange(124.0, 145.5 + 1e-6, st), 2); ys = np.round(np.arange(33.0, 45.5 + 1e-6, st), 2)
    pts = [(float(x), float(y)) for y in ys[::-1] for x in xs]
    LAND = _land50(pts); SEA = np.array([(not l) and (_inpoly(x, y, JSEA) or _inpoly(x, y, YSEA)) for (x, y), l in zip(pts, LAND)], float)[:, None]
    res = F.om_points(FCU, pts, {'models': model, 'hourly': VL, **TP, 'timezone': 'Asia/Tokyo'}, weight=wt(VL))
    times = res[0]['hourly']['time'][:72:3]
    SN = np.array([np.nansum(arr(r, 'snowfall')[:72].reshape(24, 3), 1) for r in res]) * LAND[:, None]
    G = {k: np.array([f3(arr(r, k), 'max' if k == 'cape' else 'mean') for r in res]) for k in ('temperature_850hPa', 'temperature_2m', 'surface_temperature', 'cape', 'wind_speed_850hPa')}
    U, V = [], []
    for r in res:
        w, d = arr(r, 'wind_speed_850hPa') / 3.6, np.radians(arr(r, 'wind_direction_850hPa'))
        with np.errstate(all='ignore'): U.append(np.nanmean((-w * np.sin(d))[:72].reshape(24, 3), 1)); V.append(np.nanmean((-w * np.cos(d))[:72].reshape(24, 3), 1))
    U, V = np.array(U), np.array(V)
    TS = G['surface_temperature']; TS = np.where(np.isfinite(TS), TS, np.nanmean(TS[SEA[:, 0] > 0]) if (SEA > 0).any() else 10.0)
    dT = TS - G['temperature_850hPa']
    I = (dT >= 13) * (0.5 * cl((dT - 13) / 12) + 0.2 * cl((TS - G['temperature_2m']) / 10) + 0.15 * cl(np.nan_to_num(G['cape']) / 300) + 0.15 * cl((np.nan_to_num(G['wind_speed_850hPa']) - 15) / 40)) * SEA
    ix = lambda x, y: int(np.argmin([(px - x) ** 2 + (py - y) ** 2 + (0 if l else 9) for (px, py), l in zip(pts, LAND)]))
    towns = [[n, x, y, [round(float(v), 1) for v in SN[ix(x, y)]]] for n, x, y in JK_TOWNS]
    CL3 = [np.round(np.nan_to_num(np.array([f3(arr(r, k)) for r in res]))).astype(int).T.tolist() for k in ('cloud_cover_low', 'cloud_cover_mid', 'cloud_cover_high')]
    out['maps']['jpsnow'] = dict(box={'x0': float(xs[0]), 'y1': float(ys[-1]), 'nx': len(xs), 'ny': len(ys), 'step': st}, times=times, cl=CL3, sei=np.round(np.nan_to_num(I) * 100).astype(int).T.tolist(),
                                 snow=np.round(np.nan_to_num(SN), 1).T.tolist(), u85=np.round(np.nan_to_num(U)).astype(int).T.tolist(), v85=np.round(np.nan_to_num(V)).astype(int).T.tolist(), towns=towns)
    log('jpsnow', len(pts), 'punti · mare', int(SEA.sum()), '· neve max', round(float(np.nanmax(SN)), 1), 'cm/3h · intensità max', int(np.nanmax(I) * 100), '· mare', round(float(np.nanmean(TS[SEA[:, 0] > 0])), 1), '°C')
AQ = 'https://air-quality-api.open-meteo.com/v1/air-quality'
DUST = {'dust': dict(box=(6.6, 18.6, 36.6, 47.1), step=0.3, sub=None,
                     towns=[('Palermo', 13.36, 38.12), ('Catania', 15.09, 37.5), ('Cagliari', 9.11, 39.22), ('Reggio Calabria', 15.65, 38.11), ('Bari', 16.87, 41.12), ('Napoli', 14.27, 40.85),
                            ('Roma', 12.5, 41.9), ('Pescara', 14.21, 42.46), ('Firenze', 11.25, 43.77), ('Bologna', 11.34, 44.49), ('Venezia', 12.33, 45.44), ('Milano', 9.19, 45.46), ('Torino', 7.69, 45.07), ('Genova', 8.93, 44.41)]),
        'calima': dict(box=(-18.6, 4.4, 26.8, 44.0), step=0.4, sub=[(-9.8, 4.4, 35.8, 44.0), (-18.6, -11.8, 26.8, 30.6)],
                       towns=[('Santa Cruz de Tenerife', -16.25, 28.47), ('Las Palmas', -15.42, 28.12), ('Arrecife', -13.55, 28.96), ('Puerto del Rosario', -13.86, 28.5), ('Sevilla', -5.98, 37.39), ('Málaga', -4.42, 36.72),
                              ('Almería', -2.46, 36.84), ('Murcia', -1.13, 37.99), ('Valencia', -0.38, 39.47), ('Madrid', -3.7, 40.42), ('Barcelona', 2.17, 41.39), ('Palma', 2.65, 39.57), ('Bilbao', -2.93, 43.26), ('Lisboa', -9.14, 38.72)]),
        # sand and dust storms over the Sahara, the Sahel and the Middle East (haboob, shamal, khamsin): CAMS global, about 45 km
        'sabbia': dict(box=(-18.0, 62.0, 8.0, 38.0), step=0.8, sub=None,
                       towns=[('Il Cairo', 31.24, 30.04), ('Khartoum', 32.53, 15.5), ('Niamey', 2.11, 13.51), ('Nouakchott', -15.98, 18.08), ('Dakar', -17.45, 14.69), ('Marrakech', -7.99, 31.63),
                              ('Algeri', 3.06, 36.75), ('Tripoli', 13.19, 32.89), ('Riad', 46.72, 24.69), ('Gedda', 39.17, 21.49), ('Dubai', 55.27, 25.2), ('Doha', 51.53, 25.29), ('Kuwait', 47.98, 29.38),
                              ('Baghdad', 44.36, 33.31), ('Teheran', 51.39, 35.69), ('N\'Djamena', 15.04, 12.13), ('Bamako', -8.0, 12.64), ('Tamanrasset', 5.52, 22.79), ('Amman', 35.93, 31.95)])}
VD = 'precipitation,cape,wind_speed_850hPa,wind_direction_850hPa,temperature_500hPa,wind_speed_10m,wind_direction_10m,temperature_2m'
DANA_TOWNS = [('Valencia', -0.38, 39.47), ('Castellón', -0.04, 39.99), ('Alicante', -0.49, 38.35), ('Murcia', -1.13, 37.99), ('Cartagena', -0.99, 37.6), ('Almería', -2.46, 36.84),
              ('Málaga', -4.42, 36.72), ('Granada', -3.6, 37.18), ('Albacete', -1.86, 38.99), ('Tarragona', 1.25, 41.12), ('Barcelona', 2.17, 41.39), ('Palma', 2.65, 39.57), ('Ibiza', 1.43, 38.91)]
def dana_map(out, FCU, TP, model='icon_eu', key='dana', box=(-5.4, 4.6, 36.0, 42.6), st=0.15, sector=(30, 150), towns=None, tz='Europe/Madrid'):
    """DANA / gota fría on the Spanish Mediterranean side: torrential rain from moist easterly flow (levante) under a cut-off cold pool aloft.
    Risk = 40% rain in 3 hours, 25% convective energy, 20% onshore E-NE flow at 1.500 m, 15% cold air at 5.500 m."""
    xs = np.round(np.arange(box[0], box[1] + 1e-6, st), 2); ys = np.round(np.arange(box[2], box[3] + 1e-6, st), 2)
    pts = [(float(x), float(y)) for y in ys[::-1] for x in xs]
    res = F.om_points(FCU, pts, {'models': model, 'hourly': VD, **TP, 'timezone': tz}, weight=wt(VD))
    P3 = np.array([np.nansum(arr(r, 'precipitation')[:72].reshape(24, 3), 1) for r in res])
    G = {k: np.array([f3(arr(r, k), 'max' if k == 'cape' else 'mean') for r in res]) for k in ('cape', 'temperature_500hPa', 'wind_speed_850hPa')}
    U, V = [], []
    for r in res:
        w, d = arr(r, 'wind_speed_850hPa'), np.radians(arr(r, 'wind_direction_850hPa'))
        with np.errstate(all='ignore'): U.append(np.nanmean((-w * np.sin(d))[:72].reshape(24, 3), 1)); V.append(np.nanmean((-w * np.cos(d))[:72].reshape(24, 3), 1))
    U, V = np.array(U), np.array(V); D85 = (np.degrees(np.arctan2(-U, -V)) + 360) % 360; W85 = np.hypot(U, V)
    CAPE, T5 = np.nan_to_num(G['cape']), np.nan_to_num(G['temperature_500hPa'], nan=-10)
    onshore = dirin(D85, *sector) * cl((W85 - 15) / 35)
    risk = (P3 >= 2) * (0.4 * cl(P3 / 30) + 0.25 * cl(CAPE / 800) + 0.2 * onshore + 0.15 * cl((-T5 - 16) / 8))
    ix = lambda x, y: int(np.argmin([(px - x) ** 2 + (py - y) ** 2 for px, py in pts]))
    towns = [[n, x, y, [round(float(v), 1) for v in P3[ix(x, y)]]] for n, x, y in (towns or DANA_TOWNS)]
    out['maps'][key] = dict(box={'x0': float(xs[0]), 'y1': float(ys[-1]), 'nx': len(xs), 'ny': len(ys), 'step': st}, prec=np.round(P3, 1).T.tolist(), lev=lev(risk).T.tolist(),
                               cold=((T5 <= -20) & (T5 <= np.nanmean(T5, 0)[None, :] - 3) & (T5 <= np.nanpercentile(T5, 15, axis=0)[None, :])).astype(int).T.tolist(), t500=int(np.floor(np.nanmin(T5))), u85=np.round(U / 3.6).astype(int).T.tolist(), v85=np.round(V / 3.6).astype(int).T.tolist(), towns=towns)   # m/s
    log(key, len(pts), 'punti · pioggia max', round(float(P3.max()), 1), 'mm/3h · celle a rischio', int((lev(risk) > 0).sum()), '· T500 min', int(np.nanmin(T5)))
def dust_maps(out, TP, start, only=None):
    """desert dust near the ground (µg/m³) and aerosol optical depth, 3-hour means, from the CAMS forecast"""
    for name, D in DUST.items():
        if only and name not in only and not (name == 'calima' and 'calima' in only): continue
        x0, x1, y0, y1 = D['box']; st = D['step']
        xs = np.round(np.arange(x0, x1 + 1e-6, st), 2); ys = np.round(np.arange(y0, y1 + 1e-6, st), 2)
        cells = [(float(x), float(y)) for y in ys[::-1] for x in xs]
        keep = [k for k, (x, y) in enumerate(cells) if not D['sub'] or any(a <= x <= b and c <= y <= d for a, b, c, d in D['sub'])]
        res = F.om_points(AQ, [cells[k] for k in keep], {'hourly': 'dust,aerosol_optical_depth', **({k: TP[k] for k in ('start_date', 'end_date')} if 'start_date' in TP else {'forecast_days': 3}), 'timezone': 'Europe/Rome'}, weight=1.0)
        DU = np.full((len(cells), 24), np.nan); AO = np.full((len(cells), 24), np.nan)
        for k, r in zip(keep, res): DU[k] = f3(arr(r, 'dust')); AO[k] = f3(arr(r, 'aerosol_optical_depth'))
        towns = [[n, x, y, int(np.argmin([(px - x) ** 2 + (py - y) ** 2 if not np.isnan(DU[k, 0]) else 1e9 for k, (px, py) in enumerate(cells)]))] for n, x, y in D['towns']]
        iv = lambda a: [None if not np.isfinite(v) else int(round(v)) for v in a]
        out['maps'][name] = dict(box={'x0': float(xs[0]), 'y1': float(ys[-1]), 'nx': len(xs), 'ny': len(ys), 'step': st}, dust=[iv(DU[:, j]) for j in range(24)],
                                 aod=[[None if not np.isfinite(v) else round(float(v), 2) for v in AO[:, j]] for j in range(24)], towns=[[n, x, y, iv(DU[i])] for n, x, y, i in towns])
        log(name, len(keep), 'punti · polvere max', int(np.nanmax(DU)) if np.isfinite(DU).any() else None, 'µg/m³')
def r1(a): return [None if not np.isfinite(v) else round(float(v), 1) for v in a]

def bora_extra(xs, ys, times, bo, D10, U10, V10, W10, Gu, T, PR, RA, SN, CAPE, T85, LAND, sst):
    """What the bora brings with it, cell by cell and step by step, from the same ICON-2I fields as the wind map (grid of STEP degrees).
    All inputs are (points, steps), points row-major from north; winds in km/h except U10, V10 (m/s), T in °C, PR and RA in mm per 3 h, SN in cm per 3 h.
    Returns one dict per step, with only the things present: lists of cell indices.
      ts / ts2  summer thunderstorm set off by the bora: possible / with rain falling. The cold, dense bora air runs under the warm moist air of
                the northern Adriatic and the plain and lifts it along its front (a density current: Pucillo et al. 2019, Meteorol. Appl. 27,
                doi 10.1002/met.1868, for the Friuli plain; Ricchi et al. on 10 July 2019 for continental cold air over the Adriatic). Looked for
                only from May to September, where three things meet: bora air within two cells, 10 m wind convergence, unstable air (CAPE).
                The numbers (convergence 1e-4 1/s, which on this grid is 1.5 m/s less wind across a cell; CAPE 400 J/kg as the highest value
                in the 3 x 3 cells; 1 mm in 3 h) are working values of ours, NOT taken from those papers, and wait for a check on real cases.
      fr        front of the bora air: the 2 m temperature fell 2.5 °C or more in 3 h with wind from ENE of 15 km/h or more (our value).
      rn / sn   dark bora (Jurčec 1981; Grisogono & Belušić 2009, Tellus A 61, 1-16): rain / snow falling where the bora blows.
      ice       freezing spray, [cell, class 1-3]: Overland 1990 (Wea. Forecasting 5, 62-77), PPR = Va (Tf - Ta) / (1 + 0.3 (Tw - Tf)) with the
                mean wind in m/s; light below 22.4, moderate to 53.3, heavy above (his "extreme", above 83, counts as heavy here). Tf = -2.0 °C
                (sea water of the Adriatic, about 38 psu), Tw the sea surface of the northern Adriatic, wind of 9 m/s or more, sea cells and
                the land cells next to them. The method was made for ships in near-freezing seas: on a sea of 8-10 °C it gives mostly "light",
                while the ice on the piers of Trieste comes from spray freezing on cold stone. Read it as "spray can freeze", not as a rate.
      sea       storm gusts over the sea: 90 km/h or more (our value; force 10 starts at 89 km/h of mean wind).
      ase       1 when the same cold air can give snow showers further down the Adriatic (map 'ase'): November-March, moderate bora over the
                sea, and sea at least 13 °C warmer than the air at 850 hPa (the lake-effect rule: Holroyd 1971; Niziol 1987)."""
    ny, nx = len(ys), len(xs); nt = bo.shape[1]; R = lambda a: np.asarray(a, float).reshape(ny, nx, nt)
    def near(m, n=1):   # true where any cell within n cells is true
        m = m.copy()
        for _ in range(n):
            q = m.copy(); q[1:] |= m[:-1]; q[:-1] |= m[1:]; q[:, 1:] |= m[:, :-1]; q[:, :-1] |= m[:, 1:]; q[1:, 1:] |= m[:-1, :-1]; q[:-1, :-1] |= m[1:, 1:]; q[1:, :-1] |= m[:-1, 1:]; q[:-1, 1:] |= m[1:, :-1]; m = q
        return m
    def nmax(a):        # highest value in the 3 x 3 cells
        b = np.full((ny + 2, nx + 2) + a.shape[2:], -np.inf); b[1:-1, 1:-1] = np.where(np.isfinite(a), a, -np.inf)
        return np.max([b[i:i + ny, j:j + nx] for i in range(3) for j in range(3)], 0)
    bo, D10, U, V, W10, Gu, T, PR, RA, SN, CAPE, T85 = (R(a) for a in (bo, D10, U10, V10, W10, Gu, T, PR, RA, SN, CAPE, T85)); land = np.asarray(LAND, float).reshape(ny, nx) > 0.5
    lat = np.asarray(ys, float)[::-1]; dx = (STEP * 111.2e3 * np.cos(np.radians(lat)))[:, None, None]; dy = STEP * 111.2e3
    with np.errstate(all='ignore'):
        conv = -(np.gradient(np.nan_to_num(U), axis=1) / dx - np.gradient(np.nan_to_num(V), axis=0) / dy)      # rows run southwards: d/dy = -d/drow
        blow = bo >= 0.25; air = dirin(D10, 20, 110) & (W10 >= 15)
        dT = np.full_like(T, np.nan); dT[:, :, 1:] = T[:, :, 1:] - T[:, :, :-1]
        front = air & (dT <= -2.5)
        coast = land & near(~land); wet = ~land | coast
        Tf = -2.0; Tw = sst if sst is not None and np.isfinite(sst) else np.nan
        ppr = (W10 / 3.6) * (Tf - T) / (1 + 0.3 * (Tw - Tf)); icy = blow & wet[:, :, None] & (W10 / 3.6 >= 9) & (ppr > 0)
        icl = np.where(ppr >= 53.3, 3, np.where(ppr >= 22.4, 2, 1))
    out = []
    for t in range(nt):
        mo = int(times[t][5:7]) if t < len(times) else 0; d = {}
        idx = lambda m: [int(k) for k in np.flatnonzero(m)]
        if 5 <= mo <= 9:
            pos = near(air[:, :, t], 2) & (conv[:, :, t] >= 1e-4) & (nmax(CAPE[:, :, t:t + 1])[:, :, 0] >= 400)
            on = pos & (PR[:, :, t] >= 1.0)
            if on.any(): d['ts2'] = idx(on)
            if (pos & ~on).any(): d['ts'] = idx(pos & ~on)
        if front[:, :, t].any(): d['fr'] = idx(front[:, :, t])
        sn = blow[:, :, t] & (SN[:, :, t] >= 0.2); rn = blow[:, :, t] & (RA[:, :, t] >= 0.5) & ~sn
        if rn.any(): d['rn'] = idx(rn)
        if sn.any(): d['sn'] = idx(sn)
        if icy[:, :, t].any(): d['ice'] = [[int(k), int(icl[:, :, t].flat[k])] for k in np.flatnonzero(icy[:, :, t])]
        st = ~land & (Gu[:, :, t] >= 90)
        if st.any(): d['sea'] = idx(st)
        if mo in (11, 12, 1, 2, 3) and np.isfinite(Tw):
            cold = (~land & (bo[:, :, t] >= 0.5)); t85 = np.nanmean(np.where(~land, T85[:, :, t], np.nan)) if (~land).any() else np.nan
            if cold.any() and np.isfinite(t85) and Tw - t85 >= 13: d['ase'] = 1
        out.append(d)
    return out

def run(today, start=None, only=None):
    """start: past date for an example case (historical forecasts); only: keep only these maps"""
    FCU = 'https://historical-forecast-api.open-meteo.com/v1/forecast' if start else FC
    TP = ({'start_date': start.isoformat(), 'end_date': (start + dt.timedelta(days=2)).isoformat()} if start else {'forecast_days': 3})
    out = {'updated': dt.datetime.utcnow().strftime('%Y-%m-%dT%H:%MZ'), 'step': STEP, 'maps': {}, 'credits': 'ICON-2I di ItaliaMeteo-ARPAE via Open-Meteo (CC BY 4.0); indici calcolati da Foreclime'}
    # pressure differences across the Alps and the Apennines (ICON seamless)
    P = F.om_points(FCU, [(8.55, 47.38), (9.0, 45.6), (11.25, 43.77), (13.5, 43.6), (4.85, 45.76), (9.11, 39.22), (15.98, 45.81), (13.77, 45.65)], {'hourly': 'pressure_msl', **TP, 'timezone': 'Europe/Rome'}, weight=1.0)
    p = [f3(arr(r, 'pressure_msl')) for r in P]; dP_alps = p[0] - p[1]; dP_app = p[2] - p[3]
    dP_mis = p[4] - p[5]; dP_bora = p[6] - p[7]          # Lyon - Cagliari (mistral), Zagreb - Trieste (bora)
    times = P[0]['hourly']['time'][:72:3]; out['times'] = times
    sst = F.om_points('https://marine-api.open-meteo.com/v1/marine', [(13.8, 43.8), (14.6, 42.8), (15.6, 42.2), (16.6, 41.6), (17.6, 41.0), (13.0, 44.6)], {'hourly': 'sea_surface_temperature', **TP}, weight=1.0)
    SST = float(np.nanmean([np.nanmean(arr(r, 'sea_surface_temperature')) for r in sst])); out['sst_adriatico'] = round(SST, 1)
    failed = []
    for reg in ('sar', 'fvg', 'nw', 'adr', 'emi'):
        if only and not any(m in only for m in ({'nw': ('foehn', 'nwsnow'), 'adr': ('garbino', 'ase'), 'sar': ('maestrale',), 'fvg': ('bora',), 'emi': ('emsnow',)}[reg])): continue
        xs, ys, pts = grid(BOX[reg])
        try: res = F.om_points(FCU, pts, {'models': ICON2I, 'hourly': VR[reg], **TP, 'timezone': 'Europe/Rome'}, weight=wt(VR[reg]))
        except Exception as e: log(reg, 'non disponibile:', str(e)[:160]); failed.append(reg); continue
        G = {k: np.array([f3(arr(r, k), 'max' if k in ('wind_gusts_10m', 'precipitation', 'snowfall') else 'mean') for r in res]) for k in VA.split(',')}   # pts x 24
        # 3-hour totals for precipitation and snowfall
        G['precipitation'] = np.array([np.nansum(arr(r, 'precipitation')[:72].reshape(24, 3), 1) for r in res]); G['snowfall'] = np.array([np.nansum(arr(r, 'snowfall')[:72].reshape(24, 3), 1) for r in res]); G['rain'] = np.array([np.nansum(arr(r, 'rain')[:72].reshape(24, 3), 1) for r in res])
        T, Td, D10, Gu, PR, SN, FL, T85, D85, CC, SH, T5, W85, CAPE, W10, RA = (G[k] for k in VA.split(','))
        # freezing rain: liquid rain on frozen ground air (warm layer above, about 1.500 m, and the air at 2 m at or below 0 °C)
        FZR = ((RA >= 0.2) & (T <= 0.3) & ((T85 > 0) | (FL > 300))).astype(int)
        def uv3(sk, dk):   # 3-hour mean wind as u, v (m/s, towards east / north) from hourly speed and direction: no averaging of angles
            U, V = [], []
            for r in res:
                w, d = arr(r, sk) / 3.6, np.radians(arr(r, dk))
                with np.errstate(all='ignore'): U.append(np.nanmean((-w * np.sin(d))[:72].reshape(24, 3), 1)); V.append(np.nanmean((-w * np.cos(d))[:72].reshape(24, 3), 1))
            return np.array(U), np.array(V)
        U85, V85 = uv3('wind_speed_850hPa', 'wind_direction_850hPa'); U10, V10 = uv3('wind_speed_10m', 'wind_direction_10m')
        EL = np.array([r.get('elevation') if r.get('elevation') is not None else 0 for r in res], float); LAND = (EL > 0.5).astype(float)[:, None]   # Open-Meteo gives 0 m over the sea
        qi = lambda a: np.round(np.nan_to_num(a)).astype(int).T.tolist()
        D85 = np.where(np.isfinite(U85), (np.degrees(np.arctan2(-U85, -V85)) + 360) % 360, D85)   # direction the wind comes from
        D10 = np.where(np.isfinite(U10), (np.degrees(np.arctan2(-U10, -V10)) + 360) % 360, D10)
        RH = rh(T, Td); box = {'x0': float(xs[0]), 'y1': float(ys[-1]), 'nx': len(xs), 'ny': len(ys), 'step': STEP}
        towns = [[n, x, y, int(np.argmin([(px - x) ** 2 + (py - y) ** 2 for px, py in pts]))] for n, x, y in TOWNS[reg]]
        iv = lambda a: [None if not np.isfinite(v) else int(v) for v in a]
        CONV = np.zeros_like(T)
        def tlab(i): SL, GL = snow_levels(FL[i], SH[i], PR[i], CONV[i]); return {'fl': [None if not np.isfinite(v) else int(round(v / 50) * 50) for v in FL[i]], 'sl': iv(SL), 'gl': iv(GL), 'sn': r1(SN[i]), 'pr': r1(PR[i]), 't': r1(T[i])}
        if reg == 'nw':
            # föhn: north-westerly downslope wind on the Italian side, gusts, dry and warm air, pressure higher north of the Alps
            fo = dirin(D10, 290, 40) * (0.35 * cl((Gu - 20) / 45) + 0.35 * cl((55 - RH) / 35) + 0.3 * cl((dP_alps[None, :] - 2) / 6))
            fo = fo * (np.array([y for x, y in pts])[:, None] < 46.55) * LAND
            sw = dirin(D85, 180, 260)    # moist south-westerly flow aloft
            cushion = (T <= 1.5) * dirin(D10, 20, 130)
            out['maps']['foehn'] = dict(box=box, u10=qi(U10), v10=qi(V10), lev=lev(fo).T.tolist(), t=np.round(T, 1).T.tolist(), towns=[[n, x, y] for n, x, y, i in towns])
            out['maps']['nwsnow'] = dict(box=box, snow=np.round(SN, 1).T.tolist(), prec=np.round(np.clip(PR - SN * 0.7, 0, None), 1).T.tolist(), fzr=FZR.T.tolist(), lev=lev(cl(SN / 4) * 0.6 + 0.4 * (cushion * sw * (PR > 0.2))).T.tolist(),
                                         fl=np.round(FL / 50).T.astype(int).tolist(), towns=[[n, x, y, tlab(i)] for n, x, y, i in towns])
        elif reg == 'emi':
            out['maps']['emsnow'] = emi_snow(box, pts, T, T85, D10, D85, PR, SN, RA, FL, LAND, towns, tlab)
        elif reg == 'sar':
            # mistral: north-westerly wind from the Gulf of Lion over the sea and Sardinia/Corsica, driven by high pressure over France
            ma = dirin(D10, 265, 350) * (0.45 * cl((Gu - 30) / 60) + 0.2 * cl((W10 - 20) / 45) + 0.35 * cl((dP_mis[None, :] - 3) / 10))
            out['maps']['maestrale'] = dict(box=box, u10=qi(U10), v10=qi(V10), lev=lev(ma).T.tolist(), g=np.round(np.nan_to_num(Gu)).astype(int).T.tolist(), towns=[[n, x, y] for n, x, y, i in towns])
        elif reg == 'fvg':
            # bora: east-north-easterly fall wind through the Karst gaps, driven by high pressure over the Balkans; clear (anticyclonic, no clouds) or dark (cyclonic, clouds and rain/snow)
            bo = dirin(D10, 20, 110) * (0.45 * cl((Gu - 30) / 70) + 0.2 * cl((W10 - 20) / 50) + 0.35 * cl((dP_bora[None, :] - 1) / 8))
            dark = ((CC >= 60) | (PR >= 0.2)).astype(int)
            out['maps']['bora'] = dict(box=box, u10=qi(U10), v10=qi(V10), lev=lev(bo).T.tolist(), dark=dark.T.tolist(), g=np.round(np.nan_to_num(Gu)).astype(int).T.tolist(), towns=[[n, x, y] for n, x, y, i in towns])
            try:   # what the bora brings: summer thunderstorms on its front, rain and snow of the dark bora, freezing spray, storm gusts at sea, link to the Adriatic snow
                sst_n = float(np.nanmean(arr(sst[-1], 'sea_surface_temperature')))          # northern Adriatic (13.0 E, 44.6 N)
                out['maps']['bora']['ph'] = bora_extra(xs, ys, times, bo, D10, U10, V10, W10, Gu, T, PR, RA, SN, CAPE, T85, LAND, sst_n); out['maps']['bora']['sst_n'] = round(sst_n, 1)
            except Exception as e: log('bora: fenomeni non calcolati:', str(e)[:160])
        else:
            ga = dirin(D10, 200, 280) * (0.35 * cl((Gu - 20) / 45) + 0.35 * cl((60 - RH) / 35) + 0.3 * cl((dP_app[None, :] - 1) / 5))
            ADR = adriatic_side(pts)[:, None]
            ga = ga * LAND * (0.25 + 0.75 * ADR)          # the Adriatic slopes get the full downslope effect, the Tyrrhenian side only a weak signal
            TX = np.array([f3(arr(r, 'temperature_2m'), 'max') for r in res])      # the warm peaks of the garbino come and go within the 3 hours: the maximum, not the mean
            out['maps']['garbino'] = dict(box=box, u10=qi(U10), v10=qi(V10), lev=lev(ga).T.tolist(), t=np.round(TX, 1).T.tolist(), towns=[[n, x, y] for n, x, y in GARB_TOWNS])
            dT = SST - T85; ase = (dT >= 13) * dirin(D85, 330, 120)
            # clouds of the ASE are low and middle convective bands: low and mid cover of ICON-2I, with the showers only as a small boost (total cover with high veils made everything grey)
            CCL = np.array([f3(arr(r, 'cloud_cover_low')) for r in res]); CCM = np.array([f3(arr(r, 'cloud_cover_mid')) for r in res])
            thick = cl(np.fmax(np.nan_to_num(CCL), 0.7 * np.nan_to_num(CCM)) / 100) * 0.75 + cl(PR / 3) * 0.25
            LR = T85 - T5; I = ase_index(SST, T85, T, D85, W85, LR, CAPE)
            conv = (ase * (PR >= 1.5) * ((dT >= 16) | (LR >= 27) | (np.nan_to_num(CAPE) >= 150))).astype(int); CONV[:] = conv
            # 10 m wind convergence (1e-5 1/s): where the flow slows down and piles up near the coast, the bands stop and unload
            ny_, nx_ = len(ys), len(xs); lat = np.array([y for x, y in pts]).reshape(ny_, nx_)
            dx = STEP * 111e3 * np.cos(np.radians(lat)); dy = STEP * 111e3
            u = U10.reshape(ny_, nx_, 24); v = V10.reshape(ny_, nx_, 24)
            dudx = np.gradient(u, axis=1) / dx[:, :, None]; dvdy = -np.gradient(v, axis=0) / dy        # rows go from north to south
            cvg = np.clip(np.nan_to_num(-(dudx + dvdy) * 1e5), 0, 99).reshape(-1, 24)
            q = lambda a: np.round(np.nan_to_num(a)).astype(int).T.tolist()
            # snow from the ASE on land: Adriatic side, only in the 3 hours when ASE is active somewhere over the sea
            act = ((I >= 0.12) & (LAND == 0)).any(0)[None, :]
            asn = np.clip(np.nan_to_num(SN), 0, None) * LAND * (0.35 + 0.65 * ADR) * act * (ADR > 0.2)
            CL3 = [np.round(np.nan_to_num(np.array([f3(arr(r, k)) for r in res]))).astype(int).T.tolist() for k in ('cloud_cover_low', 'cloud_cover_mid', 'cloud_cover_high')]
            out['maps']['ase'] = dict(box=box, cl=CL3, asn=np.round(asn, 1).T.tolist(), u85=q(U85), v85=q(V85), cvg=np.round(cvg).astype(int).T.tolist(), cloud=np.round(thick * 100).T.astype(int).tolist(), conv=conv.T.tolist(), ase=(ase * (PR > 0.1)).astype(int).T.tolist(), asei=np.round(I * 100).T.astype(int).tolist(),
                                      dT=np.round(dT, 1).T.tolist(), towns=[[n, x, y, tlab(i)] for n, x, y, i in towns])
        log(reg, len(pts), 'punti')
    # tornadoes and waterspouts, next 72 hours (ICON seamless, which has convective energy; sea temperature from the marine API)
    if not only or 'tornado' in only:
        try: tornado_map(out, FCU, TP)
        except Exception as e: log('trombe non disponibili:', str(e)[:200])
    if not only or 'dana' in only:
        try: dana_map(out, FCU, TP)
        except Exception as e: log('dana non disponibile:', str(e)[:200])
    if not only or 'cevenol' in only:
        try: dana_map(out, FCU, TP, 'meteofrance_arome_france', 'cevenol', (1.6, 7.4, 42.8, 45.6), 0.1, (110, 200), CEV_TOWNS, 'Europe/Paris')
        except Exception as e: log('cévenol non disponibile:', str(e)[:200])
    for k in ('mistral', 'cierzo', 'santaana', 'chinook', 'pampero', 'meltemi', 'levante', 'zonda', 'scirocco'):
        if not only or k in only:
            try: wind_map(out, FCU, TP, k)
            except Exception as e: log(k, 'non disponibile:', str(e)[:200])
    if not only or 'tornado_us' in only:
        try: tornado_map(out, FCU, TP, 'gfs_seamless', (-104.0, -80.0, 26.0, 46.0), 0.4, 'tornado_us', 'America/Chicago', US_TOR)
        except Exception as e: log('tornado USA non disponibile:', str(e)[:200])
    if not only or 'medicane' in only:
        try: medicane_map(out, FCU, TP)
        except Exception as e: log('medicane non disponibile:', str(e)[:200])
    if not only or 'jpsnow' in only:
        try: jk_snow(out, FCU, TP)
        except Exception as e: log('neve dal mare in Giappone e Corea non disponibile:', str(e)[:200])
    if not only or 'les' in only:
        try: les_map(out, FCU, TP)
        except Exception as e: log('neve da effetto lago non disponibile:', str(e)[:200])
    # northern Italy at high resolution (ICON-2I, about 11 km grid of a 2 km model): Po Valley supercells and tornadoes
    if not only or 'tornado_n' in only:
        try: tornado_map(out, FCU, TP, ICON2I, (6.6, 14.2, 43.8, 46.8), 0.1, 'tornado_n')
        except Exception as e: log('tornado nord non disponibile:', str(e)[:200])
    # Saharan dust (CAMS via Open-Meteo Air Quality): Italy, and Spain with the Canary Islands (calima)
    if not only or any(k in only for k in DUST):
        try: dust_maps(out, TP, start, only)
        except Exception as e: log('polvere non disponibile:', str(e)[:200])
    # hail risk over Italy (ICON seamless, which provides convective energy)
    if not only or 'hail' in only:
        try: hail_map(out, FCU, TP)
        except Exception as e: log('grandine non disponibile:', str(e)[:200])
    return save(out, start)
def save(out, start):
    out['mine'] = list(out['maps'])
    for v in out['maps'].values(): v.setdefault('times', out.get('times'))
    # maps not produced in this run (other job, or a region that failed) are kept from the previous file, with their own time axis
    if not start and os.path.exists(OUT):
        try:
            old = json.load(open(OUT)); keep = {k: v for k, v in old.get('maps', {}).items() if k not in out['maps']}
            for k, v in keep.items():
                if 'times' not in v and old.get('times'): v['times'] = old['times']
            out['maps'] = dict(keep, **out['maps'])
            for k in ('times', 'sst_adriatico'):
                if k not in out and k in old: out[k] = old[k]
        except Exception as e: log('file precedente illeggibile:', e)
    json.dump(out, open(OUT, 'w'), ensure_ascii=False, separators=(',', ':'))
    log('mappe premium scritte:', list(out['maps']), '· mare Adriatico', out.get('sst_adriatico'), '°C')
    return out
APP_N = [(9.2, 44.62), (9.8, 44.55), (10.4, 44.42), (10.9, 44.25), (11.4, 44.15), (11.9, 44.05), (12.4, 43.9), (12.9, 43.75)]   # foot of the northern Apennine slopes (lon, lat)
def emi_snow(box, pts, T, T85, D10, D85, PR, SN, RA, FL, LAND, towns, tlab):
    """Emilia and the northern Apennines, two local snow situations:
    - cold cushion: cold air trapped in the Po valley (2 m at or below about 1.5 °C, light wind from N-E along the valley, often the
      Adriatic bora) under milder air aloft brought by southerly winds: snow or freezing rain on the plain with a high freezing level;
    - Apennine stau: moist N-NE flow at 1.500 m pushed against the northern Apennine slopes, which lift it: heavy snow on the hills."""
    lo_ = np.array([x for x, y in pts]); la_ = np.array([y for x, y in pts]); foot = np.interp(lo_, [p[0] for p in APP_N], [p[1] for p in APP_N])
    plain = (la_ > foot + 0.05)[:, None]; slope = ((la_ <= foot + 0.05) & (la_ >= foot - 0.45))[:, None]
    cushion = (T <= 1.5) * dirin(D10, 20, 140) * plain * ((T85 > T - 2) | dirin(D85, 150, 250))       # cold below, milder or southerly above
    stau = dirin(D85, 330, 80) * slope * (PR > 0.5) * LAND
    FZR = ((RA >= 0.2) & (T <= 0.3) & ((T85 > 0) | (FL > 300))).astype(int)
    lv = lev(cl(SN / 4) * 0.6 + 0.25 * cushion * (PR > 0.2) + 0.15 * stau)
    return dict(box=box, snow=np.round(SN, 1).T.tolist(), prec=np.round(np.clip(PR - SN * 0.7, 0, None), 1).T.tolist(), fzr=FZR.T.tolist(), lev=lv.T.tolist(),
                cu=(cushion > 0).astype(int).T.tolist(), st=(stau > 0).astype(int).T.tolist(), fl=np.round(FL / 50).T.astype(int).tolist(), towns=[[n, x, y, tlab(i)] for n, x, y, i in towns])
def hail_map(out, FCU, TP, model='icon_seamless'):
    import heat; sel = heat.points()                                              # 0.75° over Italy
    res = F.om_points(FCU, sel, {'models': model, 'hourly': VB, **TP, 'timezone': 'Europe/Rome'}, weight=wt(VB))
    G = {k: np.array([f3(arr(r, k), 'max' if k in ('cape', 'precipitation', 'wind_speed_500hPa') else 'mean') for r in res]) for k in VB.split(',')}
    shear = np.abs(G['wind_speed_500hPa'] - G['wind_speed_10m']) / 3.6
    fl_ok = ((G['freezing_level_height'] > 2300) & (G['freezing_level_height'] < 4300)).astype(float)
    hs = fl_ok * (G['precipitation'] > 0.2) * (0.4 * cl(G['cape'] / 2000) + 0.3 * cl(-G['lifted_index'] / 6) + 0.3 * cl((shear - 8) / 17))
    out['maps']['hail'] = dict(pts=[[x, y] for x, y in sel], lev=lev(np.nan_to_num(hs)).T.tolist(), cape=np.round(np.nan_to_num(G['cape'])).T.astype(int).tolist())
GROUPS = {'venti': {'foehn', 'nwsnow', 'garbino', 'ase', 'maestrale', 'emsnow'}, 'extra': {'tornado', 'dust', 'calima', 'hail'}, 'nord': {'tornado_n', 'bora'}, 'spagna': {'dana'}, 'iberia': {'cierzo'}, 'francia': {'cevenol', 'mistral'}, 'na': {'les'}, 'emilia': {'emsnow'}, 'usa': {'santaana', 'chinook'}, 'sudam': {'pampero'}, 'jk': {'jpsnow'}, 'sabbia': {'sabbia'}, 'grecia': {'meltemi'}, 'stretti': {'levante', 'zonda'}, 'usa2': {'tornado_us'}, 'med2': {'medicane', 'scirocco'}}
if __name__ == '__main__':
    import sys
    run(dt.date.today(), only=GROUPS.get(sys.argv[1]) if len(sys.argv) > 1 else None)

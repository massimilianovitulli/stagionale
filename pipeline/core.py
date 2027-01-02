"""Foreclime – core: 5-km grid, climatology, physical downscaling and encoding (no network)."""
import os, json, numpy as np
from scipy import ndimage
from scipy.interpolate import RBFInterpolator
from scipy.stats import norm
HERE = os.path.dirname(os.path.abspath(__file__))
G = np.load(os.path.join(HERE, 'static', 'grid5km.npz'))
LAND, ELEV, BASIN, lat, lon = G['land'], G['elev'].astype(np.float32), G['basin'].astype(np.float32), G['lat'], G['lon']
# fog susceptibility: large basins (Po valley) plus inland valleys lower than the surrounding terrain (Valle del Sacco, Valdarno, Umbria...)
_REL = ndimage.gaussian_filter(ELEV, 4) - ELEV
_INL = np.clip((ndimage.gaussian_filter(LAND.astype(np.float32), 4) - 0.8) / 0.17, 0, 1)   # away from the coast
FOGS = np.clip(np.maximum(BASIN, 0.75 * np.clip(_REL / 140, 0, 1) * (ELEV < 700) * _INL), 0, 1).astype(np.float32) * LAND
LO, LA = np.meshgrid(lon, lat)
NY, NX = LO.shape
DY_M = (lat[0] - lat[1]) * 111.2e3
DX_M = (lon[1] - lon[0]) * 111.2e3 * np.cos(np.radians(LA))
ST = [  # lon, lat, Tjan, elev, Pjan
 (-9.14, 38.72, 11.5, 77, 100), (-3.7, 40.42, 6.3, 667, 35), (2.17, 41.39, 10, 12, 40), (-0.58, 44.84, 6.6, 47, 90), (2.35, 48.86, 5.0, 35, 50),
 (-0.13, 51.5, 5.2, 11, 55), (-6.26, 53.35, 5.3, 70, 70), (-4.49, 48.39, 7.0, 100, 130), (5.32, 60.39, 1.5, 12, 250), (10.75, 59.91, -4.3, 94, 55),
 (18.07, 59.33, -1.6, 44, 40), (24.94, 60.17, -3.9, 51, 50), (24.75, 59.44, -3.5, 34, 50), (24.1, 56.95, -2.9, 26, 45), (12.57, 55.68, 1.4, 5, 45),
 (9.99, 53.55, 1.4, 13, 60), (13.4, 52.52, 0.6, 34, 40), (11.58, 48.14, -0.8, 520, 50), (16.37, 48.21, 0.9, 200, 40), (14.42, 50.09, -0.8, 365, 25),
 (21.0, 52.23, -1.5, 107, 30), (30.52, 50.45, -3.5, 166, 40), (37.62, 55.75, -6.2, 156, 50), (30.3, 59.94, -5.5, 4, 45), (27.56, 53.9, -4.5, 220, 40),
 (19.04, 47.5, 0.5, 130, 35), (26.1, 44.43, -1.0, 91, 40), (23.32, 42.7, -0.4, 550, 35), (20.46, 44.8, 1.2, 132, 45), (15.98, 45.81, 0.9, 157, 55),
 (9.19, 45.46, 2.5, 120, 60), (7.69, 45.07, 2.0, 240, 40), (11.34, 44.49, 2.6, 40, 50), (12.33, 45.44, 3.8, 2, 50), (11.25, 43.77, 6.5, 40, 75),
 (12.5, 41.9, 8.0, 20, 80), (14.27, 40.85, 9.5, 50, 100), (16.87, 41.12, 9.0, 10, 60), (13.36, 38.12, 12.0, 30, 100), (9.11, 39.22, 10.5, 5, 50),
 (23.73, 37.98, 10.0, 100, 55), (22.94, 40.64, 5.6, 20, 40), (28.98, 41.01, 6.2, 40, 105), (32.85, 39.93, 0.3, 938, 40), (5.37, 43.3, 7.5, 10, 50),
 (4.84, 45.76, 3.5, 200, 50), (6.14, 46.2, 1.5, 410, 75), (8.54, 47.37, 0.3, 550, 65), (-21.9, 64.15, 0.0, 50, 90), (18.96, 69.65, -4.0, 10, 100),
 (33.08, 68.97, -10.0, 50, 30), (40.52, 64.54, -12.0, 10, 35), (49.1, 55.8, -10.0, 100, 35), (44.5, 48.7, -6.0, 40, 35), (10.18, 36.8, 11.5, 5, 60),
 (3.06, 36.75, 11.5, 20, 80), (16.44, 43.51, 8.0, 5, 110), (19.26, 42.44, 5.5, 50, 200), (13.77, 45.65, 5.5, 10, 70), (14.5, 46.05, 0.0, 295, 85),
 (11.4, 47.27, -1.5, 575, 45), (11.35, 46.5, 0.5, 260, 25), (-3.8, 43.46, 9.5, 5, 120), (-8.6, 41.15, 9.5, 80, 150), (-4.42, 36.72, 12.5, 10, 80),
 (-5.98, 37.39, 10.7, 10, 65), (-0.38, 39.47, 11.5, 10, 35), (8.93, 44.41, 8.0, 20, 110), (-3.19, 55.95, 4.0, 40, 60), (-1.6, 54.97, 4.0, 50, 55),
 (35.0, 45.0, 1.0, 50, 40), (39.7, 47.2, -4.5, 50, 40), (41.0, 43.0, 5.5, 20, 120), (36.2, 36.2, 7.0, 100, 90), (26.7, 38.4, 8.5, 20, 110)]
ST = np.array(ST, dtype=float)
_xy = np.c_[ST[:, 0] * np.cos(np.radians(50)), ST[:, 1]]
_GXY = np.c_[LO.ravel() * np.cos(np.radians(50)), LA.ravel()]
TSL = RBFInterpolator(_xy, ST[:, 2] + 0.0055 * ST[:, 3], kernel='thin_plate_spline', smoothing=2.0)(_GXY).reshape(NY, NX).astype(np.float32)
PJAN = np.exp(np.clip(RBFInterpolator(_xy, np.log(ST[:, 4]), kernel='thin_plate_spline', smoothing=1.0)(_GXY).reshape(NY, NX), np.log(20), np.log(260))).astype(np.float32)
ELEV_S = ndimage.gaussian_filter(ELEV, 3)
PJAN_OR = PJAN * np.clip(1 + 0.55 * ELEV_S / 1000, 1, 2.3)
HY, HX = np.gradient(ELEV_S)

def clim_offset(day_of_year):
    """Seasonal climatology offset relative to the January mean (°C), by day of year (Dec continues past 365)."""
    d = day_of_year if day_of_year > 200 else day_of_year + 365   # Dec->Mar continuity
    return float(np.interp(d, [305, 335, 350, 365 + 15, 365 + 46, 365 + 59, 365 + 74, 365 + 90, 365 + 105],
                              [7.0, 3.2, 1.6, 0.0, 0.6, 1.6, 3.2, 4.6, 7.0]))

def interp_points(px, py, val):
    """Smooth interpolation of point anomalies (lon, lat) onto the 5-km grid."""
    xy = np.c_[np.asarray(px) * np.cos(np.radians(50)), np.asarray(py)]
    ok = np.isfinite(val)
    f = RBFInterpolator(xy[ok], np.asarray(val)[ok], kernel='thin_plate_spline', smoothing=3.0, neighbors=60)
    # evaluate on a 4x coarser grid then upsample (fast and smooth)
    sub = (slice(None, None, 4), slice(None, None, 4))
    g = f(np.c_[LO[sub].ravel() * np.cos(np.radians(50)), LA[sub].ravel()]).reshape(LO[sub].shape)
    return ndimage.zoom(g, (NY / g.shape[0], NX / g.shape[1]), order=1)[:NY, :NX].astype(np.float32)

def geo_wind(z):
    f = 2 * 7.292e-5 * np.sin(np.radians(LA))
    return -9.81 / f * np.gradient(z, axis=0) / (-DY_M), 9.81 / f * np.gradient(z, axis=1) / DX_M

# usual height of the snow (m) when it rains or snows, on the 15th of each month, at 46, 41.5 and 38 N: median of the soundings with damp air, 1991-2026 (Milan, Udine, Rome, Brindisi, Trapani, Cagliari; tools/studio_neve_quota.py).
# Before, it came from the January means of the valley stations moved to the sea level: the cold air that lies in the plain made the usual height of the Alps 0 m. Outside Italy, where there is no such check, the old way stays, with a soft edge
_QN = np.array([[1075, 950, 1275, 1550, 2075, 2650, 3000, 3150, 2725, 2425, 1875, 1250], [1400, 1250, 1225, 1540, 2100, 2650, 3200, 3300, 2950, 2525, 1925, 1525], [1400, 1300, 1450, 1700, 2200, 2800, 3200, 3400, 3000, 2500, 2100, 1650]], float)
_QW = np.clip(np.minimum(np.minimum(LO - 3.5, 21.5 - LO), np.minimum(LA - 33.5, 50. - LA)) / 2.5, 0, 1)
def snow_level(clim_off, doy=None, dt_=0.):
    old = (TSL + clim_off + dt_ - 0.8) / 0.0055 - 500
    if doy is None: return np.clip(old, 0, 3500)
    x = (doy - 15) / 30.44 % 12; i = int(x); a = _QN[:, i] + (x - i) * (_QN[:, (i + 1) % 12] - _QN[:, i])
    return np.clip(old * (1 - _QW) + (np.interp(LA, [38, 41.5, 46], a[::-1]) + dt_ / 0.0065) * _QW, 0, 3500)

def downscale(t_ls, p_ls, z, days, clim_off, slead, scen='A', doy=None):
    """t_ls: 2 m temperature anomaly (°C), p_ls: precipitation anomaly (%), z: 850 hPa geopotential anomaly (m), all on the 5-km grid."""
    u, v = geo_wind(z)
    zl = ndimage.gaussian_filter(z, 25)
    uj, vj = geo_wind(zl)
    zp = np.maximum(z, 0)
    cold = np.clip(-t_ls - 1.0, 0, 4) / 4              # cold, dry continental regime -> stronger radiative cooling
    alt = 0.035 * zp * np.clip(ELEV, 0, 2500) / 1000
    inv = -0.045 * zp * BASIN - 0.6 * cold * BASIN
    tmax = t_ls + alt + inv
    tmean = t_ls + 0.6 * alt + 0.5 * inv
    belt = 0.03 * zp * np.clip(ELEV, 0, 1500) / 1000
    tmin = 0.8 * t_ls + belt - 0.075 * zp * BASIN + 0.012 * np.clip(p_ls, -40, 60) - (0.9 * BASIN + 0.3) * cold
    up = (u * HX / DX_M + v * (-HY) / DY_M)
    panom = np.clip(p_ls + np.clip(260 * up, -40, 40), -90, 200)
    pmm = PJAN_OR * days / 30.5 * (1 + panom / 100)
    tday = TSL - 0.0055 * ELEV + clim_off + tmean
    snow = pmm * norm.cdf((0.8 - tday) / 3.5)
    tday0 = TSL - 0.0055 * ELEV + clim_off
    sclim = PJAN_OR * days / 30.5 * norm.cdf((0.8 - tday0) / 3.5)
    # fog / inversion days and snow level
    # climatological share of foggy days (about 40% in the Po valley in Dec–Jan), modulated by the pressure anomaly and the rain
    season = np.clip(1 - clim_off / 8.0, 0.15, 1.0)
    fogc = (0.42 * FOGS + 0.05 * LAND * (ELEV < 300)) * season
    fog = np.clip(days * fogc * np.clip(np.exp(z / 30), 0.35, 2.0) * (1 - 0.004 * np.clip(panom, 0, 100)), 0, 0.95 * days) * (ELEV < 1200)
    snowlevel = snow_level(clim_off, doy, ndimage.gaussian_filter(t_ls, 6))      # the anomaly of the air above, not that of the cold air in the valleys
    stag = np.clip(0.55 * (1 / (1 + np.exp(-(z - 5) / 10))) + 0.45 * BASIN - 0.004 * np.clip(panom, 0, 100), 0, 1) * LAND
    return dict(tmax=tmax, tmin=tmin, tmean=tmean, panom=panom, snow=snow, sclim=sclim, z=z, uj=2.5 * uj, vj=2.5 * vj, u=u, v=v,
                fog=fog, snowlevel=snowlevel, stag=stag)

# ---------- encoding ----------
ENC = {'t': (-12, 12, 'lin'), 'n': (-12, 12, 'lin'), 'p': (-100, 200, 'lin'), 's': (0, 300, 'sqrt'), 'z': (-160, 160, 'lin'), 'j': (-40, 40, 'lin'),
       'f': (0, 15, 'lin'), 'q': (0, 3500, 'lin'), 'a': (0, 1, 'lin'), 'c': (-15, 25, 'lin'), 'cp': (0, 400, 'lin')}
KEYS = {'t': 'tmax', 'n': 'tmin', 'p': 'panom', 's': 'snow', 'z': 'z', 'j': 'uj', 'f': 'fog', 'q': 'snowlevel', 'a': 'stag'}
def enc(v, k):
    lo, hi, m = ENC[k]
    x = np.sqrt(np.clip(v, 0, hi)) / np.sqrt(hi) if m == 'sqrt' else (np.clip(v, lo, hi) - lo) / (hi - lo)
    return np.round(np.nan_to_num(x) * 254).astype(np.uint8)
REG = {'it': dict(ext=(6.0, 19.2, 36.3, 47.4), step=1), 'eu': dict(ext=(-25, 45, 33, 72), step=3)}
def crop(a, r):
    x0, x1, y0, y1 = REG[r]['ext']; st = REG[r]['step']
    jx = np.nonzero((lon >= x0) & (lon <= x1))[0]; iy = np.nonzero((lat >= y0) & (lat <= y1))[0]
    a = a[iy[0]:iy[-1] + 1, jx[0]:jx[-1] + 1]
    if st > 1:
        ny, nx = a.shape[0] // st * st, a.shape[1] // st * st
        a = a[:ny, :nx].reshape(ny // st, st, nx // st, st).mean(axis=(1, 3))
    return a
def cell(y, x):
    return int(np.abs(lat - y).argmin()), int(np.abs(lon - x).argmin())

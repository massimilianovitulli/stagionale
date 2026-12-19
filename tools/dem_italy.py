"""One-off: Copernicus DEM GLO-90 (public, AWS) mosaicked and averaged to 0.005° (about 500 m) over the MV Deep domain
(lat 33.7-48.9, lon 3-22). Sea tiles do not exist and stay at 0 m. Output: /tmp/dem/dem_it.npz with z (int16, m), lat, lon (ascending)
and a hillshade (uint8) for the relief under the maps. Uploaded to the release 'static-data' by the workflow."""
import os, io, sys, time, urllib.request, concurrent.futures as cf
import numpy as np
import rasterio
# DEM=eu: Europe and Mediterranean at 0.01° (about 1 km) for the orographic precipitation model
NAME = os.environ.get('DEM', 'it')
LA0, LA1, LO0, LO1, ST = (25.0, 72.0, -35.0, 45.0, 0.01) if NAME == 'eu' else (33.7, 48.9, 3.0, 22.0, 0.005)
NB = int(round(1 / ST))
OUT = '/tmp/dem'; os.makedirs(OUT, exist_ok=True)
LAT = np.round(np.arange(LA0, LA1 + 1e-9, ST), 4); LON = np.round(np.arange(LO0, LO1 + 1e-9, ST), 4)
Z = np.zeros((len(LAT), len(LON)), np.float32)
def tile(la, lo):
    n = f"Copernicus_DSM_COG_30_{'N' if la >= 0 else 'S'}{abs(la):02d}_00_{'E' if lo >= 0 else 'W'}{abs(lo):03d}_00_DEM"
    u = f'https://copernicus-dem-90m.s3.amazonaws.com/{n}/{n}.tif'
    for k in range(4):
        try:
            b = urllib.request.urlopen(u, timeout=120).read(); break
        except urllib.error.HTTPError as e:
            if e.code in (403, 404): return la, lo, None
            time.sleep(5)
        except Exception: time.sleep(5)
    else: return la, lo, None
    with rasterio.MemoryFile(b) as mf, mf.open() as src:
        a = src.read(1).astype(np.float32); a[a < -500] = 0
    f = a.shape[0] // NB; g = a.shape[1] // NB; a = a[:NB * f, :NB * g]
    a = a.reshape(NB, f, NB, g).mean((1, 3))[::-1]          # NB x NB cells, south -> north
    return la, lo, a
jobs = [(la, lo) for la in range(int(np.floor(LA0)), int(np.ceil(LA1))) for lo in range(int(np.floor(LO0)), int(np.ceil(LO1)))]
n = 0
with cf.ThreadPoolExecutor(16) as ex:
    for la, lo, a in ex.map(lambda t: tile(*t), jobs):
        if a is None: continue
        i0 = int(round((la - LA0) / ST)); j0 = int(round((lo - LO0) / ST))
        ii = slice(max(0, i0), min(len(LAT), i0 + NB)); jj = slice(max(0, j0), min(len(LON), j0 + NB))
        Z[ii, jj] = a[ii.start - i0:ii.stop - i0, jj.start - j0:jj.stop - j0]; n += 1
print('tile', n, 'di', len(jobs), 'quota max', int(Z.max()), flush=True)
# hillshade (sun from north-west, 45°), slopes in metres
dy = ST * 111320.0; dx = dy * np.cos(np.radians(LAT))[:, None]
gy, gx = np.gradient(Z); gy /= dy; gx /= dx
slope = np.arctan(np.hypot(gx, gy)); aspect = np.arctan2(-gx, gy)
az, alt = np.radians(315), np.radians(45)
hs = np.sin(alt) * np.cos(slope) + np.cos(alt) * np.sin(slope) * np.cos(az - aspect)
HS = np.clip(hs * 255, 0, 255).astype(np.uint8)
np.savez_compressed(os.path.join(OUT, f'dem_{NAME}.npz'), z=np.round(Z).astype(np.int16), hs=HS, lat=LAT, lon=LON)
print('scritto', os.path.getsize(os.path.join(OUT, f'dem_{NAME}.npz')) // 1024, 'kB')

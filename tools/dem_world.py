"""World relief at 0.05° for the 2 m temperature downscaling outside Europe -> /tmp/dem_world.npz (release static-data).
Source: NOAA NCEI ETOPO 2022, 60 arc-second surface elevation (public domain); 3×3 averaged to 0.05°."""
import urllib.request, numpy as np, os, sys
U = ['https://www.ngdc.noaa.gov/thredds/fileServer/global/ETOPO2022/60s/60s_surface_elev_netcdf/ETOPO_2022_v1_60s_N90W180_surface.nc',
     'https://www.ngdc.noaa.gov/mgg/global/relief/ETOPO2022/data/60s/60s_surface_elev_netcdf/ETOPO_2022_v1_60s_N90W180_surface.nc']
src = '/tmp/etopo.nc'
for u in U:
    try:
        print('scarico', u)
        for k in range(8):   # the NCEI server drops long transfers: resume where it stopped
            if os.system(f"curl -sS -f -L -C - --retry 5 --retry-all-errors -o {src} '{u}'") == 0: break
        else: raise RuntimeError('scaricamento interrotto')
        print('MB', os.path.getsize(src) // 2**20); break
    except Exception as e: print('no', e)
else: sys.exit('ETOPO non scaricato')
import netCDF4
d = netCDF4.Dataset(src); print({k: v.shape for k, v in d.variables.items()})
z = np.asarray(d.variables['z'][:], np.float32); lat = np.asarray(d.variables['lat'][:]); lon = np.asarray(d.variables['lon'][:])
n0, n1 = z.shape[0] // 3 * 3, z.shape[1] // 3 * 3
Z = z[:n0, :n1].reshape(n0 // 3, 3, n1 // 3, 3).mean((1, 3)); la = lat[:n0].reshape(-1, 3).mean(1); lo = lon[:n1].reshape(-1, 3).mean(1)
Z = np.maximum(Z, -1)   # the sea is 'below 1 m': the bathymetry is not needed
np.savez_compressed('/tmp/dem_world.npz', z=np.round(Z).astype(np.int16), lat=la.astype(np.float32), lon=lo.astype(np.float32))
print('griglia', Z.shape, 'lat', la[0], la[-1], 'lon', lo[0], lo[-1], 'MB', os.path.getsize('/tmp/dem_world.npz') // 2**20, 'Everest~', Z[(abs(la - 27.99)).argmin(), (abs(lo - 86.93)).argmin()])

import urllib.request, json, sys
B='https://dataset.api.hub.geosphere.at/v1/grid/forecast/nwp-v1-1h-2500m'
def g(u):
    r=urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent':'Foreclime/1.0 (foreclime.com)'}), timeout=120); return r.read()
m=json.loads(g(B+'/metadata'))
print('KEYS', list(m.keys()))
for k in m:
    if k!='parameters': print(k, str(m[k])[:300])
import time
u=B+'?parameters=rr_acc,snow_acc&bbox=45.6,5.6,49.2,17.3&output_format=netcdf'
try:
    d=g(u); open('/tmp/g.nc','wb').write(d); print('nc bytes', len(d))
    import netCDF4; ds=netCDF4.Dataset('/tmp/g.nc'); print(ds); 
    for v in ds.variables: print(v, ds.variables[v].shape, getattr(ds.variables[v],'units',''))
    t=ds.variables['time']; print(t[:5], t.units)
except Exception as e: print('ERR', repr(e)[:400])
try:
    d=g(B+'?parameters=rr_acc&start=2026-12-22T18:00&end=2026-12-23T00:00&bbox=45.6,5.6,49.2,17.3&output_format=netcdf'); print('range bytes', len(d))
except Exception as e: print('ERR2', repr(e)[:400])

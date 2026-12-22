import urllib.request, json
def g(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent':'Foreclime/1.0'}), timeout=120).read()
for ds in ('nwp-v2-1h-1km','ensemble-v2-1h-1km','ensemble-v1-1h-2500m'):
    B='https://dataset.api.hub.geosphere.at/v1/grid/forecast/'+ds
    try:
        m=json.loads(g(B+'/metadata'))
        print(ds, m.get('last_forecast_reftime'), m.get('forecast_length'), m.get('bbox'), m.get('spatial_resolution'))
        print('  params', [p['name'] for p in m['parameters']][:60])
        rt=m.get('last_forecast_reftime','')[:16]
    except Exception as e: print(ds,'ERR',repr(e)[:200]); continue
    try:
        d=g(B+'?parameters=rr_acc&start='+rt+'&end='+rt+'&bbox=46.0,9.0,48.0,17.0&output_format=netcdf'); open('/tmp/g.nc','wb').write(d)
        import netCDF4; n=netCDF4.Dataset('/tmp/g.nc'); print('  vars', {v:n.variables[v].shape for v in n.variables})
    except Exception as e: print('  ERRdata', repr(e)[:300])

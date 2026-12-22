import urllib.request, json, datetime as dt
def g(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent':'Foreclime/1.0'}), timeout=180).read()
B='https://dataset.api.hub.geosphere.at/v1/grid/forecast/nwp-v2-1h-1km'
m=json.loads(g(B+'/metadata')); rt=dt.datetime.fromisoformat(m['last_forecast_reftime'])
for p in m['parameters']:
    if p['name'] in ('tp','sf','rain','2t','snowlmt'): print('P', p)
s=rt.strftime('%Y-%m-%dT%H:%M'); e=(rt+dt.timedelta(hours=6)).strftime('%Y-%m-%dT%H:%M')
for q in (f'?parameters=tp&parameters=sf&start={s}&end={e}&bbox=45.6,5.6,49.2,17.3&output_format=netcdf', f'?parameters=tp,sf&start={s}&end={e}&bbox=45.6,5.6,49.2,17.3&output_format=netcdf'):
    try:
        d=g(B+q); open('/tmp/g.nc','wb').write(d); print('OK', q[:40], len(d))
        import netCDF4; n=netCDF4.Dataset('/tmp/g.nc'); print('  vars', {v:n.variables[v].shape for v in n.variables}); t=n.variables['time']; print('  time', t[:], t.units)
        import numpy as np
        for v in ('tp','sf'):
            if v in n.variables: a=np.asarray(n.variables[v][:]); print(' ', v, a.shape, float(np.nanmax(a[-1])), getattr(n.variables[v],'units',''))
        print('  lat', n.variables['lat'][:3] if 'lat' in n.variables else list(n.variables)[:5])
        break
    except urllib.error.HTTPError as e: print('ERR', q[:40], e.code, e.read()[:300])

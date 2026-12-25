import json,urllib.request,time
def g(u):
    try: r=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Foreclime/1.0'}),timeout=120).read(); return json.loads(r),len(r)
    except Exception as e: return ('ERR '+str(e)+' '+str(getattr(e,'read',lambda:b'')()[:300])),0
B='https://ensemble-api.open-meteo.com/v1/ensemble?latitude=45.46&longitude=9.19&timezone=GMT&'
for q in ('models=ecmwf_ec46&hourly=temperature_850hPa&forecast_days=26','models=ecmwf_ec46&hourly=temperature_2m,precipitation&forecast_days=26','models=ecmwf_ec46&hourly=temperature_2m,precipitation&forecast_days=26&temporal_resolution=hourly_6','models=ecmwf_ec46&hourly=temperature_2m,precipitation&forecast_days=26&temporal_resolution=native','models=ecmwf_ec46&hourly=temperature_850hPa,temperature_2m,precipitation&forecast_days=26&temporal_resolution=hourly_6','models=ecmwf_ifs025_ensemble&hourly=temperature_850hPa,precipitation&forecast_days=15&temporal_resolution=hourly_6','models=ncep_gefs05&hourly=temperature_850hPa,precipitation&forecast_days=26&temporal_resolution=hourly_6'):
    j,n=g(B+q); print('\n',q,n)
    if isinstance(j,str): print(j); continue
    h=j['hourly']; k=[x for x in h if x!='time']; print(len(k),k[:2],h['time'][:4],len(h['time']),'validi',{x:sum(v is not None for v in h[x]) for x in k if 'member' not in x},j.get('hourly_units',{}).get(k[0]))
    for x in k:
        if 'member' not in x: print(x,h[x][:12])

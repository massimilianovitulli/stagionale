import json, urllib.request
def om(u):
    try:
        with urllib.request.urlopen(u,timeout=90) as r: x=json.load(r)
        for k in ('hourly','daily','six_hourly'):
            if k in x:
                v=x[k]; ks=[q for q in v if q!='time']; nn=[sum(a is not None for a in v[q]) for q in ks[:3]]
                fi=[i for i,a in enumerate(v[ks[1]]) if a is not None]
                print('OK',u[50:170],k,len(ks),'nonnull',nn,'di',len(v['time']), 'primo/ultimo', (v['time'][fi[0]],v['time'][fi[-1]]) if fi else None, [v['time'][i] for i in fi[:5]], [v[ks[1]][i] for i in fi[:5]])
    except Exception as e: print('NO',u[50:170],e)
E='https://ensemble-api.open-meteo.com/v1/ensemble?latitude=41&longitude=17'
S='https://seasonal-api.open-meteo.com/v1/seasonal?latitude=41&longitude=17'
om(E+'&models=ecmwf_ec46&hourly=temperature_850hPa&forecast_days=46')
om(E+'&models=ecmwf_ec46&hourly=temperature_850hPa,temperature_2m&forecast_days=46')
om(S+'&hourly=temperature_850hPa&forecast_days=180')
om(S+'&six_hourly=temperature_850hPa&forecast_days=180')
om(S+'&six_hourly=temperature_2m&forecast_days=90')
om(E+'&models=gfs05&hourly=temperature_850hPa&forecast_days=35')

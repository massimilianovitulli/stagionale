import subprocess, json, collections, urllib.request
def cu(u): return subprocess.run(['curl','-4','-s','-m','150','-A','Foreclime/1.0',u],capture_output=True).stdout
import datetime as dt
t0=(dt.datetime.utcnow()-dt.timedelta(minutes=50)).strftime('%Y-%m-%dT%H:%M:00Z')
d=json.loads(cu(f'https://api.weather.gc.ca/collections/swob-realtime/items?f=json&limit=10000&datetime={t0}/..&properties=stn_nam-value,msc_id-value,air_temp'))
C=collections.Counter(); ex={}
for f in d['features']:
    q=f['properties']; c=f['geometry']['coordinates']; m=str(q.get('msc_id-value')); pre=m.split('_')[0]
    C[(pre, len(c)>2 and c[2] in (0,None))]+=1; ex.setdefault(pre,(q.get('stn_nam-value'),c,q.get('air_temp')))
print('PREFISSI',C.most_common(40)); print('ESEMPI',ex)
def om(u):
    try:
        with urllib.request.urlopen(u,timeout=90) as r: x=json.load(r)
        for k in ('hourly','daily'):
            if k in x: v=x[k]; ks=list(v); print('OK',u[:160],k,len(ks),ks[:4],len(v['time']),v['time'][0],v['time'][-1],[v[ks[1]][i] for i in (0,len(v['time'])//2,-1)])
    except Exception as e: print('NO',u[:160],e, getattr(e,'read',lambda:b'')()[:200])
E='https://ensemble-api.open-meteo.com/v1/ensemble?latitude=41&longitude=17'
S='https://seasonal-api.open-meteo.com/v1/seasonal?latitude=41&longitude=17'
om(E+'&models=ecmwf_ec46&hourly=temperature_850hPa&forecast_days=36')
om(E+'&models=ecmwf_ec46&daily=precipitation_sum&forecast_days=36')
om(E+'&models=ecmwf_ifs025&hourly=temperature_850hPa&forecast_days=15')
om(S+'&hourly=temperature_850hPa&forecast_days=90')
om(S+'&six_hourly=temperature_850hPa&forecast_days=90')
om(S+'&daily=precipitation_sum&forecast_days=90')
om(S+'&daily=temperature_850hPa_mean&forecast_days=90')

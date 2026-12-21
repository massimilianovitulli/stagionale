import subprocess, json, datetime as dt
def g(u):
    r = subprocess.run(['curl','-4','-s','-m','120','-A','Foreclime/1.0',u],capture_output=True); return r.stdout
B='https://api.weather.gc.ca/collections/swob-realtime/items?f=json'
t=(dt.datetime.utcnow()-dt.timedelta(minutes=70)).strftime('%Y-%m-%dT%H:%M:00Z')
x=g(B+'&limit=3&sortby=-date_tm-value&prov-value=ON'); d=json.loads(x)
for f in d['features'][:2]:
    print({k:v for k,v in f['properties'].items() if any(s in k for s in ('wnd','air_temp','stn','date_tm','elev','prov','uom','msc_id','clim','wmo','tc_id'))})
for q in ('&properties=stn_nam-value,date_tm-value,air_temp,avg_wnd_spd_10m_pst10mts,max_wnd_gst_spd_10m_pst10mts','' ):
    u=B+f'&limit=10000&datetime={t}/..'+q; a=dt.datetime.now(); x=g(u)
    try: d=json.loads(x); print('Q',q[:20],len(x)//1024,'kB',len(d.get('features',[])),d.get('numberMatched'),(dt.datetime.now()-a).seconds,'s', list(d['features'][0]['properties'])[:12] if d.get('features') else x[:300])
    except Exception as e: print('ERR',q[:20],e,x[:300])

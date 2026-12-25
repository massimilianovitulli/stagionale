import json,urllib.request,time
def g(u):
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Foreclime/1.0'}),timeout=60).read(); return r
    except Exception as e: return ('ERR '+str(e)+' '+str(getattr(e,'read',lambda:b'')()[:300])).encode()
B='https://ensemble-api.open-meteo.com/v1/ensemble?latitude=69.6489&longitude=18.9551&elevation=10&timezone=auto&daily=temperature_2m_max,temperature_2m_min,precipitation_sum,snowfall_sum&forecast_days=20&models='
for m in ('ecmwf_ifs025_ensemble','ecmwf_ifs025','gfs05_ensemble','gfs05','gfs_seamless','ncep_gefs05','ncep_gefs_seamless','ecmwf_aifs025_ensemble','ecmwf_aifs025','gem_global'):
    r=g(B+m); s=r.decode()
    try: j=json.loads(s); d=j['daily']; k=[x for x in d if x.startswith('temperature_2m_max')]; print(m,len(r),'chiavi',len(k),k[:2],'ultimo giorno',max(i for i,v in enumerate(d[k[-1]]) if v is not None),'elev',j['elevation'], [d[k[0]][i] for i in (0,5)])
    except Exception as e: print(m,s[:250])
r=g(B+'ecmwf_ifs025_ensemble,ncep_gefs05').decode(); print(r[:300]); 
try: print([x for x in json.loads(r)['daily']][:4],[x for x in json.loads(r)['daily']][-2:])
except Exception as e: print(e)
r=g('https://api.open-meteo.com/v1/forecast?latitude=69.6489&longitude=18.9551&elevation=10&timezone=auto&forecast_days=16&daily=temperature_2m_max,temperature_2m_min,precipitation_sum,snowfall_sum&models=best_match,icon_seamless,ecmwf_ifs025,ecmwf_ifs,ecmwf_aifs025_single,gfs_seamless,gem_seamless,ukmo_seamless,meteofrance_seamless,metno_seamless'); j=json.loads(r); print(len(r)); 
for k,v in j.get('daily',{}).items(): 
    if 'max' in k: print(k,sum(x is not None for x in v),v[:3])
print(str(j)[:200] if 'daily' not in j else '')

import sys,re,json,time,urllib.request,datetime as dt; sys.stderr=sys.stdout; sys.path.insert(0,'tools')
import adx_world as w, os; now=dt.datetime.now(dt.timezone.utc); os.makedirs('/tmp/o',exist_ok=True)
for _ in range(3): t=time.time(); w.fronts('/tmp/o',now,now); print('s',time.time()-t)
UA={'User-Agent':'Foreclime/1.0 (+https://foreclime.com)'}
def get(u,t=90):
    try: return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=t).read()
    except Exception as e: print('ERR',u[-90:],repr(e)[:120]); return None
h=(get('https://opendata.dwd.de/weather/weather_reports/synoptic/international/') or b'').decode('latin1'); print(len(h),h[:300],h[-900:])

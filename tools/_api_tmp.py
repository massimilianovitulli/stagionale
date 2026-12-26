import sys,re,json,time,urllib.request,datetime as dt; sys.stderr=sys.stdout; sys.path.insert(0,'tools')
import adx_world as w, os; now=dt.datetime.now(dt.timezone.utc); os.makedirs('/tmp/o',exist_ok=True)
for _ in range(3): t=time.time(); w.fronts('/tmp/o',now,now); print('s',time.time()-t)
UA={'User-Agent':'Foreclime/1.0 (+https://foreclime.com)'}
def get(u,t=90):
    try: return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=t).read()
    except Exception as e: print('ERR',u[-90:],repr(e)[:120]); return None
B='https://opendata.dwd.de/weather/weather_reports/synoptic/international/'
h=(get(B) or b'').decode('latin1'); L=[x for x in re.findall(r'href="(gda01-synop-\d+\.txt)"',h)]; print(len(L),L[:1],L[-1:])
from concurrent.futures import ThreadPoolExecutor
src=open('tools/obs.py').read(); a=src.index('def synop_one'); b=src.index('def gts()'); ns={'re':re}; exec(src[a:b],ns); P=[]
T=[(x or b'').decode('latin1') for x in ThreadPoolExecutor(6).map(lambda n:get(B+n),L)]; print(T[-3][:700])
import collections
for x in T:
    try: ns['synop_parse'](x,P)
    except Exception as e: print(repr(e)[:80]); break
raw=collections.Counter(m[:2] for x in T for m in re.findall(r'(?:^|\n)\s*(\d{5}) [\d/]{5} ',x)); print('blocchi grezzi',{k:v for k,v in raw.items() if k[0]=='5'}); c=collections.defaultdict(set); [c[(p[1],p[2])].add(p[0]) for p in P if p[0][0]=='5']; print({k:len(v) for k,v in sorted(c.items())}, 'tutte',len({p[0] for p in P}))

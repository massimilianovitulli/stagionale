import sys,re,json,time,urllib.request,datetime as dt,collections; sys.stderr=sys.stdout
UA={'User-Agent':'Foreclime/1.0 (+https://foreclime.com)'}
def get(u,t=60,r=None):
    try: return urllib.request.urlopen(urllib.request.Request(u,headers={**UA,**({'Range':r} if r else {})}),timeout=t).read()
    except Exception as e: print('ERR',u[-110:],repr(e)[:110]); return b''
now=dt.datetime.now(dt.timezone.utc)
for d,hh in ((now-dt.timedelta(hours=9),'12'),(now-dt.timedelta(hours=9),'18'),(now-dt.timedelta(hours=9),'06')):
    for res in ('0p1','0p25'):
        for st in ('oper','scda','wave','scwv'):
            u=f'https://data.ecmwf.int/forecasts/{d:%Y%m%d}/{hh}z/ifs/{res}/{st}/'; x=get(u).decode('latin1'); F=sorted(set(re.findall(r'>\s*([\w.-]+\.(?:grib2|index))\s*<',x))); print(hh,res,st,len(F),F[:2],F[-2:],re.findall(r'\d{4}-\d\d-\d\d[ T]\d\d:\d\d',x)[:2])
d=now-dt.timedelta(hours=9)
for res in ('0p1','0p25'):
    for st in ('oper','wave'):
        for h in (0,24):
            i=get(f'https://data.ecmwf.int/forecasts/{d:%Y%m%d}/12z/ifs/{res}/{st}/{d:%Y%m%d}120000-{h}h-{st}-fc.index').decode(); L=[json.loads(l) for l in i.split('\n') if l.strip()]; c=collections.defaultdict(list); [c[(x['param'],x['levtype'])].append((x.get('levelist'),x['_length'])) for x in L]; print(res,st,h,len(L),{f'{a}:{b}':(len(v),round(v[0][1]/1e6,2),[q[0] for q in v][:14]) for (a,b),v in c.items()})
for b in ('ecmwf-forecasts',): x=get(f'https://{b}.s3.eu-central-1.amazonaws.com/?list-type=2&prefix={d:%Y%m%d}/12z/ifs/&delimiter=/').decode(); print(b,re.findall(r'<Prefix>([^<]*)<',x))
print('fine parte 1',flush=True)
import paho.mqtt.client as M
N=collections.Counter(); T={}
def on(c,u,m):
    k=m.topic.split('/')[3]; N[k]+=1
    if k.startswith('cn') and len(T)<3: T[len(T)]=m.payload[:700].decode('utf8','ignore')
c=M.Client(M.CallbackAPIVersion.VERSION2); c.username_pw_set('everyone','everyone'); c.tls_set(); c.on_message=on; c.connect('globalbroker.meteo.fr',8883,60); c.subscribe('cache/a/wis2/+/data/core/weather/surface-based-observations/synop'); c.loop_start()
while dt.datetime.now(dt.timezone.utc).strftime('%H%M') not in ('0030','0031','0032') and time.time()-now.timestamp()<3300: time.sleep(20)
c.loop_stop(); print(dt.datetime.now(dt.timezone.utc),len(N),sum(N.values()),{k:v for k,v in N.items() if k.startswith(('cn','mn','kz','hk'))},T); print(N.most_common(60))

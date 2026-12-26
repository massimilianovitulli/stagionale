import sys,re,json,time,bz2,urllib.request,collections
sys.stderr=sys.stdout; UA={'User-Agent':'Foreclime/1.0 (+https://foreclime.com)'}
def get(u,t=90):
    try: return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=t).read()
    except Exception as e: print('ERR',u[-90:],repr(e)[:120]); return None
B='https://opendata.dwd.de/weather/weather_reports/synoptic/'
print(re.findall(r'href="([^"]+)"',(get(B) or b'').decode())[:20])
L=re.findall(r'href="([^"]+)"[^\n]*?(\d\d-\w{3}-\d{4} \d\d:\d\d)\s+(\d+)',(get(B+'international/') or b'').decode()); print(len(L),L[:4],L[-6:]); 
G=[x for x in L if 'json' in x[0]] or L
for n,d,s in G[-6:]:
    r=get(B+'international/'+n); 
    if not r: continue
    r=bz2.decompress(r) if n.endswith('bz2') else r; print(n,d,len(r),r[:300]); t=r.decode('latin1'); print(' blocchi 50-59:',len(re.findall(r'"blockNumber"[^}]*?"value"\s*:\s*5\d\b',t)))
import subprocess
subprocess.run('pip install -q paho-mqtt',shell=True)
import paho.mqtt.client as M
N=collections.Counter(); T={}
def on(c,u,m): 
    k='/'.join(m.topic.split('/')[3:]); N[k]+=1
    if k not in T: T[k]=m.payload[:900].decode('utf8','ignore')
for host in ('globalbroker.meteo.fr','gb.wis.cma.cn'):
    try:
        c=M.Client(M.CallbackAPIVersion.VERSION2); c.username_pw_set('everyone','everyone'); c.tls_set(); c.on_message=on; c.connect(host,8883,60); c.subscribe('cache/a/wis2/cn-cma/#'); c.subscribe('cache/a/wis2/cn-cma-babj/#'); c.subscribe('cache/a/wis2/+/data/core/weather/surface-based-observations/synop'); c.loop_start(); time.sleep(200); c.loop_stop(); print(host,N.most_common(30))
        for k in list(T): 
            if 'cn-' in k: print(k,T[k])
        break
    except Exception as e: print(host,repr(e)[:200])

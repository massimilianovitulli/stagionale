import subprocess, json, re
def cu(u, n=None): 
    r=subprocess.run(['curl','-4','-s','-L','-m','120','-A','Foreclime/1.0',u],capture_output=True).stdout
    return r
x=cu('https://api.avalanche.ca/forecasts/en/products'); d=json.loads(x)
print('PROD', type(d).__name__, len(d)); p=d[0]; print('KEYS', list(p)); print('P0', json.dumps(p)[:2500])
a=cu('https://api.avalanche.ca/forecasts/en/areas'); 
try: A=json.loads(a); print('AREAS', type(A).__name__, list(A)[:5] if isinstance(A,dict) else len(A), json.dumps(A)[:800], len(a)//1024,'kB')
except Exception as e: print('AREAS ERR', a[:300])
m=cu('https://api.avalanche.ca/forecasts/en/metadata'); print('META', m[:800])
for u in ['https://dd.weather.gc.ca/today/radar/','https://dd.weather.gc.ca/today/radar/CAPPI/','https://dd.weather.gc.ca/today/radar/DPQPE/','https://dd.weather.gc.ca/today/model_hrdps/continental/2.5km/12/024/']:
    t=cu(u).decode('utf8','ignore'); L=re.findall(r'href="([^"?/][^"]*)"',t); print('LIST',u,len(L),L[:12])
t=cu('https://dd.weather.gc.ca/today/radar/CAPPI/').decode('utf8','ignore'); L=re.findall(r'href="([^"?/][^"]*)"',t)
if L:
    s=cu('https://dd.weather.gc.ca/today/radar/CAPPI/'+L[0]).decode('utf8','ignore'); L2=re.findall(r'href="([^"?/][^"]*)"',s); print('SUB',L[0],len(L2),L2[:10])
c=cu('https://geo.weather.gc.ca/geomet?service=WMS&version=1.3.0&request=GetCapabilities&layer=RADAR_1KM_RRAI').decode('utf8','ignore')
print('CAP', re.findall(r'<Dimension[^>]*>[^<]*</Dimension>',c)[:3], re.findall(r'<Style>.*?</Style>',c,re.S)[:1][0][:600] if '<Style>' in c else c[:300])
c=cu('https://geo.weather.gc.ca/geomet?service=WMS&version=1.3.0&request=GetCapabilities&layer=RADAR_1KM_RDBR').decode('utf8','ignore'); print('CAP2', re.findall(r'<Dimension[^>]*>[^<]*</Dimension>',c)[:3])

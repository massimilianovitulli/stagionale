import urllib.request,json,time,csv,io,gzip,re,collections,math
import numpy as np
UA={'User-Agent':'Foreclime/1.0 (github.com/massimilianovitulli/stagionale)'}
def g(u,to=120):
    for k in range(3):
        try: r=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=to); return r.read()
        except Exception as e: print('NO',repr(e)[:150],u[:120]); time.sleep(6)
b=g('https://aviationweather.gov/data/cache/metars.cache.csv.gz'); t=gzip.decompress(b).decode('utf8','replace'); print(len(b),len(t)); L=t.split('\n'); print('\n'.join(L[:9])[:1500]); i=next(i for i,l in enumerate(L) if l.startswith('raw_text')); R=list(csv.DictReader(io.StringIO('\n'.join(L[i:])))); print(len(R),R[0])
now=time.time(); S={}
for r in R:
    try: la,lo,T=float(r['latitude']),float(r['longitude']),float(r['temp_c'])
    except Exception: continue
    a=(now-time.mktime(time.strptime(r['observation_time'][:19],'%Y-%m-%dT%H:%M:%S')))/60
    if 0<=a<75 and r['station_id'] not in S: S[r['station_id']]=dict(la=la,lo=lo,T=T,D=float(r['dewpoint_c'] or 'nan'),e=float(r['elevation_m'] or 0),w=r['wx_string'] or '',a=a,raw=r['raw_text'])
print('stazioni fresche',len(S),'con pioggia',sum(bool(re.search('RA|DZ',s['w'])) for s in S.values())); K=list(S); la=np.array([S[k]['la'] for k in K]); lo=np.array([S[k]['lo'] for k in K])
def dist(i): return 6371*np.sqrt(((la-la[i])*np.pi/180)**2+(((lo-lo[i]+180)%360-180)*np.pi/180*np.cos(la[i]*np.pi/180))**2)
# rain now: how often a neighbour at distance d agrees
wet=np.array([bool(re.search(r'RA|DZ|SN',re.sub(r'\bVC\w+','',S[k]['w']))) for k in K]); B=[0,10,20,30,45,60,80,110,150]; C={z:np.zeros((len(B)-1,4)) for z in('trop','resto')}
for i in range(len(K)):
    d=dist(i); d[i]=1e9; z='trop' if abs(la[i])<23.5 else 'resto'
    for q in range(len(B)-1):
        m=(d>=B[q])&(d<B[q+1]); C[z][q,0 if wet[i] else 2]+=wet[m].sum(); C[z][q,1 if wet[i] else 3]+=m.sum()
for z in C: print(z,'piove dal vicino se piove qui / se qui è asciutto',[(f'{B[q]}-{B[q+1]}',round(100*C[z][q,0]/max(1,C[z][q,1])),round(100*C[z][q,2]/max(1,C[z][q,3]),1),int(C[z][q,1])) for q in range(len(B)-1)])
# temperature: model now at the airports, and how much of the error of one is explained by its neighbours
rng=np.random.default_rng(1); P=[i for i in range(len(K)) if S[K[i]]['e']<3000]; P=sorted(rng.choice(P,min(1500,len(P)),False)); E={}
for a in range(0,len(P),100):
    k=P[a:a+100]; b=g('https://api.open-meteo.com/v1/forecast?latitude='+','.join(f'{la[i]:.3f}' for i in k)+'&longitude='+','.join(f'{lo[i]:.3f}' for i in k)+'&elevation='+','.join(f"{S[K[i]]['e']:.0f}" for i in k)+'&current=temperature_2m,precipitation&timezone=GMT')
    if not b: continue
    for i,j in zip(k,json.loads(b)): E[i]=(S[K[i]]['T']-j['current']['temperature_2m'],j['current']['precipitation'])
    time.sleep(8)
I=np.array(sorted(E)); err=np.array([E[i][0] for i in I]); ok=np.abs(err)<12; I,err=I[ok],err[ok]; print('aeroporti col modello',len(I),'errore medio',err.mean().round(2),'assoluto',np.abs(err).mean().round(2))
for L0 in (20,40,60,100,150):
    for k0 in (.3,.6,1,2):
        e2=[];e1=[];tr=[]
        for n,i in enumerate(I):
            d=dist(i)[I]; d[n]=1e9; w=np.exp(-d/L0); 
            if d.min()>150: continue
            c=(w*err).sum()/(w.sum()+k0); e1.append(abs(err[n])); e2.append(abs(err[n]-c)); tr.append(abs(la[i])<23.5)
        e1,e2,tr=map(np.array,(e1,e2,tr)); print(f'L {L0} k {k0}: {len(e1)} errore {e1.mean():.2f} -> {e2.mean():.2f}   tropici {e1[tr].mean():.2f} -> {e2[tr].mean():.2f} ({tr.sum()})')
for k in ('HTZA','LIBD','LIBG','LIML','LIMC'): print(k,S.get(k))

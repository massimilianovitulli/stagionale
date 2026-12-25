import json,urllib.request,time,numpy as np
W=json.load(open('data/mondo.json')); E=json.load(open('data/citta_eu.json')); I=json.load(open('data/comuni.json')); S=sorted(W,key=lambda c:-c[5])[:60]+sorted(E,key=lambda c:-c[5])[:70]+sorted(I,key=lambda c:-(c[5] or 0))[:30]
R=[]
for k in range(0,len(S),10):
    q=S[k:k+10]; u='https://ensemble-api.open-meteo.com/v1/ensemble?latitude=%s&longitude=%s&elevation=%s&timezone=GMT&daily=temperature_2m_max,temperature_2m_min,precipitation_sum&forecast_days=6&models=ecmwf_ifs025_ensemble,ecmwf_aifs025_ensemble,ncep_gefs05,gem_global'%(','.join(str(c[2]) for c in q),','.join(str(c[3]) for c in q),','.join(str(c[4]) for c in q))
    try: J=json.loads(urllib.request.urlopen(u,timeout=90).read())
    except Exception as e: print(e,getattr(e,'read',lambda:b'')()[:200]); time.sleep(30); continue
    for c,j in zip(q,J):
        d=j['daily']; o=[c[0],c[2]]
        for v in ('temperature_2m_max','temperature_2m_min','precipitation_sum'):
            G=[np.array([d[x] for x in d if x.startswith(v) and x.endswith('_'+m)],float) for m in ('ecmwf_ifs025_ensemble','ecmwf_aifs025_ensemble','ncep_gefs05','gem_global')]
            r=[]
            for i in range(6):
                z=[(a,1/len(g)) for g in G if len(g) for a in g[:,i] if a==a]; z.sort(); w=np.cumsum([b for _,b in z]); w/=w[-1]; val=np.array([a for a,_ in z]); f=lambda p: float(val[np.searchsorted(w,p-1e-9)]); r.append([f(.1),f(.5),f(.9),float(sum(b for a,b in z if a>=1)/sum(b for _,b in z))])
            o.append(r)
        R.append(o)
    time.sleep(3)
json.dump(R,open('/tmp/o/spread.json','w')); A=np.array([[r[2],r[3]] for r in R]); w=(A[...,2]-A[...,0]).mean(1); print(len(R)); 
for i in range(6): print(i,'fascia media max/min',np.round(np.percentile(w[:,i],[50,75,85,90,95]),1))
P=np.array([r[4] for r in R])
for i in range(6): print(i,'pioggia incerta p90>=8 e .25<=prob<=.75',np.mean((P[:,i,2]>=8)&(P[:,i,3]>=.25)&(P[:,i,3]<=.75)).round(3),'p90-p10>=20',np.mean(P[:,i,2]-P[:,i,0]>=20).round(3))

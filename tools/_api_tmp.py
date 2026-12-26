import sys, io, json, time, urllib.request, numpy as np, re, datetime as dt
from PIL import Image
import eccodes
UA={'User-Agent':'Mozilla/5.0 foreclime.com'}
def get(u,rng=None,to=120):
    h=dict(UA)
    if rng: h['Range']='bytes=%d-%d'%rng
    A='https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com/'; O='https://data.ecmwf.int/forecasts/'
    for k in range(8):
        if k: u=u.replace(O,A) if u.startswith(O) else u.replace(A,O)
        try: return urllib.request.urlopen(urllib.request.Request(u,headers=h),timeout=to).read()
        except Exception as e: err=e; time.sleep(1.5*k+.5)
    print('ERR',u,repr(err)); return b''
D='20261226'; B={}
for nm,b in (('ec',f'https://data.ecmwf.int/forecasts/{D}/12z/ifs/0p1/'),('aws',f'https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com/{D}/12z/ifs/0p1/')):
    t=time.time(); raw=get(b+f'oper/{D}120000-24h-oper-fc-sfc.index'); print(nm,len(raw),round(time.time()-t,1))
    if raw: B[nm]=b
def idx(b,s,part,st='oper'): return [json.loads(l) for l in get(f'{b}{st}/{D}120000-{s}h-{st}-fc-{part}.index').decode().splitlines() if l.strip()]
b=B.get('ec') or B['aws']
S=idx(b,24,'sfc'); print('sfc',sorted((r['param'],round(r['_length']/1e6,2)) for r in S)); P=idx(b,24,'pl'); print('pl',sorted((r['param'],r.get('levelist'),round(r['_length']/1e6,2)) for r in P if r.get('levelist') in('250','300','500','850')))
W=idx(b,24,'sfc','wave'); print('wave',[(r['param'],round(r['_length']/1e6,2)) for r in W])
for s in (147,150,240,360): print(s,len(idx(b,s,'sfc')))
def fld(R,param,s,part,st='oper',lev=None):
    r=next((x for x in R if x['param']==param and (lev is None or x.get('levelist')==lev)),None)
    if not r: return None
    t=time.time(); raw=get(f'{b}{st}/{D}120000-{s}h-{st}-fc-{part}.grib2',(r['_offset'],r['_offset']+r['_length']-1)); t1=time.time(); g=eccodes.codes_new_from_message(raw); q=lambda k:eccodes.codes_get(g,k); eccodes.codes_set(g,'missingValue',1e20)
    v=eccodes.codes_get_values(g).reshape(q('Nj'),q('Ni')).astype(np.float32); print(param,q('Ni'),q('Nj'),q('latitudeOfFirstGridPointInDegrees'),q('longitudeOfFirstGridPointInDegrees'),q('units'),q('stepRange'),'dl',round(t1-t,1),'dec',round(time.time()-t1,1),float(np.min(v)),float(np.max(v[v<1e19]))); return v
Sp=idx(b,21,'sfc'); lg=lambda v:np.where(v<.05,0,np.clip(1+253*np.log1p(v)/np.log1p(150),1,254))
def size(n,a):
    a=np.clip(np.round(a),0,255).astype(np.uint8); T=a[0:640,1500:2420]; o=[n]
    for kw in (dict(lossless=True,quality=60,method=4),dict(quality=80,method=4),dict(quality=92,method=4)):
        z=[]
        for A in (a,T): f=io.BytesIO(); Image.fromarray(A).save(f,'WEBP',**kw); z.append(len(f.getvalue())//1000)
        o.append(z)
    f=io.BytesIO(); Image.fromarray(a).save(f,'WEBP',quality=80,method=4); d=np.array(Image.open(f).convert('RGB'))[...,0 if a.ndim==2 else slice(None)].astype(int)-a; o.append(('err q80',round(float(np.abs(d).mean()),2),int(np.abs(d).max()))); print(*o)
tp=(fld(S,'tp',24,'sfc')-fld(Sp,'tp',21,'sfc'))*1000; sf=(fld(S,'sf',24,'sfc')-fld(Sp,'sf',21,'sfc'))*1000; size('r',lg(tp)); r6=np.round(lg(tp)/6)*6; size('r/6',r6)
fr=np.where(tp>.05,np.clip(sf/np.maximum(tp,.01),0,1)*8//1*31,0); size('rgb',np.stack([lg(tp),fr,0*fr],-1))
t=fld(S,'2t',24,'sfc')-273.15; size('t.5',(t+60)*2); u=fld(S,'10u',24,'sfc'); v=fld(S,'10v',24,'sfc'); size('v',np.stack([u*2+128,v*2+128,0*u],-1)); g=fld(S,'10fg',24,'sfc'); size('g',g*3.6); size('g/2',np.round(g*3.6/4)*4)
C=[fld(S,k,24,'sfc') for k in('lcc','mcc','hcc','tcc')]; f=254 if C[0].max()<1.5 else 2.54; Q=lambda c,n:np.round(c*f/254*n)*(254/n)
size('k',np.stack([Q(c,10) for c in C[:3]],-1)); size('q',Q(C[3],20)); size('sd',lg(fld(S,'sd',24,'sfc')*300)); pt=fld(S,'ptype',24,'sfc'); print(np.unique(pt[pt<1e3],return_counts=True)); fld(S,'rsn',24,'sfc'); m=fld(S,'vsw',24,'sol') if 0 else None
print([ (r['param'],r.get('levelist')) for r in S if r['param'] in('vsw','sot')])
for p in('swh','mwd','mwp','pp1d'): x=fld(W,p,24,'sfc','wave')
size('o',np.where(x<1e3,x,0)*10)

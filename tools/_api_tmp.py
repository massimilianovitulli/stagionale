import re,sys,io,os,json,datetime as dt,numpy as np; sys.path.insert(0,'tools'); import adx, adx_world as aw, h5py; from adx import get; from PIL import Image; from scipy import ndimage
UTC=dt.timezone.utc; now=dt.datetime.now(UTC); C='/tmp/c'; os.makedirs(C,exist_ok=True)
def blend(t):
    L=[]
    for h in {t.replace(minute=0),(t-dt.timedelta(minutes=20)).replace(minute=0)}: raw=(get(f'https://noaa-enterprise-rainrate-pds.s3.amazonaws.com/?list-type=2&prefix=BLEND/RainRate-Blend-INST/{h:%Y/%m/%d/%H}/',60) or b'').decode(); L+=re.findall(r'<Key>([^<]*GLB-5[^<]*)</Key>',raw)
    T=lambda k: dt.datetime.strptime(re.search(r'_s(\d{12})',k).group(1),'%Y%m%d%H%M').replace(tzinfo=UTC); k=min(L,key=lambda k:abs((T(k)-t).total_seconds()+300)); f=h5py.File(io.BytesIO(get('https://noaa-enterprise-rainrate-pds.s3.amazonaws.com/'+k,180)),'r'); v=f['RRQPE'][()]; q=f['DQF'][()]; print(k[-60:],np.unique(q,return_counts=True)); return np.where(v<0,np.nan,v*.1).astype(np.float32),q
def ongrid(b):
    m=np.isfinite(b); n=ndimage.uniform_filter(np.nan_to_num(b),3); d=ndimage.uniform_filter(m.astype(np.float32),3); b=np.where(d>.3,n/np.maximum(d,.01),np.nan); i=np.round((70-aw.lat)/.02).astype(int); j=np.clip(np.round((aw.lon+180)/.02).astype(int),0,17999); o=np.full((aw.H,aw.W),np.nan,np.float32); ok=(i>=0)&(i<=6500); o[ok]=b[i[ok]][:,j]; return o
G={}
def at(t):
    a=t.replace(minute=0)
    for h in (a,a+dt.timedelta(hours=1)):
        if h not in G: G[h]=aw.gfs(now,h).astype(np.float32)
    f=t.minute/60; return (1-f)*G[a]+f*G[a+dt.timedelta(hours=1)]
LIVE='https://raw.githubusercontent.com/massimilianovitulli/stagionale/live/'
RG={'na':json.loads(get(LIVE+'na/radar.json')),'japan':json.loads(get(LIVE+'japan/radar.json'))}; BX={'na':(-140+0,None),}
idx=open('index.html').read()
def box(r):
    s=open('tools/radar_dach.py').read(); return None
S={}
base=now-dt.timedelta(minutes=45); base=base.replace(minute=base.minute//30*30,second=0,microsecond=0)
B=json.loads(sys.argv[1]) if len(sys.argv)>1 else {'na':[-140.0,72.0,-52.0,24.0],'japan':[122.0,46.5,149.0,23.0]}
for k in range(4):
    t=base-dt.timedelta(minutes=30*k); aw.slot(t,at,C,False); q=np.load(f'{C}/z{t:%Y%m%d%H%M}.npz'); Z,e=q['z'].astype(np.float32)/14,q['e'].astype(np.float32)/100; M=at(t); A=aw.ongrid(M[0]); T2=aw.ongrid(M[1]); R=aw.rain(A,Z,e,None,T2); bl,dq=blend(t); X=ongrid(bl)
    for r,b in B.items():
        F=[f for f in RG[r]['frames'] if not f.get('fc')]; f=min(F,key=lambda f:abs(f['t']/1000-t.timestamp()))
        if abs(f['t']/1000-t.timestamp())>500: print(r,'nessun radar',t); continue
        v=np.array(Image.open(io.BytesIO(get(LIVE+r+'/radar/v'+f['f']))).convert('L')); rr=np.where(v==255,np.nan,adx.dec(v)); h,w=rr.shape; m=np.isfinite(rr); K=max(1,round((b[2]-b[0])/w and .0625/((b[2]-b[0])/w))); num=ndimage.uniform_filter(np.nan_to_num(rr),K); den=ndimage.uniform_filter(m.astype(np.float32),K)
        i=((b[1]-aw.lat)/(b[1]-b[3])*h-.5); j=((aw.lon-b[0])/(b[2]-b[0])*w-.5); ii,jj=np.where((i>=0)&(i<h-1))[0],np.where((j>=0)&(j<w-1))[0]; g=np.ix_(ii,jj); I,Jx=np.round(i[ii]).astype(int),np.round(j[jj]).astype(int); tr=np.where(den>.9,num/np.maximum(den,.01),np.nan)[np.ix_(I,Jx)]
        t2=T2[g]; ok=np.isfinite(tr)&np.isfinite(X[g]); 
        for zn,zm in (('caldo T2>8',t2>8),('fresco 1.5-8',(t2>1.5)&(t2<=8)),('neve <1.5',t2<=1.5)):
            o=ok&zm; 
            if o.sum()<3000: continue
            y=tr[o]; ly=np.log1p(y); x=X[g][o]; a_=A[g][o]; r_=R[g][o]
            for n,p in {'modello GFS':a_,'oggi':r_,'BLEND':x,'.5 B+.5 oggi':.5*x+.5*r_,'.7 B+.3 oggi':.7*x+.3*r_,'max(B,.6 oggi)':np.maximum(x,.6*r_),'B dove nube, tagliato':np.minimum(x,1.2+4*a_+8*0)*.6+.4*r_}.items():
                lp=np.log1p(p); c=np.corrcoef(lp,ly)[0,1]; q1=p>.3; q2=y>.3; S.setdefault((r,zn,n),[]).append((c,(q1&q2).sum()/max(1,(q1|q2).sum()),p.mean()/max(y.mean(),1e-3),np.sqrt(((lp-ly)**2).mean())))
for k,v in S.items(): print(*k,'corr %.3f  IoU %.3f  quantità %.2f  errore %.3f'%tuple(np.mean(v,0)),len(v))

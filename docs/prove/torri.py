import subprocess,sys,time,re,io,csv,datetime as dt,urllib.request,threading,os
subprocess.run([sys.executable,'-m','pip','install','-q','scikit-learn'])
sys.path.insert(0,'tools'); import numpy as np,h5py,eccodes,pyproj,adx; from PIL import Image; from scipy import ndimage
UA={'User-Agent':'Foreclime/1.0 (github.com/massimilianovitulli/stagionale)'}
def g(u,to=150,h={}):
    for k in range(3):
        try: return urllib.request.urlopen(urllib.request.Request(u,headers={**UA,**h}),timeout=to).read()
        except Exception as e: err=repr(e)[:120]; time.sleep(4)
    print('NO',err,u[:120],flush=True)
BB='https://noaa-enterprise-rainrate-pds.s3.amazonaws.com/'; GG='https://noaa-gfs-bdp-pds.s3.amazonaws.com/'; GO='https://noaa-goes19.s3.amazonaws.com/'
keys=lambda b,p:re.findall(r'<Key>([^<]+)</Key>',(g(b+f'?list-type=2&prefix={p}') or b'').decode())
def gfs(run,h,wants):
    p=f'gfs.{run:%Y%m%d}/{run:%H}/atmos/gfs.t{run:%H}z.pgrb2.0p25.f{h:03d}'; I=(g(GG+p+'.idx') or b'').decode().split('\n'); o=[]
    for want in wants:
        for i,l in enumerate(I):
            if want in l and 'ave' not in l:
                a=int(l.split(':')[1]); b=int(I[i+1].split(':')[1])-1 if i+1<len(I) and I[i+1] else ''; raw=g(GG+p,h={'Range':f'bytes={a}-{b}'}); q=eccodes.codes_new_from_message(raw); o.append(eccodes.codes_get_values(q).reshape(721,1440)); eccodes.codes_release(q); break
        else: return None
    return o
P19=pyproj.Proj(proj='geos',h=35786023.0,lon_0=-75.0,sweep='x',ellps='GRS80')
def goes(t):
    T=lambda q:dt.datetime.strptime(re.search(r'_s(\d{11})',q).group(1),'%Y%j%H%M'); K=[]
    for x in {t.replace(minute=0),(t-dt.timedelta(minutes=9)).replace(minute=0)}: K+=keys(GO,f'ABI-L2-ACHA2KMF/{x:%Y/%j/%H}/') or keys(GO,f'ABI-L2-ACHAF/{x:%Y/%j/%H}/')
    K=[k for k in K if abs((T(k)-t).total_seconds())<=600]
    if not K: return None
    f=h5py.File(io.BytesIO(g(GO+min(K,key=lambda q:abs((T(q)-t).total_seconds())))),'r'); v=f['HT']; a=v[()]; z=a*float(np.ravel(v.attrs.get('scale_factor',1))[0])+float(np.ravel(v.attrs.get('add_offset',0))[0]); z=np.where(a==np.ravel(v.attrs['_FillValue'])[0],0,z/1000).astype(np.float32); ax=lambda n:f[n][()].astype(float)*float(np.ravel(f[n].attrs['scale_factor'])[0])+float(np.ravel(f[n].attrs['add_offset'])[0]); x,y=ax('x'),ax('y')
    def at(la,lo): u,w=P19(lo,la); return (w/35786023.0-y[0])/(y[-1]-y[0])*(len(y)-1),(u/35786023.0-x[0])/(x[-1]-x[0])*(len(x)-1)
    return z,at,abs(x[1]-x[0])*35786.0
def meteosat(t):
    # Africa and the Indian Ocean, blocks of about 0.09 degrees
    t=t.replace(minute=t.minute//15*15); lo0,lo1,la0,la1=5,75,-25,25; m=lambda a:float(adx.merc(a))*adx.R_E; Wd=780; Hd=round(Wd*(m(la1)-m(la0))/((lo1-lo0)*adx.R_E))
    raw=g(adx.EV+'GetMap&crs=EPSG:3857&styles=&transparent=true&format=image/png&tiled=false&layers=msg_iodc:cth&time=%s&width=%d&height=%d&bbox=%.1f,%.1f,%.1f,%.1f'%(t.strftime('%Y-%m-%dT%H:%M:00.000Z'),Wd,Hd,lo0*adx.R_E,m(la0),lo1*adx.R_E,m(la1)),200)
    if not raw or raw[:4]!=b'\x89PNG': return None
    z=adx.cth_km(np.array(Image.open(io.BytesIO(raw)).convert('RGBA'))); 
    if (z>0).mean()<.02: return None
    return z,(lambda la,lo:((m(la1)-m(la))/(m(la1)-m(la0))*Hd-.5,(lo-lo0)/(lo1-lo0)*Wd-.5)),(lo1-lo0)*111.2/Wd
def feat(Z,Z0,la,lo):
    z,at,km=Z; i,j=at(la,lo); i,j=int(round(i)),int(round(j)); r=int(round(110/km))
    if not(r<=i<z.shape[0]-r and r<=j<z.shape[1]-r): return None
    b=z[i-r:i+r+1,j-r:j+r+1]; s=lambda q,k:q[r-k:r+k+1,r-k:r+k+1]; k1=max(1,round(9/km)); k2=max(2,round(25/km)); n=s(b,k1); L=s(b,k2); o=[b[r,r],n.max(),n.mean(),L.mean(),L.max(),b.mean(),n.max()-np.median(L),n.max()-b.mean(),(L>6).mean(),(b>6).mean(),(b>10).mean(),L.std()]
    if Z0 is None: return o+[np.nan]*3
    b0=Z0[0][i-r:i+r+1,j-r:j+r+1]; return o+[n.max()-s(b0,k1).max(),n.mean()-s(b0,k1).mean(),L.mean()-s(b0,k2).mean()]
X=[];T0=time.time(); t0=dt.datetime.now(dt.timezone.utc).replace(minute=0,second=0,microsecond=0,tzinfo=None)-dt.timedelta(hours=3); lock=threading.Lock()
def job(n):
    if time.time()-T0>2500: return
    t=t0-dt.timedelta(hours=5*n)
    K=[k for k in keys(BB,f'BLEND/RainRate-Blend-INST/{t:%Y/%m/%d/%H}/') if 'GLB-5' in k and abs((dt.datetime.strptime(re.search(r'_s(\d{12})',k).group(1),'%Y%m%d%H%M')-t).total_seconds())<=300]; a,b=t-dt.timedelta(minutes=8),t+dt.timedelta(minutes=12)
    raw=K and g(BB+K[0]); run=t-dt.timedelta(hours=5); run=run.replace(hour=run.hour//6*6); h=int((t-run).total_seconds()//3600)
    with lock: m=raw and g(f'https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?data=wxcodes&data=metar&year1={a:%Y&month1=%-m&day1=%-d&hour1=%-H&minute1=%-M}&year2={b:%Y&month2=%-m&day2=%-d&hour2=%-H&minute2=%-M}&tz=Etc/UTC&format=onlycomma&latlon=yes&missing=M&trace=T&report_type=3&report_type=4',180)
    M=m and gfs(run,h,[':PRATE:surface:',':CAPE:surface:',':RH:700 mb:'])
    if not M: print('salto',t,flush=True); return
    v=h5py.File(io.BytesIO(raw),'r')['RRQPE'][()]; ok=v>=0; r=np.where(ok,v*.1,0).astype(np.float32); S={}
    for q in csv.DictReader(io.StringIO(m.decode('utf8','replace'))):
        try: S[q['station']]=(float(q['lat']),float(q['lon']),q['wxcodes'],q.get('metar') or '')
        except Exception: pass
    c=[0,0]
    Zs=[]
    for reg,fn in ((0,goes),(1,meteosat)):
        try: z1=fn(t); z0=fn(t-dt.timedelta(minutes=30)) if z1 else None
        except Exception as e: print(reg,repr(e)[:160],flush=True); z1=z0=None
        Zs.append((z1,z0))
    for la,lo,w,me in S.values():
        if abs(la)>=23.5 or (' AUTO' in me and w in('M','')): continue
        reg=0 if -120<lo<-32 else 1 if 7<lo<73 else None
        if reg is None or Zs[reg][0] is None: continue
        i,j=int(round((70-la)/.02)),int(round((lo+180)/.02)); L=r[i-50:i+51,j-50:j+51]
        if L.shape!=(101,101) or not ok[i,j]: continue
        F=feat(*Zs[reg],la,lo)
        if F is None: continue
        f=lambda k:L[50-k:51+k,50-k:51+k]; y=any(re.search('RA|DZ|SN|UP',x) and not x.startswith(('VC','RE')) for x in w.split()); cb=bool(re.search(r'\d(CB|TCU)',me)); s=lambda A:ndimage.map_coordinates(A,[[(90-la)*4],[(lo%360)*4]],order=1,mode='nearest')[0]
        with lock: X.append([y,reg,n,cb,f(4).mean(),f(9).mean(),f(9).max(),f(20).mean(),f(50).mean(),*F,s(M[0])*3600,s(M[1]),s(M[2]),(t.hour+lo/15)%24]); c[reg]+=1
    print(t,c,round(time.time()-T0),flush=True)
import concurrent.futures as cf
list(cf.ThreadPoolExecutor(3).map(job,range(46)))
X=np.array(X,float); np.save('/tmp/o/torri.npy',X); print(X.shape)
N=['s9','s19','s19max','s40','s100','z','z9max','z9','z25','z25max','z110','spicca25','spicca110','alte25','alte110','altiss110','rugos','cresce_max','cresce9','cresce25','gfs','cape','rh700','ora']
from sklearn.ensemble import HistGradientBoostingClassifier as HG; from sklearn.model_selection import GroupKFold
def sc(f,Y): h=(f&Y).sum(); return h/max(1,(f|Y).sum()),100*f.mean(),100*h/max(1,f.sum()),100*h/max(1,Y.sum())
pr=lambda n,q:print('%-46s CSI %.3f prevista %.1f%% vere %.0f%% prese %.0f%%'%(n,*q))
for reg,nm in ((0,'AMERICHE (GOES, 2 km, 10 min)'),(1,'AFRICA E OCEANO INDIANO (Meteosat, 9 km)')):
    D=X[X[:,1]==reg]
    if len(D)<300: print(nm,len(D)); continue
    Y=D[:,0]>0; G=D[:,2]//5; Q={k:D[:,5+i-1] for i,k in enumerate(N)}; dry=Q['s9']<.05; cb=D[:,3]>0
    print(f'\n== {nm}: {len(D)}, pioggia {100*Y.mean():.1f}% ({Y.sum()}), persi dal satellite {int((Y&dry).sum())}; CB o TCU nel bollettino {100*cb.mean():.1f}%, con CB piove {100*Y[cb].mean():.0f}%'); base=~dry; pr('satellite',sc(base,Y))
    d,yd=dry,Y[dry]; print('dove il satellite è asciutto piove',round(100*yd.mean(),1),'%')
    for k in ('z','z9max','spicca25','spicca110','cresce_max','cresce9','cresce25','s40','s100','cape','gfs','alte110','rugos'):
        v=Q[k][d]; u=np.unique(np.nanquantile(v,[0,.5,.75,.9,.95,.98])); print('  %-11s'%k,[(round(float(a),2),int(((v>=a)&(v<b)).sum()),round(100*yd[(v>=a)&(v<b)].mean(),1)) for a,b in zip(u,list(u[1:])+[1e9]) if ((v>=a)&(v<b)).any()])
    for k in ('z9max','spicca25','spicca110','cresce_max','s40'):
        for th in {'z9max':(8,10,12,14),'spicca25':(1,2,3,5),'spicca110':(2,4,6,8),'cresce_max':(1,2,4),'s40':(.05,.2,.5)}[k]: pr(f'satellite o {k}>={th}',sc(base|(Q[k]>=th),Y))
    for a in (6,8,10):
        for b_ in (1,2,3):
            for c_ in (.5,1.5): pr(f'sat o (cima>={a}, spicca25>={b_}, cresce>={c_})',sc(base|((Q['z9max']>=a)&(Q['spicca25']>=b_)&(np.nan_to_num(Q['cresce_max'])>=c_)),Y))
    F=D[:,4:]; sets={'solo pioggia sat':range(0,5),'pioggia sat + modello':[*range(0,5),20,21,22,23],'pioggia sat + nubi':range(0,20),'tutto':range(0,24),'solo nubi':range(5,20)}
    for s,ix in sets.items():
        p=np.zeros(len(D))
        for tr,te in GroupKFold(5).split(F,Y,G): p[te]=HG(max_depth=4,max_iter=120,learning_rate=.05,min_samples_leaf=40,l2_regularization=5).fit(F[tr][:,list(ix)],Y[tr]).predict_proba(F[te][:,list(ix)])[:,1]
        b_=max((sc(p>=q,Y)+(q,) for q in np.arange(.05,.6,.025)),key=lambda r:r[0]); pr(f'imparato, {s} (p>={b_[4]:.2f})',b_[:4])
        q=np.sort(p)[::-1][int(base.sum())-1]; pr('   a pari area del satellite',sc(p>=q,Y))
        if s=='tutto': print('   probabilità data -> vera',[(round(a,2),int(m.sum()),round(100*Y[m].mean())) for a,b in zip((0,.05,.1,.2,.3,.4,.5,.7),(.05,.1,.2,.3,.4,.5,.7,1.01)) for m in [(p>=a)&(p<b)] if m.any()])

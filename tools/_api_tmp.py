import urllib.request,re,io,csv,time,datetime as dt,collections,numpy as np,subprocess,sys
try: import h5py,eccodes
except Exception: subprocess.run([sys.executable,'-m','pip','install','-q','h5py','eccodes']); import h5py,eccodes
from scipy import ndimage
UA={'User-Agent':'Foreclime/1.0 (github.com/massimilianovitulli/stagionale)'}
def g(u,to=120,h={}):
    for k in range(3):
        try: return urllib.request.urlopen(urllib.request.Request(u,headers={**UA,**h}),timeout=to).read()
        except Exception as e: err=repr(e)[:120]; time.sleep(4)
    print('NO',err,u[:110],flush=True)
BB='https://noaa-enterprise-rainrate-pds.s3.amazonaws.com/'; GG='https://noaa-gfs-bdp-pds.s3.amazonaws.com/'
def field(run,h,want):
    p=f'gfs.{run:%Y%m%d}/{run:%H}/atmos/gfs.t{run:%H}z.pgrb2.0p25.f{h:03d}'; I=(g(GG+p+'.idx') or b'').decode().split('\n')
    for i,l in enumerate(I):
        if want in l and 'ave' not in l:
            a=int(l.split(':')[1]); b=int(I[i+1].split(':')[1])-1 if i+1<len(I) and I[i+1] else ''; raw=g(GG+p,h={'Range':f'bytes={a}-{b}'})
            if raw: q=eccodes.codes_new_from_message(raw); v=eccodes.codes_get_values(q).reshape(721,1440); eccodes.codes_release(q); return v
T0=time.time(); X=[]; t0=dt.datetime.now(dt.timezone.utc).replace(minute=0,second=0,microsecond=0,tzinfo=None)-dt.timedelta(hours=3)
for n in range(48):
    if time.time()-T0>1500: break
    t=t0-dt.timedelta(hours=5*n)
    K=re.findall(r'<Key>([^<]+GLB-5[^<]+)</Key>',(g(BB+f'?list-type=2&prefix=BLEND/RainRate-Blend-INST/{t:%Y/%m/%d/%H}/') or b'').decode()); K=[k for k in K if abs((dt.datetime.strptime(re.search(r'_s(\d{12})',k).group(1),'%Y%m%d%H%M')-t).total_seconds())<=300]
    a,b=t-dt.timedelta(minutes=8),t+dt.timedelta(minutes=12)
    raw=K and g(BB+K[0]); run=t-dt.timedelta(hours=5); run=run.replace(hour=run.hour//6*6); h=int((t-run).total_seconds()//3600)
    m=raw and g(f'https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?data=wxcodes&data=metar&year1={a:%Y&month1=%-m&day1=%-d&hour1=%-H&minute1=%-M}&year2={b:%Y&month2=%-m&day2=%-d&hour2=%-H&minute2=%-M}&tz=Etc/UTC&format=onlycomma&latlon=yes&missing=M&trace=T&report_type=3&report_type=4',180)
    A=m and field(run,h,':PRATE:surface:'); T2=m and field(run,h,':TMP:2 m above')
    if A is None or T2 is None or not m: print('salto',t); continue
    v=h5py.File(io.BytesIO(raw),'r')['RRQPE'][()]; ok=(v>=0); r=np.where(ok,v*.1,0).astype(np.float32); S={}
    for q in csv.DictReader(io.StringIO(m.decode('utf8','replace'))):
        try: S[q['station']]=(float(q['lat']),float(q['lon']),q['wxcodes'],q.get('metar') or '')
        except Exception: pass
    c=0
    for la,lo,w,me in S.values():
        if not -58<la<68 or (' AUTO' in me and w in('M','')): continue
        i,j=int(round((70-la)/.02)),int(round((lo+180)/.02)); L=r[max(0,i-9):i+10,max(0,j-9):j+10]
        if L.shape!=(19,19) or not ok[i,j]: continue
        y=any(re.search('RA|DZ|SN|PL|UP',x) and not x.startswith(('VC','RE')) for x in w.split()); f=lambda k:L[9-k:10+k,9-k:10+k]
        tt=ndimage.map_coordinates(T2-273.15,[[(90-la)*4],[(lo%360)*4]],order=1,mode='nearest')[0]; aa=ndimage.map_coordinates(A*3600,[[(90-la)*4],[(lo%360)*4]],order=1,mode='nearest')[0]
        X.append((abs(la),tt,aa,L[9,9],f(1).mean(),f(2).mean(),f(4).mean(),f(9).mean(),f(2).max(),f(4).max(),y)); c+=1
    print(t,len(S),c,round(time.time()-T0),flush=True)
X=np.array(X,float); np.save('/tmp/o/x.npy',X); N=['lat','t2','gfs','p','3','5','9','19','max5','max9']
def one(M,name):
    Y=X[M,-1]>0; Q=X[M]; n=Y.sum(); print(f'\n== {name}: letture {len(Y)}, pioggia vista {100*Y.mean():.1f}%'); R=[]
    def s(f,nm): h=(f&Y).sum(); R.append((h/max(1,(f|Y).sum()),nm,100*f.mean(),100*h/max(1,f.sum()),100*h/max(1,n)))
    gA=Q[:,2]; P={k:Q[:,i] for i,k in enumerate(N)}
    s(((.12*gA+.7*P['3'])>=.05),'ADESSO in app (circa)')
    for k in ('3','5','9','19'):
        for th in (.05,.1,.2,.3,.5,1): s(P[k]>=th,f'sat{k}>={th}')
    for th in (.1,.3,.5,1): s(gA>=th,f'gfs>={th}')
    for k in ('3','5','9','19'):
        for th in (.05,.1,.2,.4):
            for g_ in (.02,.1,.3): s((P[k]>=th)&(gA>=g_),f'sat{k}>={th} e gfs>={g_}')
            for g_ in (.5,1,2): s((P[k]>=th)|(gA>=g_),f'sat{k}>={th} o gfs>={g_}')
    for a in (.1,.2,.3,.5,.7):
        for th in (.1,.2,.3,.5): s(((1-a)*P['5']+a*gA)>=th,f'media {1-a:.1f} sat5 + {a} gfs >={th}')
        for th in (.1,.2,.3,.5): s((P['5']**(1-a)*gA**a)>=th,f'prodotto sat5^{1-a:.1f} gfs^{a} >={th}')
    A0=R[0]; print('%-34s CSI %.3f prevista %.1f%% vere %.0f%% prese %.0f%%'%(A0[1],A0[0],*A0[2:]))
    for r in sorted(R,reverse=True)[:14]: print('%-34s CSI %.3f prevista %.1f%% vere %.0f%% prese %.0f%%'%(r[1],r[0],*r[2:]))
    print('-- semplici'); [print('%-34s CSI %.3f prevista %.1f%% vere %.0f%% prese %.0f%%'%(r[1],r[0],*r[2:])) for r in R if re.match(r'(sat\d+>=[.\d]+|gfs>=[.\d]+)$',r[1]) and r[1] in ('sat3>=0.05','sat3>=0.1','sat5>=0.1','sat5>=0.3','sat9>=0.1','sat19>=0.1','gfs>=0.1','gfs>=0.5')]
one(X[:,0]<23.5,'TROPICI'); one((X[:,0]<12),'EQUATORE'); one((X[:,0]>=23.5)&(X[:,0]<35)&(X[:,1]>5),'SUBTROPICI'); one((X[:,0]>=35)&(X[:,1]>8),'MEDIE LATITUDINI MITI >8'); one((X[:,0]>=35)&(X[:,1]>1.5)&(X[:,1]<=8),'MEDIE LATITUDINI 1.5-8')

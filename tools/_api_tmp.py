import urllib.request,urllib.parse,json,time,csv,io,collections,datetime as dt,re
import numpy as np
UA={'User-Agent':'Foreclime/1.0 (github.com/massimilianovitulli/stagionale)'}
def g(u,to=180):
    for k in range(3):
        try: return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=to).read()
        except Exception as e: print('NO',repr(e)[:150],u[:120]); time.sleep(8)
TR='HTZA HTDA HTKJ HKMO HKJK HUEN HRYR FZAA DNMM DGAA DIAP GOBD FMMI FMNN FMEE FIMP FSIA VRMM VCBI VTBS VTSP WSSS WMKK WIII WADD RPLL RPVM VVTS VDPP VYYY MMUN MUHA MDPC MKJP TNCA TBPB TTPP SBSV SBRF SBFZ SBGL SKBO SKCG MROC MPTO MHLM NFFN NTAA PGUM NWWW'.split()
EU='LIML LIRF LIPZ LICJ LIBD LEMD LEBL LPPT LFPG LFLL EGLL EIDW EHAM EDDF EDDM LSZH LOWW EPWA LKPR LHBP LROP LGAV ENGM ESSA EFHK'.split()
A,B='2026-11-01','2026-12-25'; O=collections.defaultdict(dict); P={}
for S in (TR[:25],TR[25:],EU):
    u='https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?'+'&'.join('station='+s for s in S)+'&data=wxcodes&year1=2026&month1=11&day1=1&year2=2026&month2=12&day2=26&tz=Etc/UTC&format=onlycomma&latlon=yes&missing=M&trace=T&report_type=3&report_type=4'
    b=g(u); n=0
    for r in csv.DictReader(io.StringIO((b or b'').decode())):
        try: t=dt.datetime.strptime(r['valid'],'%Y-%m-%d %H:%M')
        except Exception: continue
        P[r['station']]=(float(r['lat']),float(r['lon'])); h=t.replace(minute=0)+(dt.timedelta(hours=1) if t.minute else dt.timedelta(0)); w=r['wxcodes']; q=[x for x in w.split() if not x.startswith('VC') and not x.startswith('RE') and re.search('RA|DZ|SN|PL|UP',x)]
        O[r['station']].setdefault(h,[]).append(bool(q)); n+=1
    print('osservazioni',len(S),n,flush=True); time.sleep(6)
print('stazioni',len(P),'mancano',[s for s in TR+EU if s not in P])
M=['best_match','ecmwf_ifs','gfs_seamless','icon_seamless','ukmo_seamless']; D={}; K=list(P)
for a in range(0,len(K),12):
    k=K[a:a+12]; b=g('https://historical-forecast-api.open-meteo.com/v1/forecast?latitude='+','.join(f'{P[s][0]:.3f}' for s in k)+'&longitude='+','.join(f'{P[s][1]:.3f}' for s in k)+f'&start_date={A}&end_date={B}&hourly=precipitation&models='+','.join(M)+'&timezone=GMT')
    if not b: continue
    for s,j in zip(k,json.loads(b)): D[s]=j['hourly']
    time.sleep(3)
print('previsioni',len(D),list(D[K[0]])[:7] if D else None)
def tab(S,name):
    X=[];Y=[]
    for s in S:
        if s not in D: continue
        H=D[s]
        for i,t in enumerate(H['time']):
            o=O[s].get(dt.datetime.fromisoformat(t))
            if o is None: continue
            v=[(H.get('precipitation_'+m) or [None]*len(H['time']))[i] for m in M]
            if any(x is None for x in v): continue
            X.append(v);Y.append(np.mean(o))
    X=np.array(X);Y=np.array(Y); 
    if not len(Y): print(name,'vuoto'); return
    y=Y>0; print(f'\n== {name} ore {len(y)} pioggia vista {100*y.mean():.1f}% (in ogni bollettino {100*(Y>=.99).mean():.1f}%)')
    for j,m in enumerate(M):
        for th in (.1,.2,.3,.5,.8,1.2,2):
            f=X[:,j]>=th; h=(f&y).sum(); print(f'{m:14s} >={th:3}  prevista {100*f.mean():5.1f}%  vere {100*h/max(1,f.sum()):5.1f}%  prese {100*h/max(1,y.sum()):5.1f}%  CSI {h/max(1,(f|y).sum()):.3f}')
    c=(X>=.1)[:,1:].sum(1); print('modelli d accordo (>=0.1) su 4:',[(k,int((c==k).sum()),round(100*y[c==k].mean(),1)) for k in range(5)])
    for th in (.1,.2,.3,.5):
        for n in (2,3,4):
            f=(X[:,1:]>=th).sum(1)>=n; h=(f&y).sum(); print(f'almeno {n} su 4 >={th}: prevista {100*f.mean():.1f}% vere {100*h/max(1,f.sum()):.1f}% prese {100*h/max(1,y.sum()):.1f}% CSI {h/max(1,(f|y).sum()):.3f}')
    md=X[:,1:].mean(1); med=np.median(X[:,1:],1)
    for nm,q in (('media',md),('mediana',med)):
        for th in (.1,.2,.3,.5,.8,1.2):
            f=q>=th; h=(f&y).sum(); print(f'{nm:8s}>={th}: prevista {100*f.mean():.1f}% vere {100*h/max(1,f.sum()):.1f}% prese {100*h/max(1,y.sum()):.1f}% CSI {h/max(1,(f|y).sum()):.3f}')
    b=[0,.05,.1,.2,.3,.5,.8,1.2,2,4,99]; print('probabilita vera per mm del best_match',[(b[i],int(((X[:,0]>=b[i])&(X[:,0]<b[i+1])).sum()),round(100*y[(X[:,0]>=b[i])&(X[:,0]<b[i+1])].mean(),0)) for i in range(10)]); print('per mm medi',[(b[i],int(((md>=b[i])&(md<b[i+1])).sum()),round(100*y[(md>=b[i])&(md<b[i+1])].mean(),0) if ((md>=b[i])&(md<b[i+1])).any() else None) for i in range(10)])
tab(TR,'TROPICI'); tab(['HTZA','HTDA','HKMO'],'ZANZIBAR E COSTA'); tab(EU,'EUROPA')

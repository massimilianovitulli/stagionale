import urllib.request,urllib.parse,json,time,csv,io,collections,datetime as dt,re
import numpy as np
UA={'User-Agent':'Foreclime/1.0 (github.com/massimilianovitulli/stagionale)'}
def g(u,to=180):
    for k in range(3):
        try: return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=to).read()
        except Exception as e: print('NO',repr(e)[:150],u[:120]); time.sleep(8)
TR='HTZA HTDA HTKJ HKMO HKJK HUEN HRYR FZAA DNMM DGAA DIAP GOBD FMMI FMNN FMEE FIMP FSIA VRMM VCBI VTBS VTSP WSSS WMKK WIII WADD RPLL RPVM VVTS VDPP VYYY MMUN MUHA MDPC MKJP TNCA TBPB TTPP SBSV SBRF SBFZ SBGL SKBO SKCG MROC MPTO MHLM NFFN NTAA PGUM NWWW'.split()
EU='LIML LIRF LIPZ LICJ LIBD LEMD LEBL LPPT LFPG LFLL EGLL EIDW EHAM EDDF EDDM LSZH LOWW EPWA LKPR LHBP LROP LGAV ENGM ESSA EFHK'.split()
ST='OMDB OEJN HECA GMMX GCTS LPMA GCLP KMIA KMSY KSAT MMMX MMMY VHHH RCTP ZGGG ROAH VIDP VECC OPKC YBBN YPPH FACT FAOR SAEZ SUMU SBPA PHTO MYNN'.split()
A,B='2026-11-01','2026-12-25'; O=collections.defaultdict(dict); P={}
for S in (TR[:25],TR[25:],EU,ST):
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

def days(S,name):
    R=[];Hh=[]
    for s in S:
        if s not in D: continue
        H=D[s]; off=round(P[s][1]/15); G=collections.defaultdict(list)
        for i,t in enumerate(H['time']):
            T=dt.datetime.fromisoformat(t); o=O[s].get(T); v=[(H.get('precipitation_'+m) or [None]*len(H['time']))[i] for m in M]
            if o is None or any(x is None for x in v): continue
            Hh.append((np.mean(v[1:]),v[0],any(o))); l=T+dt.timedelta(hours=off); G[l.date()].append((np.mean(v[1:]),v[0],any(o)))
        for d,x in G.items():
            if len(x)>=20: a=np.array(x,float); R.append((a[:,0].sum(),a[:,0].max(),(a[:,0]>=.5).sum(),(a[:,1]>=.1).sum(),a[:,2].sum(),a[:,1].sum()))
    R=np.array(R);Hh=np.array(Hh,float)
    if not len(R): return
    y=R[:,4]>0; print(f'\n== {name}: giorni {len(R)}, con pioggia vista {100*y.mean():.0f}%, ore viste {Hh[:,2].mean()*100:.1f}%, ore previste ora {100*(Hh[:,1]>=.1).mean():.1f}%')
    b=[0,.02,.05,.1,.2,.3,.5,.8,1.2,2,4,99]; print('ora per ora, mm medi -> %',[(b[i],int(m.sum()),round(100*Hh[m,2].mean())) for i in range(11) for m in [(Hh[:,0]>=b[i])&(Hh[:,0]<b[i+1])] if m.sum()>20])
    for t in (.1,.2,.3,.5,.8):
        f=Hh[:,0]>=t; h=(f&(Hh[:,2]>0)).sum(); print(' soglia',t,f'prevista {100*f.mean():.1f}% vere {100*h/max(1,f.sum()):.0f}% prese {100*h/max(1,Hh[:,2].sum()):.0f}% CSI {h/max(1,(f|(Hh[:,2]>0)).sum()):.3f}')
    b=[0,.2,.5,1,2,3,5,8,12,20,35,999]; print('giorno, mm medi totali -> % di giorni con pioggia, ore viste',[(b[i],int(m.sum()),round(100*y[m].mean()),round(R[m,4].mean(),1)) for i in range(11) for m in [(R[:,0]>=b[i])&(R[:,0]<b[i+1])] if m.sum()>15])
    print('ore >=0.5 nel giorno -> %',[(k,int(m.sum()),round(100*y[m].mean()),round(R[m,4].mean(),1)) for k in range(0,9) for m in [R[:,2]==k] if m.sum()>15])
la=lambda S,a,b:[s for s in S if s in P and a<=abs(P[s][0])<b]
A_=TR+ST
for a,b in ((0,8),(8,16),(16,23.5),(23.5,30),(30,36)): days(la(A_,a,b),f'latitudine {a}-{b}'); print(la(A_,a,b))
days(la(A_,0,23.5),'TROPICI'); days(EU,'EUROPA')

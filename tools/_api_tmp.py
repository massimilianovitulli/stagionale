# Which air makes graupel instead of plain cold showers: METAR of European airports beside the analyses of ECMWF (open data) of the same hour
import urllib.request, csv, io, json, time, datetime as dt, random, tempfile, numpy as np, eccodes, concurrent.futures as cf
ST='LIML LIMC LIMF LIME LIPX LIPZ LIPE LIPY LIRF LIRN LIBD LIBR LICC LICJ LIEE LIEO LIRQ LIRP LIMJ LIPQ LIBP LICA LGAV LGTS LGIR LDZA LDSP LDDU LJLJ LQSA LYBE LBSF LROP LHBP LOWW LOWS LOWI LSZH LSGG LFML LFMN LFLL LFBO LFPG LEBL LEMD LEBB EDDM EDDF EDDH EGLL EGPH EGPF EIDW EHAM EBBR EKCH ENBR ENGM ESGG LTBA LTFM LATI LWSK LYPG'.split()
G={}
for s in ST:
    u=f'https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?station={s}&data=tmpc&data=dwpc&data=wxcodes&year1=2023&month1=1&day1=20&year2=2026&month2=12&day2=26&tz=Etc/UTC&format=onlycomma&latlon=yes&missing=M&trace=T&direct=no&report_type=3&report_type=4'
    for q in range(3):
        try: t=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'foreclime.com (weather app, study of graupel)'}),timeout=240).read().decode(); break
        except Exception: t=''; time.sleep(8)
    for r in csv.DictReader(io.StringIO(t)):
        w=r.get('wxcodes') or 'M'
        if 'M' in (w,r['tmpc'],r['dwpc']) : continue
        v=dt.datetime.strptime(r['valid'],'%Y-%m-%d %H:%M')
        if v.month in (6,7,8,9): continue
        k='GS' if 'GS' in w else 'GR' if 'GR' in w else 'RASN' if ('RA' in w and 'SN' in w) else 'SHSN' if 'SHSN' in w else 'SHRA' if ('SHRA' in w or 'TSRA' in w) else None
        if not k: continue
        T,D=float(r['tmpc']),float(r['dwpc']); rh=min(100,100*np.exp(17.625*D/(243.04+D)-17.625*T/(243.04+T)))
        tw=T*np.arctan(.151977*(rh+8.313659)**.5)+np.arctan(T+rh)-np.arctan(rh-1.676331)+.00391838*rh**1.5*np.arctan(.023101*rh)-4.686035
        if not -3<=tw<=8: continue
        h=round((v.hour*60+v.minute)/360)*6; a=dt.datetime(v.year,v.month,v.day)+dt.timedelta(hours=h)
        if abs((v-a).total_seconds())>5400: continue
        e=G.setdefault(a,{}); o=e.get(s); pr={'GS':3,'GR':2}.get(k,1)
        if o is None or pr>o[0]: e[s]=(pr,k,T,round(float(tw),2),float(r['lat']),float(r['lon']),'TS' in w)
    time.sleep(1.2)
A=sorted(a for a in G if any(x[1]=='GS' for x in G[a].values())); O=[a for a in G if a not in set(A) and len(G[a])>=2]; random.seed(4); random.shuffle(O); O=O[:400]
print('PROBE-GRAUPEL3',len(G),'ore con graupel',len(A),'altre',len(O),flush=True)
B='https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com'
W=[('t',850),('t',700),('t',500),('r',700)]; ALT=['https://storage.googleapis.com/ecmwf-open-data','https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com']
def get(u,rg=None):
    for q in range(8):
        try: return urllib.request.urlopen(urllib.request.Request(ALT[q%2]+u[len(B):],headers={'Range':'bytes=%d-%d'%rg} if rg else {}),timeout=60).read()
        except urllib.error.HTTPError as e:
            if e.code in (403,404) and q>=1: return None
        except Exception: pass
        time.sleep(1+2*q)
def one(a):
    d,H=f'{a:%Y%m%d}',f'{a:%H}'; st='oper' if a.hour%12==0 else 'scda'; I=None
    for p in (f'{H}z/ifs/0p25/{st}',f'{H}z/0p25/{st}',f'{H}z/0p4-beta/{st}'):
        b=f'{B}/{d}/{p}/{d}{H}0000-0h-{st}-fc'; I=get(b+'.index')
        if I: break
    if not I: return []
    L=[json.loads(l) for l in I.decode().splitlines() if l.strip()]; F={}
    for n,l in W:
        m=next((x for x in L if x['param']==n and (l is None or (x.get('levtype')=='pl' and x.get('levelist')==str(l)))),None)
        if not m: continue
        raw=get(b+'.grib2',(m['_offset'],m['_offset']+m['_length']-1))
        if not raw: continue
        g=eccodes.codes_new_from_message(raw); ni,nj=eccodes.codes_get(g,'Ni'),eccodes.codes_get(g,'Nj'); v=eccodes.codes_get_values(g).reshape(nj,ni); lo0=eccodes.codes_get_double(g,'longitudeOfFirstGridPointInDegrees'); eccodes.codes_release(g); F[(n,l)]=(v,lo0,360/ni)
    out=[]
    for s,(pr,k,T,tw,la,lo,ts) in G[a].items():
        r=[]
        for q in W:
            if q not in F: r.append(None); continue
            v,lo0,dx=F[q]; r.append(round(float(v[min(v.shape[0]-1,round((90-la)/dx)),round(((lo-lo0)%360)/dx)%v.shape[1]]),2))
        out.append([f'{a:%Y%m%d%H}',s,k,T,tw,int(ts),int(a in SA)]+r)
    return out
SA=set(A); n=0
with cf.ThreadPoolExecutor(3) as ex:
    for R in ex.map(one,A+O):
        for r in R: print(json.dumps(r,separators=(',',':'))); n+=1
print('FINE',n)

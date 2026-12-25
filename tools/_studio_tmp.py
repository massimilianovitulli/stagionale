import json,time,urllib.request,csv,io,sys,datetime as dt
def get(u,t=120,n=5):
    for k in range(n):
        try: return urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Foreclime/1.0'}),timeout=t).read().decode()
        except Exception as e:
            m=getattr(e,'read',lambda:b'')()[:200]; print('ERR',str(e)[:80],m,u[:90],flush=True); time.sleep(20*(k+1) if '429' in str(e) else 5)
ST='''IT__ASOS LIRF LIML LIRN LICJ LIBD LIPE LIPZ LIEE LIMF LIRQ LIPB LICC
FR__ASOS LFPG LFML LFLL LFBO LFRS
DE__ASOS EDDF EDDM EDDB EDDH
ES__ASOS LEMD LEBL LEZL
GB__ASOS EGLL EGPH EGCC
NO__ASOS ENGM ENTC ENBR
SE__ASOS ESSA ESNQ
FI__ASOS EFHK EFRO
PL__ASOS EPWA
AT__ASOS LOWW LOWI
CH__ASOS LSZH LSGG
GR__ASOS LGAV LGTS
RO__ASOS LROP
HU__ASOS LHBP
PT__ASOS LPPT
IE__ASOS EIDW
TR__ASOS LTFM'''
MOD=['best_match','icon_seamless','ecmwf_ifs025','gfs_seamless','gem_seamless','ukmo_seamless','meteofrance_seamless','ecmwf_aifs025_single']
D1=dt.date(2026,12,24); D0=D1-dt.timedelta(days=119); O={'mod':MOD,'d0':str(D0),'st':{}}
for l in ST.splitlines():
    net,*S=l.split(); g=json.loads(get(f'https://mesonet.agron.iastate.edu/geojson/network/{net}.geojson') or '{"features":[]}'); M={f['id']:f for f in g['features']}
    for s in S:
        f=M.get(s)
        if not f: print('manca',s); continue
        lo,la=f['geometry']['coordinates']; el=f['properties']['elevation']
        t=get(f'https://mesonet.agron.iastate.edu/cgi-bin/request/daily.py?network={net}&stations={s}&sts={D0}&ets={D1+dt.timedelta(days=1)}&var=max_temp_f,min_temp_f,precip_in&na=null&format=csv'); obs={}
        for r in csv.DictReader(io.StringIO(t or '')):
            try: obs[r['day']]=[round((float(r['max_temp_f'])-32)/1.8,2),round((float(r['min_temp_f'])-32)/1.8,2)]
            except Exception: pass
        tz=f['properties'].get('tzname') or 'auto'; fc={}
        for m in MOD:
            u=f'https://previous-runs-api.open-meteo.com/v1/forecast?latitude={la}&longitude={lo}&elevation={el}&timezone={tz}&start_date={D0}&end_date={D1}&models={m}&hourly='+','.join(['temperature_2m_previous_day%d'%k for k in range(1,8)])
            j=json.loads(get(u) or '{}').get('hourly')
            if not j: continue
            T=j['time']; A={}
            for k in range(1,8):
                v=j.get(f'temperature_2m_previous_day{k}'); 
                if not v: continue
                q={}
                for a,x in zip(T,v):
                    if x is not None: q.setdefault(a[:10],[]).append(x)
                A[k]={d:[max(x),min(x)] for d,x in q.items() if len(x)>=23}
            fc[m]=A; time.sleep(.6)
        O['st'][s]={'la':la,'lo':lo,'el':el,'obs':obs,'fc':fc}; print(s,el,len(obs),{m:[len(fc[m].get(k,{})) for k in (1,4,7)] for m in fc},flush=True)
json.dump(O,open(sys.argv[1],'w'))

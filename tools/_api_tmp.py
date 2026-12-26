import sys,re,json,time,urllib.request,datetime as dt; sys.stderr=sys.stdout
UA={'User-Agent':'Foreclime/1.0 (+https://foreclime.com)'}
def get(u,t=60,r=None):
    try: return urllib.request.urlopen(urllib.request.Request(u,headers={**UA,**({'Range':r} if r else {})}),timeout=t).read()
    except Exception as e: print('ERR',u[-110:],repr(e)[:110]); return b''
now=dt.datetime.now(dt.timezone.utc); D=[now-dt.timedelta(days=k) for k in (0,1)]
def s3(b,p,d='/',m=1000):
    x=get(f'https://{b}.s3.amazonaws.com/?list-type=2&prefix={p}&delimiter={d}&max-keys={m}').decode('utf8','ignore'); return re.findall(r'<Prefix>([^<]*)</Prefix>',x)[1:],re.findall(r'<Key>([^<]*)</Key><LastModified>([^<]*)<.*?<Size>(\d+)<',x)

N='https://nomads.ncep.noaa.gov/pub/data/nccf/com/rrfs/prod/'; H=lambda u:re.findall(r'href="([^"?/][^"]*)"[^\n]*?(\d\d-\w{3}-\d{4} \d\d:\d\d)\s+(\S+)',get(u).decode('latin1'))
for d in D:
    L=H(N+f'rrfs.{d:%Y%m%d}/'); print(d.date(),[x[0] for x in L])
    for hh in ('00/','06/','12/','18/'):
        q=[x for x in L if x[0]==hh]
        if not q: continue
        F=H(N+f'rrfs.{d:%Y%m%d}/'+hh); G=[x for x in F if 'grib2' in x[0] and not x[0].endswith('idx')]; print(hh,len(F),[x for x in G[:12]]); print('   ultimi',G[-5:]); print('  tipi',sorted({re.sub(r'f\d{3}','fHHH',re.sub(r't\d\dz','tZ',x[0])) for x in F})[:60])
        if hh in('00/','12/') and G:
            sub=[x for x in F if x[0].endswith('.idx')]; print(len(sub)); 
    
d=D[1]; F=H(N+f'rrfs.{d:%Y%m%d}/12/'); c=[x[0] for x in F if x[0].endswith('.idx') and 'f024' in x[0]]; print(c)
for n in c[:6]:
    x=get(N+f'rrfs.{d:%Y%m%d}/12/'+n).decode('latin1'); L=x.split('\n'); print('==',n,len(L)); print('\n'.join(l for l in L if re.search(r':(TMP:2 m|TMP:850 mb|TMP:500 mb|HGT:500 mb|APCP|ASNOW|WEASD|SNOD|(U|V)GRD:10 m|GUST:surf|LCDC|MCDC|HCDC|TCDC:entire|CRAIN|CSNOW|CFRZR|CICEP|VIS|SOILW|RH:2 m|DPT:2 m|MSLET|PRMSL|HGT:surface|FRZR|(U|V)GRD:(300|250) mb|REFC)',l))[:3800])
for m in ('icon-eu','icon','icon-d2'):
    for p in (f'v1/m/{m}/',f'v1/{m}/'): h=get(f'https://opendata.dwd.de/weather/nwp/{p}').decode('latin1'); print(p,re.findall(r'href="([^"]+)"',h)[:40])
h=get('https://opendata.dwd.de/weather/nwp/v1/').decode('latin1'); print(re.findall(r'href="([^"]+)"',h)[:40])
for p in ('','0p25/','0p1/'): x=get(f'https://data.ecmwf.int/forecasts/{d:%Y%m%d}/12z/ifs/{p}').decode('latin1'); print('EC',p,[q for q in re.findall(r'href="([^"]+)"',x) if '12z/ifs' in q][:8])

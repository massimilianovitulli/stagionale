import sys,re,json,time,urllib.request,datetime as dt; sys.stderr=sys.stdout
UA={'User-Agent':'Foreclime/1.0 (+https://foreclime.com)'}
def get(u,t=60,r=None):
    try: return urllib.request.urlopen(urllib.request.Request(u,headers={**UA,**({'Range':r} if r else {})}),timeout=t).read()
    except Exception as e: print('ERR',u[-110:],repr(e)[:110]); return b''
now=dt.datetime.now(dt.timezone.utc); D=[now-dt.timedelta(days=k) for k in (0,1)]
def s3(b,p,d='/',m=1000):
    x=get(f'https://{b}.s3.amazonaws.com/?list-type=2&prefix={p}&delimiter={d}&max-keys={m}').decode('utf8','ignore'); return re.findall(r'<Prefix>([^<]*)</Prefix>',x)[1:],re.findall(r'<Key>([^<]*)</Key><LastModified>([^<]*)<.*?<Size>(\d+)<',x)
print('RRFS',s3('noaa-rrfs-pds','')[0][:20]); 
for p in ('rrfs_a/',): L=s3('noaa-rrfs-pds',p)[0]; print(p,L[-6:])
for d in D:
    for p in (f'rrfs_a/rrfs.{d:%Y%m%d}/',f'rrfs.{d:%Y%m%d}/'):
        L,K=s3('noaa-rrfs-pds',p); print(p,L[:30],K[:3])
        for q in L[-2:]:
            for r in (q,):
                k=s3('noaa-rrfs-pds',r)[1]; print(' ',r,len(k),[(a.split('/')[-1],int(c)//10**6) for a,b,c in k][:4],[a.split('/')[-1] for a,b,c in k][-4:])
n=get('https://nomads.ncep.noaa.gov/').decode('latin1'); print('NOMADS',[x for x in re.findall(r'>([^<]{3,60})<',n) if re.search('RRFS|NAM|HRRR|HiRes|REFS|RAP',x)][:30])
for u in (f'https://nomads.ncep.noaa.gov/pub/data/nccf/com/rrfs/prod/',f'https://nomads.ncep.noaa.gov/pub/data/nccf/com/nam/prod/',f'https://nomads.ncep.noaa.gov/pub/data/nccf/com/hrrr/prod/',f'https://nomads.ncep.noaa.gov/pub/data/nccf/com/'): h=get(u).decode('latin1'); print(u[-14:],re.findall(r'href="([^"]+)"',h)[:60])
d=D[1]
for b,p in (('noaa-hrrr-bdp-pds',f'hrrr.{d:%Y%m%d}/conus/hrrr.t12z.wrfsfcf'),('noaa-nam-pds',f'nam.{d:%Y%m%d}/nam.t12z.conusnest.hiresf')): k=s3(b,p)[1]; k=[x for x in k if x[0].endswith('.grib2')]; print(b,len(k),k[-1:] and k[-1])
# GFS index: fields we need
i=get(f'https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.{d:%Y%m%d}/12/atmos/gfs.t12z.pgrb2.0p25.f024.idx').decode(); print('\n'.join(l for l in i.split('\n') if re.search(r':(LCDC|MCDC|HCDC|TCDC|VIS|SOILW|CFRZR|CICEP|CRAIN|RH:2 m|DPT:2 m|APTMP|(U|V)GRD:(300|250) mb)',l))[:3500])
w=get(f'https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.{d:%Y%m%d}/12/wave/gridded/gfswave.t12z.global.0p25.f024.grib2.idx').decode(); print(w[:900])
for m in ('icon-eu','icon','icon-d2'):
    h=get(f'https://opendata.dwd.de/weather/nwp/{m}/grib/12/').decode('latin1'); print(m,' '.join(x.strip('/') for x in re.findall(r'href="([^"]+)"',h)))
h=get('https://opendata.dwd.de/weather/nwp/icon/grib/12/t_2m/').decode('latin1'); L=re.findall(r'href="([^"]+)"',h); print(len(L),L[1:3],L[-2:]); print(re.findall(r'href="([^"]+)"',get('https://opendata.dwd.de/weather/nwp/').decode('latin1')))
h=get('https://data.ecmwf.int/forecasts/').decode('latin1'); L=re.findall(r'href="([^"]+)"',h); print(L[-4:]); 
for p in ('/00z/','/00z/ifs/','/00z/ifs/0p25/','/00z/ifs/0p1/','/00z/ifs/oper/'): x=get('https://data.ecmwf.int/forecasts/'+f'{now:%Y%m%d}'.replace(f'{now:%Y%m%d}',f'{D[1]:%Y%m%d}')+p).decode('latin1'); print(p,re.findall(r'href="([^"]+)"',x)[:14])

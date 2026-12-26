import urllib.request,re,bz2,io,os,datetime as dt,collections,json,zipfile
import numpy as np, eccodes as ec
def get(u,rng=None,t=120):
    r=urllib.request.Request(u,headers={'User-Agent':'Foreclime/1.0 (+https://foreclime.com)',**({'Range':'bytes=%d-%s'%rng} if rng else {})})
    return urllib.request.urlopen(r,timeout=t).read()
def T(n,f):
    try: print('##',n); f()
    except Exception as e: print('  ERR',n,repr(e)[:300])
def info(b):
    f=open('/tmp/x.g2','wb');f.write(b);f.close();f=open('/tmp/x.g2','rb');k=0
    while True:
        g=ec.codes_grib_new_from_file(f)
        if g is None: break
        G=lambda q:ec.codes_get(g,q); v=ec.codes_get_values(g); m=G('missingValue'); ok=v[v!=m]
        print('  ',G('shortName'),G('dataDate'),G('dataTime'),G('step'),G('gridType'),G('Ni'),G('Nj'),[G(q) for q in ('latitudeOfFirstGridPointInDegrees','longitudeOfFirstGridPointInDegrees','latitudeOfLastGridPointInDegrees','longitudeOfLastGridPointInDegrees','iDirectionIncrementInDegrees','jDirectionIncrementInDegrees','jScansPositively')],'validi',len(ok),'/',len(v),ok.min(),np.percentile(ok,50),ok.max(),'missing',m); k+=1; ec.codes_release(g)
        if k>3: break
D='https://opendata.dwd.de/weather/maritime/wave_models/'
def a():
    h=get(D).decode(); print(re.findall(r'href="([^"]+)"',h))
    for m in ('ewam','gwam'):
        for r in ('00','12'):
            h=get(D+m+'/grib/'+r+'/').decode(); v=re.findall(r'href="([^".]+/)"',h); print(m,r,v)
            h=get(D+m+'/grib/'+r+'/'+('swh/' if 'swh/' in v else v[1])).decode(); L=re.findall(r'href="([^"]+bz2)".*?(\d\d-\w{3}-\d{4} \d\d:\d\d)\s+(\d+)',h); print(len(L),L[:2],L[-1:])
            if r=='00' : info(bz2.decompress(get(D+m+'/grib/'+r+'/swh/'+L[0][0])))
T('dwd onde',a)
def b():
    p='https://opendata.dwd.de/weather/nwp/icon-eu/grib/'
    for r in ('00','06','12','18'):
        for v in ('u_10m','vmax_10m','t_g','fr_land'):
            h=get(p+r+'/'+v+'/').decode(); L=re.findall(r'href="([^"]*regular[^"]+bz2)".*?(\d\d-\w{3}-\d{4} \d\d:\d\d)\s+(\d+)',h); print(r,v,len(L),L[:1],L[-1:])
            if r=='12' and L: info(bz2.decompress(get(p+r+'/'+v+'/'+L[0][0])))
T('icon-eu',b)
S='https://noaa-gfs-bdp-pds.s3.amazonaws.com/'
def c():
    n=dt.datetime.utcnow(); 
    for back in range(3,30):
        q=n-dt.timedelta(hours=back)
        if q.hour%6: continue
        d,h=q.strftime('%Y%m%d'),q.strftime('%H')
        try: x=get(S+f'gfs.{d}/{h}/wave/gridded/gfswave.t{h}z.global.0p16.f078.grib2.idx').decode(); print('ciclo completo',d,h); break
        except Exception as e: print(d,h,repr(e)[:80])
    print(x[:1600]); L=[l.split(':') for l in x.strip().split('\n')]
    for g in ('global.0p16','global.0p25','arctic.9km'):
        try:
            x=get(S+f'gfs.{d}/{h}/wave/gridded/gfswave.t{h}z.{g}.f006.grib2.idx').decode(); L=[l.split(':') for l in x.strip().split('\n')]
            for i,l in enumerate(L):
                if l[3] in ('HTSGW','PERPW'): b=get(S+f'gfs.{d}/{h}/wave/gridded/gfswave.t{h}z.{g}.f006.grib2',(int(l[1]),L[i+1][1] and int(L[i+1][1])-1)); print(g,l[3],len(b)); info(b)
        except Exception as e: print(g,repr(e)[:150])
    x=get(S+f'gfs.{d}/{h}/atmos/gfs.t{h}z.pgrb2.0p25.f006.idx').decode(); L=[l.split(':') for l in x.strip().split('\n')]
    for i,l in enumerate(L):
        if (l[3],l[4]) in (('UGRD','10 m above ground'),('GUST','surface'),('TMP','surface'),('ICEC','surface'),('LAND','surface')): b=get(S+f'gfs.{d}/{h}/atmos/gfs.t{h}z.pgrb2.0p25.f006',(int(l[1]),int(L[i+1][1])-1)); print(l[3],l[5],len(b)); info(b)
T('noaa',c)
def e():
    for k in range(1,6):
        d=dt.date.today()-dt.timedelta(days=k)
        for s in ('_preliminary',''):
            u=f'https://www.ncei.noaa.gov/data/sea-surface-temperature-optimum-interpolation/v2.1/access/avhrr/{d:%Y%m}/oisst-avhrr-v02r01.{d:%Y%m%d}{s}.nc'
            try: b=get(u); print(d,s,len(b)); import h5py; f=h5py.File(io.BytesIO(b)); print({q:(f[q].shape,dict(f[q].attrs).get('scale_factor')) for q in f}); return
            except Exception as x: print(d,s,repr(x)[:90])
T('oisst',e)
def g():
    b=get('https://download.geonames.org/export/dump/cities500.zip',t=300); z=zipfile.ZipFile(io.BytesIO(b)); t=z.read('cities500.txt').decode(); R=[l.split('\t') for l in t.strip().split('\n')]; print(len(R))
    os.makedirs('/tmp/o',exist_ok=True); open('/tmp/o/geo500.tsv','w').write('\n'.join('\t'.join((r[1],r[8],r[4],r[5],r[14],r[7],r[2])) for r in R))
T('geonames',g)

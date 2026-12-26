import re,bz2,eccodes as ec,numpy as np,urllib.request
src=open('/dev/null').read()
def get(u,t=120): return urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Foreclime/1.0 (+https://foreclime.com)'}),timeout=t).read()
def info(b):
    if b[:3]==b'BZh': b=bz2.decompress(b)
    open('/tmp/x.g2','wb').write(b); f=open('/tmp/x.g2','rb'); g=ec.codes_grib_new_from_file(f); v=ec.codes_get_values(g); ok=v[v!=ec.codes_get(g,'missingValue')]
    d={}
    for q in ('shortName','name','dataDate','dataTime','step','stepRange','gridType','Ni','Nj','latitudeOfFirstGridPointInDegrees','longitudeOfFirstGridPointInDegrees','latitudeOfLastGridPointInDegrees','longitudeOfLastGridPointInDegrees','iDirectionIncrementInDegrees','jDirectionIncrementInDegrees','missingValue'):
        try: d[q]=ec.codes_get(g,q)
        except Exception: pass
    print('  ',d,len(ok),len(v),ok.min(),np.median(ok),ok.max())
def ls(u):
    h=get(u).decode(); return re.findall(r'href="([^"?]+)"[^\n]*?(?:(\d\d-\w{3}-\d{4} \d\d:\d\d)\s+(\S+))?\n',h)
D='https://opendata.dwd.de/weather/maritime/wave_models/'
for m in ('ewam','gwam','cwam'):
  for r in ('00','12'):
    try:
        for v in ('swh','mwd','tm10','pp1d','mpww'):
            try: L=[x for x in ls(f'{D}{m}/grib/{r}/{v}/') if x[0]!='../']
            except Exception as e: print(m,r,v,repr(e)[:60]); continue
            print(m,r,v,len(L),L[:2],L[-2:])
            if v in('swh','tm10') and L and r=='00':
                try: info(get(f'{D}{m}/grib/{r}/{v}/{L[0][0]}'))
                except Exception as e: print('ERR',repr(e)[:200])
    except Exception as e: print(m,r,repr(e)[:200])
B='https://opendata.dwd.de/weather/nwp/v1/m/icon-eu/p/'
P=[x[0] for x in ls(B)]; print(len(P),P)
for v in ('U_10M','VMAX_10M','T_G','CLAT','FR_LAND'):
    try:
        R=[x for x in ls(f'{B}{v}/r/') if x[0]!='../']; print(v,R[-5:]); r=R[-1][0]; L=[x for x in ls(f'{B}{v}/r/{r}s/') if x[0]!='../']; print(len(L),L[:2],L[-1:]); info(get(f'{B}{v}/r/{r}s/{L[min(1,len(L)-1)][0]}'))
    except Exception as e: print(v,'ERR',repr(e)[:200])

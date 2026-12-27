import urllib.request, re, datetime as dt, time
def get(u, rng=None):
    h={'User-Agent':'Mozilla/5.0 foreclime.com'}
    if rng: h['Range']='bytes=%d-%d'%rng
    for k in range(3):
        try: return urllib.request.urlopen(urllib.request.Request(u,headers=h),timeout=60).read()
        except Exception as e: err=e; time.sleep(2)
    print('ERR',u[-120:],repr(err)[:120]); return b''
now=dt.datetime.now(dt.timezone.utc)
print('ora',now)
# RRFS: every domain of the last whole run
for bk in range(4,16):
    r=now-dt.timedelta(hours=bk)
    if r.hour%6: continue
    b=f'https://nomads.ncep.noaa.gov/pub/data/nccf/com/rrfs/prod/rrfs.{r:%Y%m%d}/{r:%H}/'; h=get(b).decode('latin1'); F=re.findall(r'href="(rrfs[^"]+)".*?(\d[\d.]*[KMG]?)\s*\n',h)
    if any('f072' in f for f,_ in F):
        print(b); print([x for x in F if 'f072' in x[0]]); 
        for f in sorted({x[0] for x in F if x[0].endswith('.idx') and 'f072' in x[0] and '2dfld' in x[0]}): t=get(b+f).decode(); print(f,len(t.splitlines()),[l.split(':',3)[3] for l in t.splitlines() if ':VIS:' in l or ':RH:2 m' in l or ':DPT:2 m' in l])
        for hh in (60,72,84): print(hh,[f for f,_ in F if f'f{hh:03d}' in f and '.na.' in f and not f.endswith('idx')])
        break
# Met Office global 10 km (AWS open data)
B='https://met-office-atmospheric-model-data.s3.eu-west-2.amazonaws.com/'
print(re.findall(r'<Prefix>([^<]+)',get(B+'?list-type=2&delimiter=/').decode())[:20])
for bk in range(3,30):
    r=now-dt.timedelta(hours=bk)
    if r.hour%6: continue
    x=get(B+f'?list-type=2&delimiter=/&prefix=global-deterministic-10km/{r:%Y%m%d}T{r:%H}00Z/&max-keys=1000').decode(); K=re.findall(r'<Key>([^<]+)</Key><LastModified>([^<]+)</LastModified>.*?<Size>(\d+)',x)
    if not K: continue
    print(r.hour,len(K),K[0][:2],K[-1][:2]); print(sorted({k.split('/')[-1].split('-',2)[-1] for k,_,_ in K}))
    y=get(B+f'?list-type=2&prefix=global-deterministic-10km/{r:%Y%m%d}T{r:%H}00Z/&max-keys=1000').decode(); V=[z for z in K if re.search('visib|fog',z[0])]; print(V[:4],len(V),V[-2:])
    if len(K)>500: break

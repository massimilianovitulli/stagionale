import sys,re,time,datetime as dt,urllib.request,concurrent.futures as cf,numpy as np; sys.path.insert(0,'tools'); sys.argv=['x','/tmp/zz']
import adx,adx_world as w
U=dt.timezone.utc; now=dt.datetime.now(U)
def ls(b,p):
    x=adx.get(f'https://{b}.s3.amazonaws.com/?list-type=2&prefix={p}',60).decode(); return [(k,dt.datetime.fromisoformat(m.replace('Z','+00:00'))) for k,m in re.findall(r'<Key>([^<]*)</Key><LastModified>([^<]*)<',x)]
def lat(n,b,ps,rx,fm,flt=''):
    o={}
    for p in ps:
        for k,m in ls(b,p):
            q=re.search(rx,k)
            if q and flt in k: t=dt.datetime.strptime(q.group(1),fm).replace(tzinfo=U); o.setdefault(t,[]).append(m)
    d=sorted((max(v)-t).total_seconds()/60 for t,v in o.items()); print(n,len(d),'min/med/90/max',d and [round(float(x),1) for x in (d[0],np.median(d),np.percentile(d,90),d[-1])],'passo',sorted(o)[1]-sorted(o)[0] if len(o)>1 else None,flush=True)
H=[now-dt.timedelta(hours=k) for k in range(1,7)]
lat('NOAA pioggia',w.RRB,[f'BLEND/RainRate-Blend-INST/{h:%Y/%m/%d/%H}/' for h in H],r'_s(\d{12})','%Y%m%d%H%M','GLB-5')
for g in ('noaa-goes19','noaa-goes18'):
    for a in ('ABI-L2-ACHA2KMF','ABI-L2-ACHAF'): lat(g+' '+a,g,[f'{a}/{h:%Y/%j/%H}/' for h in H],r'_s(\d{11})','%Y%j%H%M')
Q=[(now-dt.timedelta(minutes=10*k)).replace(second=0) for k in range(4,30)]; Q=[q.replace(minute=q.minute//10*10) for q in Q]
lat('Himawari','noaa-himawari9',[f'AHI-L2-FLDK-ISatSS/{q:%Y/%m/%d}/{q:%H%M}/OR_HFD-020-B14' for q in Q],r'ISatSS/(\d{4}/\d\d/\d\d/\d{4})/','%Y/%m/%d/%H%M')
# Meteosat: when the newest is there, and how long the server takes
def one(layer,t,l0,l1,W,H_):
    R=adx.R_E; y=float(adx.merc(75))*R; u=adx.EV+f'GetMap&crs=EPSG:3857&styles=&transparent=true&format=image/png&tiled=false&layers={layer}&time={adx.iso(t)}&width={W}&height={H_}&bbox={l0*R:.1f},{-y:.1f},{l1*R:.1f},{y:.1f}'; t0=time.time()
    try: r=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Foreclime/1.0'}),timeout=150); b=r.read(); k=b[:4]==b'\x89PNG'
    except Exception as e: b=repr(e).encode(); k=False
    a=0
    if k:
        import io; from PIL import Image; a=float((np.array(Image.open(io.BytesIO(b)).convert('RGBA'))[...,3]>0).mean())
    print(layer,f'{t:%H:%M}',W,H_,'ok' if k else b[:90],len(b),'pieno',round(a,3),round(time.time()-t0,1),'s',flush=True)
b=now.replace(minute=now.minute//15*15,second=0,microsecond=0); D=np.pi/180
D=1
for L,c in (('msg_fes:cth',0),('msg_iodc:cth',45.5)):
    for k in range(0,4): one(L,b-dt.timedelta(minutes=15*k),(c-70)*D,(c+70)*D,280,330)
    t=b-dt.timedelta(minutes=45); one(L,t,c-75,c+75,2400,2772); one(L,t,c-75,c+75,1200,1386); one(L,t,c-75,c+75,800,924)
    t0=time.time(); list(cf.ThreadPoolExecutor(3).map(lambda i: one(L,t-dt.timedelta(minutes=15),c-75+50*i,c-25+50*i,800,2772),range(3))); print('tre strisce insieme',round(time.time()-t0,1))
for k in range(1,6): one('mtg_fd:h40b',now.replace(minute=now.minute//10*10,second=0,microsecond=0)-dt.timedelta(minutes=10*k),-75,75,600,693)
try:
    x=adx.get(adx.EV.replace('GetMap','')+'GetCapabilities',120).decode('utf8','ignore'); print('livelli', [n for n in re.findall(r'<Name>([^<]+)</Name>',x) if re.search('cth|cla|clm|ctt|cloud',n,re.I)][:40])
except Exception as e: print(repr(e)[:200])

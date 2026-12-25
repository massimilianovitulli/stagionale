import sys,os,re,io,json,time,datetime as dt,urllib.request,numpy as np; sys.path.insert(0,'tools'); from scipy import ndimage
UA={'User-Agent':'Foreclime/1.0 (github.com/massimilianovitulli/stagionale)'}
def get(u,t=60):
    try: return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=t).read()
    except Exception as e: return repr(e)[:160].encode()
now=dt.datetime.now(dt.timezone.utc); D=f'{now:%Y%m%d}'
def ls(b,p,d='/',r=''):
    x=get(f'https://{b}.s3{r}.amazonaws.com/?list-type=2&prefix={p}'+(f'&delimiter={d}' if d else '')+'&max-keys=1000').decode('utf8','ignore'); return re.findall(r'<Prefix>([^<]+)</Prefix>',x)[-12:],re.findall(r'<Key>([^<]+)</Key>',x)[-6:],x[:200] if '<Key>' not in x and '<Prefix>' not in x else ''
print('MRMS',ls('noaa-mrms-pds',''))
for r in ('CARIB','GUAM','ALASKA','HAWAII'): print(r,ls('noaa-mrms-pds',f'{r}/PrecipRate_00.00/{D}/'), [x for x in ls('noaa-mrms-pds',f'{r}/')[0] if 'Precip' in x or 'Refl' in x])
print('COL',ls('s3-radaresideam','l2_data/%d/%02d/%02d/'%(now.year,now.month,now.day)),ls('s3-radaresideam',''))
print('TW',ls('cwaopendata','Observation/',r='.ap-northeast-1'))
for k in ('O-A0059-001','O-A0058-003','O-B0045-001','O-A0002-001'):
    for e in ('json','xml'):
        x=get(f'https://cwaopendata.s3.ap-northeast-1.amazonaws.com/Observation/{k}.{e}'); print('TW',k,e,len(x),x[:500])
for u in ('https://ims.gov.il/en/radar_satellite','https://ims.gov.il/en/node/182','https://api.data.gov.my/weather/warning?limit=1','https://api-open.data.gov.sg/v2/real-time/api/rainfall'):
    x=get(u); print('URL',u,len(x),x[:700])
import adx
W,H=adx.W,adx.H; w2,h2=W//2,H//2; lo,la=adx.lonlat(W,H); adx.opera_links(now)
sys.argv=['x','/tmp/zz']
import importlib; aw=importlib.import_module('adx_world')
base=now.replace(minute=0,second=0,microsecond=0)-dt.timedelta(hours=1); S={}; val=None
box=(la[:,None]>34)&(la[:,None]<49)&(lo[None]>-10)&(lo[None]<31)
i0=np.nonzero(box.any(1))[0]; j0=np.nonzero(box.any(0))[0]; sl=np.s_[i0[0]:i0[-1]+1,j0[0]:j0[-1]+1]
def noaa04(t):
    import h5py
    K=[k for h in sorted({(t-dt.timedelta(minutes=m)).replace(minute=0) for m in (0,20)}) for k in aw.s3(aw.RRB,f'BLEND/RainRate-Blend-INST/{h:%Y/%m/%d/%H}/') if 'GLB-5' in k]; T=lambda k: dt.datetime.strptime(re.search(r'_s(\d{12})',k).group(1),'%Y%m%d%H%M').replace(tzinfo=dt.timezone.utc)
    if not K: return None
    k=min(K,key=lambda k:abs((T(k)-t).total_seconds())); f=h5py.File(io.BytesIO(get(f'https://{aw.RRB}.s3.amazonaws.com/'+k,120)),'r'); v=f['RRQPE'][()]
    b=np.where(v>=0,v*.1,np.nan); i=np.round((70-la)/.02).astype(int); j=np.round((lo+180)/.02).astype(int); print('noaa',k[-90:],v.shape); q=(i>=0)&(i<v.shape[0]); o=np.full((H,W),np.nan,np.float32); o[q]=b[i[q]][:,j]; return o
P=[]
for k in range(0,21,2):
    t=base-dt.timedelta(hours=k)
    try:
        R=adx.opera(t); a=adx.wms('mtg_fd:h40b',t,W,H); time.sleep(3); b=adx.wms('mtg_fd:h40b',t,w2,h2); time.sleep(3); n=noaa04(t); z=adx.wms('msg_fes:cth',t,W,H)
        if R is None or a is None or b is None: print(t,'manca',R is None,a is None,b is None); continue
        P.append((t,R[sl],adx.h40_classes(a)[sl],np.repeat(np.repeat(adx.h40_classes(b),2,0),2,1)[sl],None if n is None else n[sl],None if z is None else adx.cth_km(z)[sl]))
        np.savez_compressed(f'/tmp/o/e{t:%Y%m%d%H}.npz',R=np.where(np.isfinite(R[sl]),R[sl],-1).astype(np.float16),a=P[-1][2],b=P[-1][3],n=np.nan_to_num(P[-1][4],nan=-1).astype(np.float16) if n is not None else 0,z=(P[-1][5]*10).astype(np.uint8) if z is not None else 0,la=la[sl[0]],lo=lo[sl[1]])
        print(t,'ok',float(np.isfinite(R[sl]).mean()),n is not None,z is not None,flush=True)
    except Exception as e: print(t,repr(e)[:200],flush=True)

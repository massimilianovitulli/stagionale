import re,sys,io,datetime as dt; sys.path.insert(0,'tools'); from adx import get; import h5py,numpy as np
b='noaa-enterprise-rainrate-pds'; now=dt.datetime.now(dt.timezone.utc); print(now)
def ls(p,d=1): raw=(get(f'https://{b}.s3.amazonaws.com/?list-type=2'+('&delimiter=/' if d else '')+f'&prefix={p}',60) or b'').decode(); return re.findall(r'<CommonPrefixes><Prefix>([^<]+)</Prefix>',raw),re.findall(r'<Key>([^<]*)</Key><LastModified>([^<]*)<.*?<Size>([^<]*)',raw,re.S)
for s in ('BLEND/','G19/','Himawari-9/'):
    p=s
    for _ in range(6):
        D,K=ls(p); print(p,len(D),D[-3:],len(K),K[-2:])
        if not D: break
        p=D[-1]
    if K:
        r=get(f'https://{b}.s3.amazonaws.com/{K[-1][0]}',180); print(len(r),r[:8])
        try:
            f=h5py.File(io.BytesIO(r),'r')
            for n in f:
                v=f[n]
                if getattr(v,'shape',()) : print(' ',n,v.shape,v.dtype,{a:str(v.attrs[a])[:60] for a in v.attrs if a in('scale_factor','add_offset','_FillValue','units','long_name','valid_range')}); 
            print({a:str(f.attrs[a])[:120] for a in list(f.attrs)[:40]})
            for n in f:
                if len(f[n].shape)==1 and f[n].shape[0]>100: print(n,f[n][:3],f[n][-3:])
        except Exception as e: print(repr(e))

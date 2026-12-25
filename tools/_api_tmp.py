import sys,io,json,os,datetime as dt,numpy as np,re; sys.path.insert(0,'tools'); import adx_world as aw, adx, h5py
from adx import get
now=dt.datetime.now(dt.timezone.utc); t=(now-dt.timedelta(minutes=50)).replace(second=0,microsecond=0); t=t.replace(minute=t.minute//30*30)
print(t)
for b,p in (('noaa-goes19',f'ABI-L2-RRQPEF/{t:%Y/%j/%H}/'),('noaa-goes18',f'ABI-L2-RRQPEF/{t:%Y/%j/%H}/'),('noaa-himawari9',f'AHI-L2-FLDK-RainfallRate/{t:%Y/%m/%d}/{t:%H%M}/')):
    k=aw.s3(b,p); print(b,len(k),k[:1],k[-1:])
    if not k: continue
    q=k[0]; f=h5py.File(io.BytesIO(get(f'https://{b}.s3.amazonaws.com/{q}',120)),'r'); print({n:(f[n].shape,str(f[n].dtype)) for n in f if len(f[n].shape)>0})
    n='RRQPE' if 'RRQPE' in f else [x for x in f if 'ain' in x or 'RR' in x][0]; v=f[n]; print({a:v.attrs[a] for a in v.attrs if a in('scale_factor','add_offset','_FillValue','units','long_name','valid_range')})
raw=get('https://noaa-himawari9.s3.amazonaws.com/?list-type=2&delimiter=/',60); print(re.findall(r'<Prefix>([^<]*)</Prefix>',raw.decode()))
raw=get('https://view.eumetsat.int/geoserver/wms?service=WMS&version=1.3.0&request=GetCapabilities',120) or b''; print(sorted(set(re.findall(r'<Name>((?:msg|mtg|mumi|hsaf|iodc)[^<]*)</Name>',raw.decode()))))

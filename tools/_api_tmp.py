import sys,io,json,os,datetime as dt,numpy as np,re; sys.path.insert(0,'tools'); import adx_world as aw, adx
from adx import get
from PIL import Image
now=dt.datetime.now(dt.timezone.utc)
for b in ('noaa-goes19','noaa-goes18'): raw=get(f'https://{b}.s3.amazonaws.com/?list-type=2&delimiter=/',60) or b''; print(b,re.findall(r'<Prefix>([^<]+)</Prefix>',raw.decode()))
for b in ('noaa-goes19','noaa-goes18'):
    for y in ('2026/359','2026/358','2026/340','2026/200'): raw=get(f'https://{b}.s3.amazonaws.com/?list-type=2&delimiter=/&prefix=ABI-L2-RRQPEF/{y}/',60) or b''; print(b,y,re.findall(r'<Prefix>([^<]+)</Prefix>',raw.decode())[-2:])
raw=get('https://view.eumetsat.int/geoserver/wms?service=WMS&version=1.3.0&request=GetCapabilities',120).decode()
for n in ('msg_iodc:h63','msg_fes:h60b','msg_h60b_h63'):
    i=raw.find('<Name>'+n+'</Name>'); s=raw[i:i+9000]; print(n,re.sub(r'<[^>]+>',' ',s[:900])); print(re.findall(r'<Dimension[^>]*>([^<]*)',s)[:1],re.findall(r'LegendURL.*?href="([^"]+)',s,re.S)[:2],re.findall(r'<Fees>([^<]*)|AccessConstraints>([^<]*)',raw)[:2])
t=(now-dt.timedelta(minutes=50)); t=t.replace(minute=t.minute//30*30,second=0,microsecond=0)
u=lambda l,t,sty='':f'https://view.eumetsat.int/geoserver/wms?service=WMS&version=1.3.0&request=GetMap&layers={l}&styles={sty}&crs=EPSG:4326&bbox=-60,-20,60,110&width=1300&height=1200&format=image/png&transparent=true&time={t:%Y-%m-%dT%H:%M:%SZ}'
for l in ('msg_iodc:h63','msg_fes:h60b'):
    r=get(u(l,t),120); print(l,t,len(r or b''),(r or b'')[:120] if (r or b'')[:4]!=b'\x89PNG' else 'png'); open('/tmp/o/'+l.replace(':','_')+'.png','wb').write(r or b'')
    try: a=np.array(Image.open(io.BytesIO(r)).convert('RGBA')); q,c=np.unique(a.reshape(-1,4),axis=0,return_counts=True); o=np.argsort(-c)[:30]; print([(q[i].tolist(),int(c[i])) for i in o])
    except Exception as e: print(e)
r=get('https://view.eumetsat.int/geoserver/wms?service=WMS&version=1.3.0&request=GetLegendGraphic&format=image/png&layer=msg_iodc:h63',60); open('/tmp/o/leg.png','wb').write(r or b'')

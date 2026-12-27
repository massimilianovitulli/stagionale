import urllib.request, concurrent.futures as cf, io, os, sys
from PIL import Image, ImageDraw
D={l.split('|')[0]:l.split('|') for l in open('tools/fenomeni.txt',encoding='utf8') if '|sat|' in l}
CAND={'sahel':['2001-09-01','2012-09-01','2020-09-01','2024-09-01','2025-09-01'],'loess':['2001-08-01','2012-08-01','2024-08-01','2025-08-01'],
'aral':['2000-08-20','2000-08-26','2001-08-14','2002-08-18','2024-08-20','2025-08-18','2025-08-20','2025-08-25'],'ciad':['2001-01-15','2001-01-25','2002-01-10','2001-12-10','2025-01-15','2025-12-15','2026-01-15','2026-01-22'],
'okavango':['2024-12-05','2025-01-10','2024-10-20','2024-07-20','2025-07-20','2025-08-05','2024-11-10','2019-08-01'],'atacama':['2025-09-20','2025-10-05','2024-10-05','2026-09-20','2026-09-26','2026-10-05','2026-10-10','2026-09-10'],
'urmia':['2000-08-15','2001-08-15','2001-08-20','2015-08-15','2023-09-10','2025-08-15','2025-08-20','2026-08-15'],'rondonia':['2000-07-25','2001-07-25','2001-08-02','2002-07-20','2024-07-05','2025-07-25','2025-07-10','2026-07-12'],
'eyre':['2024-06-10','2024-06-20','2023-06-12','2025-06-10','2025-06-20','2025-07-01','2025-07-12','2019-06-10'],'toshka':['2000-02-10','2001-02-10','2010-02-10','2018-02-10','2022-02-10','2025-02-10','2025-02-20','2026-02-10'],
'poopo':['2001-08-10','2001-07-20','2013-08-10','2016-01-15','2016-07-10','2025-08-10','2025-07-15','2026-08-10']}
def one(a):
    k,t=a; b=D[k][4]; w,s,e,n=map(float,b.split(',')); W=420; H=int(W*(n-s)/(e-w)); L,f=('MODIS_Terra_L3_NDVI_Monthly','png') if D[k][7].startswith('ndvi') else ('MODIS_Terra_CorrectedReflectance_TrueColor','jpeg')
    u=f'https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi?SERVICE=WMS&REQUEST=GetMap&VERSION=1.1.1&LAYERS={L}&STYLES=&SRS=EPSG:4326&BBOX={b}&WIDTH={W}&HEIGHT={H}&TIME={t}&FORMAT=image/{f}'
    for q in range(3):
        try: r=urllib.request.urlopen(u,timeout=60).read(); im=Image.open(io.BytesIO(r)).convert('RGB'); break
        except Exception as x: im=Image.new('RGB',(W,max(H,40)),'red'); print(k,t,str(x)[:100])
    ImageDraw.Draw(im).text((4,4),t,fill='yellow'); return k,t,im
J=[(k,t) for k,L in CAND.items() for t in L]
with cf.ThreadPoolExecutor(4) as ex: R=list(ex.map(one,J))
for k in CAND:
    I=[im for q,t,im in R if q==k]; h=I[0].height; c=Image.new('RGB',(424*4,(h+4)*2)); [c.paste(im,(424*(i%4),(h+4)*(i//4))) for i,im in enumerate(I)]; c.save(f'/tmp/o/{k}.jpg',quality=80)
for z in ('MODIS_Terra_CorrectedReflectance_TrueColor/default/2025-08-20/GoogleMapsCompatible_Level9/5/11/20.jpg','MODIS_Terra_L3_NDVI_Monthly/default/2025-08-01/GoogleMapsCompatible_Level7/5/11/20.png'):
    try: r=urllib.request.urlopen('https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/'+z,timeout=60); print(z,r.status,r.headers.get('access-control-allow-origin'),len(r.read()))
    except Exception as x: print(z,x)

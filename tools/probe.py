import urllib.request, urllib.parse, re, datetime as dt, json
B='https://s3.r1.cloud.eumetsat.int/openradar-24h/'
for dd in (1,0):
    d=dt.datetime.utcnow()-dt.timedelta(days=dd); pre=f'{d:%Y/%m/%d}/OPERA/COMP/'
    t=urllib.request.urlopen(B+f'?list-type=2&prefix={pre}&max-keys=1000',timeout=60).read().decode()
    K=re.findall(r'<Key>([^<]*)</Key>',t); r=[k for k in K if '@RATE.h5' in k]; z=[k for k in K if '@DBZH.h5' in k]
    print(pre,'RATE',len(r), r[:1], r[-1:], 'DBZH', len(z), z[-1:], flush=True)
now=dt.datetime.utcnow()
u='https://api.meteogate.eu/eu-eumetnet-weather-radar/collections/observations/locations/0-20010-0-OPERA?'+urllib.parse.urlencode({'datetime':f'{now-dt.timedelta(hours=2):%Y-%m-%dT%H:%MZ}/{now:%Y-%m-%dT%H:%MZ}','standard_name':'RATE','format':'ODIM'})
try:
    r=urllib.request.urlopen(u,timeout=60); b=r.read(); print('API', r.status, dict(r.headers).get('x-ratelimit-remaining'), b[:1500].decode('utf-8','replace'))
except Exception as e: print('API err', e, getattr(e,'read',lambda:b'')()[:500])

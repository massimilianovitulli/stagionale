import urllib.request, urllib.parse, json, re, time, datetime as dt
print('PROBE-NAV')
def get(u, data=None, to=60, h={}):
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,data=data,headers={'User-Agent':'foreclime.com (weather app, info on site)',**h}),timeout=to); return r.status,r.headers.get('content-type'),r.read()
    except Exception as e: return 0,repr(e)[:150],b''
def show(n,u,k=500,**a):
    s,c,b=get(u,**a); print('##',n,s,c,len(b)); print(b[:k].decode('utf8','replace').replace('\n',' ')); return b
for q,n in (('node[highway=speed_camera](area.a);','camere IT'),('way[highway=construction](area.a);','costruzione IT')):
    s,c,b=get('https://overpass-api.de/api/interpreter',data=urllib.parse.urlencode({'data':f'[out:json][timeout:170];area["ISO3166-1"=IT][admin_level=2]->.a;{q}out center tags;'}).encode(),to=200)
    try:
        E=json.loads(b)['elements']; print('##',n,len(E)); print(json.dumps(E[:4])[:900]); import collections; print(collections.Counter(k for e in E for k in e.get('tags',{})).most_common(20))
    except Exception as e: print(n,s,c,b[:300])
    time.sleep(5)
show('odh ann','https://tourism.api.opendatahub.com/v1/Announcement?pagenumber=1&pagesize=3&active=true',1800)
show('odh events a22','https://mobility.api.opendatahub.com/v2/flat,event/*?limit=3',1800)
show('odh origins','https://mobility.api.opendatahub.com/v2/flat,event/*?limit=0&select=evorigin&distinct=true',600)
show('velox mit','https://velox.mit.gov.it/dispositivi',300)
b=show('cciss','https://www.cciss.it/',300); print(sorted(set(re.findall(rb'(?:href|src)="([^"]+)"',b)))[:40])
show('cciss nap','https://www.cciss.it/nap/mmtis/public/catalog/statistics',300)
show('bologna','https://opendata.comune.bologna.it/api/explore/v2.1/catalog/datasets?search=cantieri&limit=5&select=dataset_id,metas',900)
show('milano','https://dati.comune.milano.it/api/3/action/package_search?q=cantieri&rows=5',500)
show('roma','https://dati.comune.roma.it/catalog/api/3/action/package_search?q=cantieri&rows=5',500)
show('autobahn','https://verkehr.autobahn.de/o/autobahn/A8/services/roadworks',700)
show('bison','http://tipi.bison-fute.gouv.fr/bison-fute-ouvert/publicationsDIR/Evenementiel-DIR/grt/RRN/content.xml',500)
show('dgt','https://nap.dgt.es/datex2/v3/dgt/SituationPublication/datex2_v36.xml',500)
show('osrm steps','https://routing.openstreetmap.de/routed-car/route/v1/driving/16.6,40.67;16.55,40.72?steps=true&overview=false&annotations=maxspeed',900)
# long range
d=dt.datetime.utcnow()-dt.timedelta(days=1); D=d.strftime('%Y%m%d')
for p in (f'{D}/00z/',f'{D}/00z/ifs/',f'{D}/00z/ifs/0p1/oper/',f'{D}/00z/ifs/0p25/oper/',f'{D}/00z/ifs/0p25/enfo/',f'{D}/00z/aifs-ens/'):
    s,c,b=get('https://data.ecmwf.int/forecasts/'+p); L=re.findall(rb'href="([^"]+)"',b); print('##ec',p,s,len(L),[x.decode().split('/')[-1] or x.decode() for x in L][:6],[x.decode().split('/')[-1] for x in L][-6:])
for bk,pf in (('noaa-gefs-pds',f'gefs.{D}/00/atmos/pgrb2ap5/geavg.t00z.pgrb2a.0p50.f8'),('noaa-nws-sfsbeta-pds',''),('noaa-sfs-pds',''),('noaa-oar-sfsdev-pds',''),('noaa-ufs-sfs-pds',''),('ecmwf-forecasts',f'{D}/00z/')):
    s,c,b=get(f'https://{bk}.s3.amazonaws.com/?list-type=2&delimiter=/&max-keys=40&prefix={pf}'); print('##s3',bk,s,c,re.findall(rb'<(?:Key|Prefix)>([^<]+)<',b)[:14])
b=show('sfs','https://registry.opendata.aws/?search=sfs',50)
show('sfs page','https://vlab.noaa.gov/web/osti-modeling/sfs-beta',100); 
b=get('https://vlab.noaa.gov/web/osti-modeling/sfs-beta')[2]; print(set(re.findall(rb'https?://[^"\s<]*(?:amazonaws|nodd|noaa-[a-z\-]*)[^"\s<]*',b)))

import subprocess,sys,urllib.request,json
def g(u,n=700):
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Foreclime/1.0 (github.com/massimilianovitulli/stagionale)'}),timeout=60); b=r.read(); print('\n##',r.status,len(b),u[:170]); print(b[:n].decode('utf8','replace')); return b
    except Exception as e: print('\n## NO',repr(e)[:200],u[:170])
b=g("https://www.pegelonline.wsv.de/webservices/rest-api/v2/stations.json?includeTimeseries=true&includeCurrentMeasurement=true",100)
if b: print([(x['shortname'],x['water']['shortname'],round(x.get('latitude',0),2),[(t['shortname'],t['currentMeasurement'].get('value'),t['currentMeasurement'].get('stateMnwMhw')) for t in x['timeseries'] if t['shortname'] in 'WQ' and 'currentMeasurement' in t]) for x in json.loads(b) if x['water']['shortname'] in('ELBE','MAIN','RHEIN','DONAU')])
b=g("https://www.dati.lombardia.it/resource/nf78-nj6b.json?tipologia=Livello%20Idrometrico&$limit=400",10)
if b: print([(x['idsensore'],x['nomestazione'],x['lat'][:6],x['lng'][:6],x['storico']) for x in json.loads(b)])
b=g("https://www.dati.lombardia.it/resource/nf78-nj6b.json?tipologia=Portata%20fiume&$limit=400",10)
if b: print([(x['idsensore'],x['nomestazione'],x['lat'][:6],x['lng'][:6],x['storico']) for x in json.loads(b)])
g("https://www.dati.lombardia.it/resource/647i-nhxk.json?idsensore=8394&$order=data%20DESC&$limit=3",500)
g("https://environment.data.gov.uk/flood-monitoring/id/stations?riverName=River%20Thames&parameter=flow&_limit=50",1500)
g("https://www.hydrodaten.admin.ch/web-hydro-maps/hydro_sensor_pq.geojson",1800)
g("https://danepubliczne.imgw.pl/api/data/hydro",900)
g("https://waterservices.usgs.gov/nwis/iv/?format=json&sites=07010000&parameterCd=00060",300)
g("https://gis.lfrz.gv.at/wmsgw/?key=a64a0c9c9a692ed7041482cb6f03a40a&service=WFS&version=1.0.0&request=GetFeature&typename=inspire:pegelaktuell&outputFormat=json&maxFeatures=3",1200)
r=subprocess.run([sys.executable,'-u','tools/fiumi_linee.py','/tmp/o/fiumi_linee.json'],capture_output=True,text=True,env={**__import__('os').environ,'SECONDI':'240'});print(r.stdout[-9000:],r.stderr[-1500:])

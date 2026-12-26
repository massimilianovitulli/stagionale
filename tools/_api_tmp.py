import urllib.request,json,time,traceback
def g(u,n=700,h=None):
    try:
        t=time.time(); r=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Foreclime/1.0 (github.com/massimilianovitulli/stagionale)','Origin':'https://foreclime.com',**(h or {})}),timeout=60); b=r.read(); print('\n##',r.status,len(b),round(time.time()-t,1),'CORS',r.headers.get('access-control-allow-origin'),u[:170]); print(b[:n].decode('utf8','replace')); return b
    except Exception as e: print('\n## NO',repr(e)[:200],u[:170])
ms=int(time.time()*1000)//900000*900000
b=g(f'https://allertameteo.regione.emilia-romagna.it/o/api/allerta/get-sensor-values-no-time?variabile=254,0,0/1,-,-,-/B13215&time={ms-1800000}',900)
if b:
    try: j=json.loads(b); print(len(j),[ (x.get('nomestaz'),x.get('value'),x.get('soglia1'),x.get('soglia2'),x.get('soglia3'),x.get('lat'),x.get('lon')) for x in j if isinstance(x,dict)][:400])
    except Exception: traceback.print_exc()
g('https://webgis.arpa.piemonte.it/ags/rest/services/meteorologia_clima?f=json',3000)
b=g('https://webgis.arpa.piemonte.it/ags/rest/services/meteorologia_clima/TR_idrometri/MapServer?f=json',1500)
g('https://utility.arpa.piemonte.it/meteoidro/stazione_meteorologica/?format=json',800)
g('https://utility.arpa.piemonte.it/meteoidro/',800)
g("https://www.dati.lombardia.it/resource/nf78-nj6b.json?$select=tipologia,count(*)&$group=tipologia",1500)
g("https://www.dati.lombardia.it/resource/nf78-nj6b.json?tipologia=Livello%20Idrometrico&$limit=400",1500)
g("https://www.dati.lombardia.it/resource/647i-nhxk.json?$select=max(data),count(*)",400)
g("https://hubeau.eaufrance.fr/api/v2/hydrometrie/observations_tr?code_entite=F700000103&grandeur_hydro=Q&size=2",900)
g("https://hubeau.eaufrance.fr/api/v2/hydrometrie/referentiel/stations?libelle_cours_eau=Rh%C3%B4ne&en_service=true&format=json&size=60&fields=code_station,libelle_station,longitude_station,latitude_station",3000)
b=g("https://www.pegelonline.wsv.de/webservices/rest-api/v2/stations.json?includeTimeseries=true&includeCurrentMeasurement=true&waters=ELBE",900)
if b: print([(x['shortname'],x['km'],round(x['latitude'],2),[(t['shortname'],t['currentMeasurement'].get('value'),t['currentMeasurement'].get('stateMnwMhw'),t['currentMeasurement'].get('stateNswHsw')) for t in x['timeseries'] if t['shortname'] in 'WQ' and 'currentMeasurement' in t]) for x in json.loads(b)])
g("https://environment.data.gov.uk/flood-monitoring/id/stations?riverName=River%20Thames&parameter=flow&_limit=50",1500)
g("https://www.hydrodaten.admin.ch/web-hydro-maps/hydro_sensor_pq.geojson",1500)
g("https://api.existenz.ch/apiv1/hydro/latest?locations=2289&parameters=flow",900)
b=g("https://danepubliczne.imgw.pl/api/data/hydro",900)
g("https://waterservices.usgs.gov/nwis/iv/?format=json&sites=07010000&parameterCd=00060",600)
g("https://ows.eumetnet.eu",50)
g("https://hydro.chmi.cz/hppsoldv/hpps_prfdyn.php",200)
g("https://ehyd.gv.at/eHYD/AreaSelection/owf_current?type=csv",400)
g("https://gis.lfrz.gv.at/wmsgw/?key=a64a0c9c9a692ed7041482cb6f03a40a&service=WFS&version=1.0.0&request=GetFeature&typename=inspire:pegelaktuell&outputFormat=json&maxFeatures=3",900)

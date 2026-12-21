import urllib.request, json, datetime as dt, re
def g(u): return urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Foreclime/1.0'}),timeout=90).read()
now=dt.datetime.utcnow()
b=g(f'https://opendata.fmi.fi/wfs?service=WFS&version=2.0.0&request=getFeature&storedquery_id=fmi::observations::weather::multipointcoverage&bbox=19,59,32,71&parameters=t2m,ws_10min,wg_10min&starttime={(now-dt.timedelta(minutes=20)):%Y-%m-%dT%H:%M:00Z}').decode()
for tag in ('gml:posList','gmlcov:positions','gml:doubleOrNilReasonTupleList'):
    i=b.find('<'+tag); print(tag, b[i:i+400].replace('\n',' '))
i=b.find('<target:Location'); print(b[i:i+900].replace('\n',' '))
b=g('https://meteo.arso.gov.si/uploads/probase/www/observ/surface/text/sl/observationAms_si_latest.xml').decode()
i=b.find('<metData>'); print('ARSO', re.sub(r'\s+',' ',b[i:i+3000]))
j=json.loads(g('https://opendata-download-warnings.smhi.se/ibww/api/version/1/warning.json'))
w=[x for x in j if x['event']['code'] not in ('WATER_SHORTAGE','FIRE_RISK')][:1] or j[:1]
print('SMHI', json.dumps(w)[:1500])
j=json.loads(g('https://opendata-download-metobs.smhi.se/api/version/1.0/parameter/1/station-set/all/period/latest-hour/data.json'))
print('SMHIOBS', json.dumps(j['station'][:2])[:700], len(j['station']))
j=json.loads(g('https://api.met.no/weatherapi/metalerts/2.0/current.json'))
print('METNO', json.dumps(j['features'][0]['properties'])[:1500], len(j['features']))

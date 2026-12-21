import urllib.request, urllib.parse, re, datetime as dt, json
now=dt.datetime.utcnow()
u='https://api.meteogate.eu/eu-eumetnet-weather-radar/collections/observations/locations/0-20010-0-OPERA?'+urllib.parse.urlencode({'datetime':f'{now-dt.timedelta(minutes=50):%Y-%m-%dT%H:%MZ}/{now:%Y-%m-%dT%H:%MZ}','standard_name':'RATE','format':'ODIM'})
j=json.loads(urllib.request.urlopen(u,timeout=60).read())
print(json.dumps(j.get('links'))[:3000])
for k in j: print('KEY',k)
u2=u+'&f=GeoJSON'
try: print('GEOJSON', urllib.request.urlopen(u2,timeout=60).read()[:2500].decode())
except Exception as e: print('e',e)

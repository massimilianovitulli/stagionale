import urllib.request, json, re, datetime as dt
UA={'User-Agent':'SeasonWeatherz/1.0 (github.com/massimilianovitulli/stagionale)'}
def g(u, n=600):
    try:
        b=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=60).read(); print('OK',u,len(b)); return b
    except Exception as e: print('ERR',u,str(e)[:120])
d=dt.datetime.utcnow().strftime('%Y%m%d')
for u in [f'https://data.ecmwf.int/forecasts/{d}/00z/ifs/0p25/enfo/', f'https://data.ecmwf.int/forecasts/{d}/00z/ifs/0p25/oper/', f'https://data.ecmwf.int/forecasts/{d}/00z/aifs-single/0p25/oper/']:
    b=g(u)
    if b: print([x for x in re.findall(r'href="([^"]+)"', b.decode()) if 'tf' in x or 'bufr' in x][:10])
b=g('https://www.nhc.noaa.gov/CurrentStorms.json')
if b: print(b[:400])
b=g('https://www.gdacs.org/gdacsapi/api/events/geteventlist/SEARCH?eventlist=TC&alertlevel=Green;Orange;Red&fromdate='+(dt.date.today()-dt.timedelta(days=5)).isoformat())
if b:
    j=json.loads(b); print([ (f['properties'].get('name'), f['properties'].get('eventid'), f['properties'].get('alertlevel'), f['properties'].get('fromdate')) for f in j.get('features',[])][:15])
    if j.get('features'): print(json.dumps(j['features'][0]['properties'])[:1500])

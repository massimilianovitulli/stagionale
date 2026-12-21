import urllib.request, re, datetime as dt
def g(u, n=600):
    try:
        b=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Foreclime/1.0'}),timeout=60).read(); t=b[:n].decode('utf-8','replace'); print('OK',u,len(b)); print('   ',re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',t))[:n]); return b
    except Exception as e: print('NO',u,str(e)[:80])
now=dt.datetime.utcnow()
for u in ['https://dd.weather.gc.ca/','https://dd.weather.gc.ca/today/','https://dd.weather.gc.ca/today/radar/','https://dd.weather.gc.ca/radar/','https://dd.weather.gc.ca/today/radar/DPQPE/GeoTIFF/','https://dd.weather.gc.ca/radar/DPQPE/GeoTIFF/',
          'https://dd.weather.gc.ca/today/observations/swob-ml/','https://dd.weather.gc.ca/observations/swob-ml/latest/','https://dd.weather.gc.ca/today/alerts/cap/','https://dd.weather.gc.ca/alerts/cap/',
          'https://dd.weather.gc.ca/today/model_hrdps/continental/2.5km/','https://dd.weather.gc.ca/model_hrdps/continental/2.5km/',
          'https://api.weather.gc.ca/collections?f=json','https://api.avalanche.ca/forecasts/en/products','https://api.weather.gc.ca/collections/swob-realtime/items?f=json&limit=2']:
    g(u,500)

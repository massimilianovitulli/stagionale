import subprocess, urllib.request, json, time
U='https://api.weather.gc.ca/collections/weather-alerts/items?f=json&limit=3'
for ua in ('curl/8.5.0','Mozilla/5.0'):
    t=time.time()
    try: b=urllib.request.urlopen(urllib.request.Request(U,headers={'User-Agent':ua}),timeout=25).read(); print('urllib',ua,'OK',len(b),round(time.time()-t,1))
    except Exception as e: print('urllib',ua,'NO',e,round(time.time()-t,1))
b=subprocess.run(['curl','-4','-s','-m','60',U],capture_output=True).stdout; print('curl',len(b))
j=json.loads(b); print(j.get('numberMatched'))
for f in j['features'][:2]: print(json.dumps(f['properties'])[:1500])
b=subprocess.run(['curl','-4','-s','-m','60','https://api.weather.gc.ca/collections/swob-realtime/items?f=json&limit=1&sortby=-date_tm-value'],capture_output=True).stdout
p=json.loads(b)['features'][0]['properties']; print(sorted(k for k in p if not k.endswith(('-uom','-qa'))))

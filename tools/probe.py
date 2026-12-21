import socket, urllib.request, json
_g = socket.getaddrinfo
socket.getaddrinfo = lambda *a, **k: [r for r in _g(*a, **k) if r[0] == socket.AF_INET] or _g(*a, **k)
j = json.loads(urllib.request.urlopen('https://api.weather.gc.ca/collections/weather-alerts/items?f=json&limit=3', timeout=60).read())
print(j.get('numberMatched'), j.get('numberReturned'))
for f in j['features'][:2]: print(json.dumps({k: v for k, v in f['properties'].items()})[:1500])
j = json.loads(urllib.request.urlopen('https://api.weather.gc.ca/collections/swob-realtime/items?f=json&limit=1&sortby=-date_tm-value', timeout=60).read())
p = j['features'][0]['properties']; print(sorted(k for k in p if not k.endswith(('-uom', '-qa')))[:200])

"""One-off: Overpass endpoints and Waymarked Trails API from a server."""
import urllib.request, urllib.parse, json, time
q = '[out:json][timeout:25];relation["route"="hiking"](around:3000,46.6125,12.2953);out tags 40;'
for u in ['https://overpass-api.de/api/interpreter', 'https://overpass.private.coffee/api/interpreter', 'https://maps.mail.ru/osm/tools/overpass/api/interpreter', 'https://overpass.kumi.systems/api/interpreter']:
    t = time.time()
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, data=('data=' + urllib.parse.quote(q)).encode(), headers={'Content-Type': 'application/x-www-form-urlencoded', 'User-Agent': 'SeasonWeatherz/1.0'}), timeout=60).read()
        j = json.loads(r); print('OK', u, len(j['elements']), round(time.time() - t, 1), [e['tags'].get('name') for e in j['elements'][:4]])
    except Exception as e: print('ERR', u, round(time.time() - t, 1), str(e)[:150], getattr(e, 'read', lambda: b'')()[:150])
for u in ['https://hiking.waymarkedtrails.org/api/v1/list/by_area?bbox=12.25,46.58,12.34,46.64&limit=20', 'https://hiking.waymarkedtrails.org/api/v1/list/search?query=Auronzo&limit=5']:
    try: r = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'SeasonWeatherz/1.0'}), timeout=60); print('OK', u, dict(r.headers).get('Access-Control-Allow-Origin'), r.read()[:600])
    except Exception as e: print('ERR', u, str(e)[:150])

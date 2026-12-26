import urllib.request,json,sys
o={}
for u in ('https://routing.openstreetmap.de/routed-foot/route/v1/driving/16.6000,40.6700;16.6150,40.6650?overview=full&geometries=geojson','https://routing.openstreetmap.de/routed-bike/route/v1/driving/9.19,45.4642;9.27,45.58?overview=full&geometries=geojson&alternatives=2','https://a.tile.opentopomap.org/14/8947/6187.png'):
    try: r=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Foreclime/1.0','Origin':'https://foreclime.com'}),timeout=30); b=r.read(); o[u]=[r.status,r.headers.get('access-control-allow-origin'),len(b),b[:300].decode('latin1')]+([[x['distance'],x['duration'],len(x['geometry']['coordinates'])] for x in json.loads(b)['routes']] if b[:1]==b'{' else [])
    except Exception as e: o[u]=repr(e)
print(o); json.dump(o,open(sys.argv[1],'w'))

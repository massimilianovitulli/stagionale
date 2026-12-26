import json,urllib.request,time
def post(u,b,h={}):
    r=urllib.request.Request(u,data=json.dumps(b).encode(),headers={'Content-Type':'application/json','Origin':'https://foreclime.com','User-Agent':'Mozilla/5.0 Foreclime/1.0 (+https://foreclime.com)',**h}); x=urllib.request.urlopen(r,timeout=60); return x.headers.get('access-control-allow-origin'),json.loads(x.read())
def dec(s,p=1e6):
    o=[];i=a=b=0
    while i<len(s):
        v=[]
        for _ in 0,1:
            r=k=0
            while 1:
                c=ord(s[i])-63;i+=1;r|=(c&31)<<k;k+=5
                if c<32: break
            v.append(~(r>>1) if r&1 else r>>1)
        a+=v[0];b+=v[1];o.append((a/p,b/p))
    return o
V='https://valhalla1.openstreetmap.de/'
W={'Bari-Monopoli':[(41.125,16.872),(40.953,17.296)],'Milano-Pavia':[(45.449,9.177),(45.188,9.158)],'Matera citta':[(40.6667,16.6043),(40.65,16.61)]}
T={'strada':('bicycle',dict(bicycle_type='Road',use_roads=.8,use_hills=.5,avoid_bad_surfaces=.9)),'ciclabili':('bicycle',dict(bicycle_type='Hybrid',use_roads=.0,use_hills=.3,avoid_bad_surfaces=.5)),'sterrato':('bicycle',dict(bicycle_type='Mountain',use_roads=.0,use_hills=.5,avoid_bad_surfaces=0)),'piedi':('pedestrian',dict(use_tracks=.2,walkway_factor=.8)),'sentieri':('pedestrian',dict(use_tracks=1,walkway_factor=.6,use_hills=.6,max_hiking_difficulty=3))}
for n,p in W.items():
    for t,(c,o) in T.items():
        if c=='pedestrian' and n!='Matera citta': continue
        try:
            cors,j=post(V+'route',dict(locations=[dict(lat=a,lon=b) for a,b in p],costing=c,costing_options={c:o},alternates=1,units='kilometers',directions_type='none')); time.sleep(1.2)
            L=j['trip']['legs'][0]; s=L['shape']; print(n,t,'cors',cors,'km',round(j['trip']['summary']['length'],1),'h',round(j['trip']['summary']['time']/3600,2),'alt',len(j.get('alternates',[])),end=' ')
            c2,k=post(V+'trace_attributes',dict(encoded_polyline=s,costing=c,costing_options={c:o},shape_match='edge_walk',filters=dict(attributes=['edge.surface','edge.length','edge.use','edge.cycle_lane','edge.road_class','edge.unpaved','edge.bicycle_network'],action='include'))); time.sleep(1.2)
            S={};U={};Q={}
            for e in k['edges']: S[e.get('surface')]=S.get(e.get('surface'),0)+e['length'];U[e.get('use')]=U.get(e.get('use'),0)+e['length'];Q[e.get('cycle_lane')]=Q.get(e.get('cycle_lane'),0)+e['length']
            f=lambda d:{a:round(b,1) for a,b in sorted(d.items(),key=lambda t:-t[1])}; print('cors2',c2,f(S),f(U),f(Q),f({'r_'+str(x):sum(e['length'] for e in k['edges'] if e.get('road_class')==x) for x in {e.get('road_class') for e in k['edges']}}))
        except urllib.error.HTTPError as e: print(n,t,'ERR',e.code,e.read()[:200])
        except Exception as e: print(n,t,'ERR',repr(e)[:200])
r=urllib.request.Request(V+'route',method='OPTIONS',headers={'Origin':'https://foreclime.com','Access-Control-Request-Method':'POST','Access-Control-Request-Headers':'content-type'})
try: x=urllib.request.urlopen(r,timeout=30); print('preflight',x.status,dict(x.headers))
except Exception as e: print('preflight',repr(e)[:200])
import urllib.parse
q=dict(locations=[dict(lat=a,lon=b) for a,b in W['Matera citta']],costing='pedestrian'); x=urllib.request.urlopen(urllib.request.Request(V+'route?json='+urllib.parse.quote(json.dumps(q)),headers={'Origin':'https://foreclime.com','User-Agent':'Foreclime/1.0'}),timeout=30); print('GET',x.status,x.headers.get('access-control-allow-origin'))

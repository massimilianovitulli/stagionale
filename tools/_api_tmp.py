import urllib.request, urllib.parse, json, collections
print('PROBE-TUTOR')
def over(q):
    for h in ('https://overpass-api.de/api/interpreter','https://overpass.private.coffee/api/interpreter'):
        try: return json.loads(urllib.request.urlopen(urllib.request.Request(h,data=urllib.parse.urlencode({'data':q}).encode(),headers={'User-Agent':'foreclime.com (weather app)'}),timeout=250).read())['elements']
        except Exception as e: print(h,repr(e)[:120])
    return []
A='[out:json][timeout:220];area["ISO3166-1"=IT][admin_level=2]->.a;'
E=over(A+'relation[type=enforcement](area.a);out body;'); print(len(E),collections.Counter(e['tags'].get('enforcement') for e in E))
R=[e for e in E if e['tags'].get('enforcement')=='average_speed']; print(len(R),collections.Counter(m['role']+':'+m['type'] for e in R for m in e['members']))
for e in R[:6]: print(e['tags'],[(m['role'],m['type'],m['ref']) for m in e['members']][:8])
N=over(A+'relation[type=enforcement][enforcement=average_speed](area.a);node(r);out;'); print('nodi',len(N),collections.Counter(n.get('tags',{}).get('highway') for n in N))
P={n['id']:(n['lon'],n['lat']) for n in N}; import math
L=[]
for e in R:
    f=[P[m['ref']] for m in e['members'] if m['role']=='from' and m['ref'] in P]; t=[P[m['ref']] for m in e['members'] if m['role']=='to' and m['ref'] in P]; d=[P[m['ref']] for m in e['members'] if m['role']=='device' and m['ref'] in P]
    k=lambda a,b: math.hypot((a[0]-b[0])*82,(a[1]-b[1])*111); L.append((len(f),len(t),len(d),round(k(f[0],t[0]),1) if f and t else None))
print(collections.Counter(x[:3] for x in L).most_common(10)); print(sorted(x[3] for x in L if x[3])[:200])
C=over(A+'node[highway=speed_camera][~"."~"tutor|vergilius|media|average|section",i](area.a);out;'); print('nodi con tutor',len(C),[c['tags'] for c in C[:5]])

import subprocess,json,os,re,gzip,math,collections,urllib.request,urllib.parse,time
from shapely.geometry import shape,mapping
from shapely.ops import linemerge
sh=lambda c:print(c[:90],subprocess.run(c,shell=True,capture_output=True,text=True).stderr[-300:],flush=True)
os.makedirs('/tmp/o',exist_ok=True)
sh('curl -sL -o /tmp/it.pbf https://download.geofabrik.de/europe/italy-latest.osm.pbf; ls -la /tmp/it.pbf >&2')
sh('osmium tags-filter /tmp/it.pbf w/waterway=river,canal r/waterway=river w/natural=water r/natural=water -o /tmp/w.pbf --overwrite')
sh('osmium export /tmp/w.pbf -f geojsonseq -o /tmp/w.json --geometry-types=linestring,polygon --add-unique-id=type_id --overwrite; ls -la /tmp/w.json >&2')
R=collections.defaultdict(list); K=[]; c=collections.Counter()
for l in open('/tmp/w.json'):
    l=l.strip('\x1e\n ')
    if not l: continue
    f=json.loads(l); p=f['properties']; g=f['geometry']
    if g['type']=='LineString' and p.get('waterway')=='river' and p.get('name'): R[p['name']].append(g['coordinates'])
    elif 'olygon' in g['type'] and p.get('natural')=='water' and p.get('name') and p.get('water') not in ('river','canal','stream','wastewater','moat','fountain','ditch','lock'):
        s=shape(g); la=s.centroid.y; a=s.area*12392*math.cos(math.radians(la)); c[p.get('water')]+=1
        if a<.01: continue
        s=s.buffer(0).simplify(.0001 if a<1 else .0003); K.append({'id':f.get('id'),'t':{k:v for k,v in p.items() if k in('name','name:it','name:en','name:de','alt_name','water','ele','wikidata','wikipedia','maxdepth','depth','intermittent','reservoir_type','salt','operator')},'a':round(a,4),'g':mapping(s)})
print('acque',c.most_common(12),'laghi',len(K),'fiumi (nomi)',len(R))
O=[]
for n,L in R.items():
    m=linemerge([shape({'type':'LineString','coordinates':x}) for x in L if len(x)>1]); 
    for x in (m.geoms if m.geom_type=='MultiLineString' else [m]): O.append([n,[[round(a,5),round(b,5)] for a,b in x.simplify(.0008).coords]])
print('tratti',len(O))
gzip.open('/tmp/o/laghi.json.gz','wt').write(json.dumps(K,ensure_ascii=False)); gzip.open('/tmp/o/fiumi.json.gz','wt').write(json.dumps(O,ensure_ascii=False))
Q='''SELECT ?l ?lLabel ?a ?d ?v ?e ?m WHERE { ?l wdt:P31/wdt:P279* wd:%s ; wdt:P17 wd:Q38 . OPTIONAL{?l p:P2046/psn:P2046/wikibase:quantityAmount ?a} OPTIONAL{?l p:P4511/psn:P4511/wikibase:quantityAmount ?d} OPTIONAL{?l p:P2234/psn:P2234/wikibase:quantityAmount ?v} OPTIONAL{?l p:P2044/psn:P2044/wikibase:quantityAmount ?e} OPTIONAL{?l p:P4511/pq:P1480 ?m} SERVICE wikibase:label{bd:serviceParam wikibase:language "it,en".} }'''
W={}
def q(s):
    for k in range(3):
        try: return json.loads(urllib.request.urlopen(urllib.request.Request('https://query.wikidata.org/sparql?format=json&query='+urllib.parse.quote(s),headers={'User-Agent':'Foreclime/1.0 (https://foreclime.com)'}),timeout=90).read())['results']['bindings']
        except Exception as e: print('wd',repr(e)[:150]); time.sleep(10)
    return []
for t in ('Q23397','Q131681'):
    for b in q(Q%t): W.setdefault(b['l']['value'].split('/')[-1],{}).update({k:b[k]['value'] for k in b if k!='l'})
for p,n in (('P200','in'),('P201','out')):
    for b in q('SELECT ?l ?rLabel WHERE { {?l wdt:P31/wdt:P279* wd:Q23397} UNION {?l wdt:P31 wd:Q131681} ?l wdt:P17 wd:Q38 ; wdt:%s ?r . SERVICE wikibase:label{bd:serviceParam wikibase:language "it,en".} }'%p): W.setdefault(b['l']['value'].split('/')[-1],{}).setdefault(n,[]).append(b['rLabel']['value'])
print('wikidata',len(W),sum('d' in w for w in W.values()),sum('v' in w for w in W.values())); json.dump(W,open('/tmp/o/wd.json','w'),ensure_ascii=False)
sh('ls -la /tmp/o >&2')

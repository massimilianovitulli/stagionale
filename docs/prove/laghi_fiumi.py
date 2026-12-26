import json,gzip,re,math,numpy as np,collections
from shapely.geometry import shape,Point,LineString,MultiLineString
from shapely.strtree import STRtree
from shapely.ops import unary_union,linemerge
K=json.load(gzip.open('/tmp/axt/laghi.gz')); W=json.load(open('/tmp/axt/wd.json')); G=json.load(open('/tmp/axt/ora.json'))['s']
print(G[0]); print([ (g['n'],g['k'],round(g['la'],2),round(g['lo'],2),g.get('h')) for g in G if re.search(r'\blag|inva|diga|sirmione|salionze|sarnico|malgrate|idro\b|peschiera|maccagno|como\b|leggiuno|verbania|pallanza|trasimeno',g['n'],re.I)][:40])
Z=np.load('/tmp/dem_eu.npz')['z']; dem=lambda lo,la:int(Z[int(round((la-25)*100)),int(round((lo+35)*100))])
bad=re.compile(r'\b(fiume|torrente|canale|canal|naviglio|porto|darsena|fontana|depurat|peschiera|piscina|vasca|salin|cava|rio|roggia|fosso|allevamento|itticol|pesca sportiva|golf|bacino di carico|fontanile|vivaio|risaia|marina|zone? umid|palude)\b',re.I); good=re.compile(r'\b(lag|lac|see|weiher|laghett|stagno|laguna|invaso|bacino|jezero|speicher|staus|diga|valle)',re.I)
pv=json.load(open('/tmp/pubz/data/comuni.json')); print(type(pv),str(pv)[:200])
out=[];sk=collections.Counter()
for k in K:
    t=k['t'];n=(t.get('name:it') or t['name']).strip();w=t.get('water'); g=shape(k['g'])
    if t.get('intermittent')=='yes' and k['a']<1: sk['interm']+=1; continue
    if w in('basin','fishpond','harbour','stream_pool','thermal_puddle','oxbow') and not re.search(r'\blag',n,re.I): sk['tipo']+=1; continue
    if bad.search(n) and not re.search(r'^lag',n,re.I): sk['nome']+=1; continue
    if w not in('lake','reservoir','lagoon') and not good.search(n): sk['incerto']+=1; continue
    if k['a']<(.02 if w in('lake','reservoir') or re.search(r'^lag',n,re.I) else .05): sk['piccolo']+=1; continue
    out.append((k['a'],n,w,t,g))
print(len(out),sk); out.sort(key=lambda o:-o[0]); print([(o[1],o[0],o[2]) for o in out[:70]])
print('-----')
def enc(P):      # same coding as the river file: differences of 1e-4 degrees, lat then lon (see roVals)
    s='';a=b=0
    for x,y in P:
        X,Y=round(x*1e4),round(y*1e4)
        for d in (Y-b,X-a):
            v=~(d<<1) if d<0 else d<<1
            while v>=32: s+=chr((32|(v&31))+63); v>>=5
            s+=chr(v+63)
        a,b=X,Y
    return s
cx=np.array([[c[3],c[2]] for c in pv])
def prov(lo,la): d=((cx[:,0]-lo)*.72)**2+(cx[:,1]-la)**2; return pv[int(d.argmin())]
GI=[g for g in G if 6<g['lo']<19 and 35<g['la']<47.6]
L=[];seen={}
for a,n,w,t,g in out:
    n=re.split(r'\s+[-–/]\s+|/',n)[0].strip(); g=g if g.is_valid else g.buffer(0); P=max(g.geoms,key=lambda q:q.area) if g.geom_type=='MultiPolygon' else g; c=P.representative_point()
    if P.contains(P.centroid): c=P.centroid
    key=n.lower()
    if any(abs(c.x-x)<.03 and abs(c.y-y)<.03 for x,y in seen.get(key,[])): continue
    seen.setdefault(key,[]).append((c.x,c.y)); i=W.get(t.get('wikidata',''),{}); num=lambda v:float(re.sub(r'[^\d.]','',str(v)) or 0) if v else 0
    d=float(i['d']) if 'd' in i else num(t.get('maxdepth') or t.get('depth')); v=float(i['v'])/1e6 if 'v' in i else 0; e=num(t.get('ele')) or (float(i['e']) if 'e' in i else 0) or dem(c.x,c.y); de=dem(c.x,c.y)
    if abs(e-de)>120: e=de
    if d>430 or d<0: d=0
    if v and d and v>a*d: v=0                 # more than the area times the depth: wrong
    if v and v/a<.3: v=0
    o=P.simplify(.0006 if a>5 else .0003 if a>.3 else .0002) ; R=[list(o.exterior.coords)]+[list(r.coords) for r in o.interiors if abs(shape({'type':'Polygon','coordinates':[list(r.coords)]}).area)*12000*.7>.03]
    ci=prov(c.x,c.y); ty=2 if w=='lagoon' or re.search(r'lagun|stagno|^valle |sacca',n,re.I) else 1 if w=='reservoir' else 0
    L.append(dict(n=n,la=round(c.y,4),lo=round(c.x,4),a=round(a,3 if a<1 else 1),e=max(0,int(round(e))),d=round(d,1),v=round(v,2),i=[x for x in i.get('in',[]) if not re.match(r'Q\d',x)][:4],o=[x for x in i.get('out',[]) if not re.match(r'Q\d',x)][:2],t=ty,p=ci[1],c=ci[0],g=[enc(r) for r in R],P=P))
print(len(L)); 
for x in L[:30]: print({k:x[k] for k in 'n a e d v i o t p c'.split()})
# level gauges on the shore
for x in L:
    if x['a']<.5: continue
    b=x['P'].buffer(.0022)
    q=[g for g in GI if b.contains(Point(g['lo'],g['la'])) and g.get('h') is not None]
    if q: x['s']=[g['k'] for g in q][:3]; print(x['n'],[(g['n'],g['k'],g['h'],g.get('q')) for g in q])
# rivers and tributaries
F=json.load(gzip.open('/tmp/axt/fiumi.gz')); km=lambda c:sum(math.hypot((c[i+1][0]-c[i][0])*math.cos(math.radians(c[i][1])),c[i+1][1]-c[i][1])*111.2 for i in range(len(c)-1))
B=collections.defaultdict(list)
DE={'Eisack':'Isarco','Rienz':'Rienza','Talfer':'Talvera','Passer':'Passirio','Ahr':'Aurino','Falschauer':'Valsura','Etsch':'Adige','Gader':'Gadera','Rom':'Ram'}
def nn(n):
    q=[re.sub(r'^(fiume|torrente|f\.|t\.)\s+','',x.strip(),flags=re.I) for x in re.split(r'\s+[-–/]\s+|/',n)]; q=[x for x in q if x]
    if len(q)>1 and (q[0] in DE or q[0].endswith('bach')) and not q[1].endswith('bach'): q=q[1:]
    return DE.get(q[0],q[0]) if q else n
for n,c in F: B[nn(n)].append(c)
LB=[x['P'].buffer(.003) for x in L if x['a']>.3]; LT=STRtree(LB); touch=lambda u:{int(j) for j in LT.query(u) if LB[int(j)].intersects(u)}
riv=[]
for n,C in B.items():
    grp=[]
    for c in C:                       # pieces of one river: closer than 6 km to each other
        l=LineString(c); m=[g for g in grp if g[0].distance(l)<.055]; u=[l]+[q for g in m for q in g[1]]; grp=[g for g in grp if g not in m]+[(unary_union(u),u)]
    ch=True
    while ch and len(grp)>1:             # the same river on both sides of a lake
        ch=False
        for a in range(len(grp)):
            for b in range(a+1,len(grp)):
                if touch(grp[a][0])&touch(grp[b][0]): u=grp[a][1]+grp[b][1]; grp=[g for q,g in enumerate(grp) if q not in(a,b)]+[(unary_union(u),u)]; ch=True; break
            if ch: break
    for u,ls in grp: riv.append([n,sum(km(list(q.coords)) for q in ls),ls,u])
riv=[r for r in riv if r[1]>=5]; riv.sort(key=lambda r:-r[1]); T=STRtree([r[3] for r in riv]); D=json.load(open('/tmp/pubz/data/geo/fiumi.json')); print('fiumi',len(riv),sum(r[1] for r in riv))
par=[];lk=STRtree([x['P'] for x in L if x['a']>1]); big=[x for x in L if x['a']>1]
for i,(n,k,ls,u) in enumerate(riv):
    # mouth: an end (last vertex in the direction of the water) that touches a longer river or a lake
    best=None; bl=None
    ends=[q.coords[-1] for q in ls]
    for e in ends:
        p=Point(e)
        if min((q.distance(p) for q in ls if q.coords[-1]!=e),default=9)<.003: continue
        for j in T.query(p.buffer(.006)):
            if j!=i and riv[j][3].distance(p)<.004 and riv[j][0]!=n and riv[j][1]>k*.25 and (best is None or riv[j][1]>riv[best][1]): best=int(j)
        if bl is None:
            for j in lk.query(p.buffer(.004)):
                if big[j]['P'].distance(p)<.003 and not any(big[j]['P'].distance(Point(q.coords[0]))<.003 for q in ls if q.coords[-1]!=e): bl='L'+big[j]['n']; break
    par.append(best if best is not None else bl if k<90 else None)
print([ (riv[i][0],round(riv[i][1]),riv[par[i]][0] if isinstance(par[i],int) else par[i]) for i in range(70)])
for x in L:
    if x['a']<.3: continue
    b=x['P'].buffer(.002); I=[];O=[]
    for j in T.query(b):
        n,k,ls,u=riv[int(j)]
        if not u.intersects(b): continue
        cs=[q for q in ls if q.intersects(b)]; en=any(b.contains(Point(q.coords[-1])) and not b.contains(Point(q.coords[0])) for q in cs); st=any(b.contains(Point(q.coords[0])) and not b.contains(Point(q.coords[-1])) for q in cs); th=any(not b.contains(Point(q.coords[0])) and not b.contains(Point(q.coords[-1])) and q.intersection(x['P']).length>.004 for q in cs)
        if en or th: I.append((k,n))
        if st or th: O.append((k,n))
    f=lambda A,B:list(dict.fromkeys([n for _,n in sorted(A,reverse=True)]+[nn(b) for b in B]))
    x['o']=f(O,x['o'])[:2]; x['i']=[n for n in f(I,x['i']) if n not in ('Fucino',)][:4]
print([(x['n'],x['i'],x['o']) for x in L[:26]])
RO=[]
for i,(n,k,ls,u) in enumerate(riv):
    m=linemerge(ls) if len(ls)>1 else ls[0]; S=m.geoms if m.geom_type=='MultiLineString' else [m]; RO.append([n,round(k),par[i] if isinstance(par[i],int) else -1,par[i][1:] if isinstance(par[i],str) else 0,[enc(s.simplify(.0012).coords) for s in S if s.length>.01]])
json.dump([[x['n'],x['la'],x['lo'],x['a'],x['e'],x['d'],x['v'],list(dict.fromkeys(x['i'])),list(dict.fromkeys(x['o'])),x['t'],x['p'],x['c'],x.get('s',0),x['g']] for x in L],open('/tmp/pubz/data/geo/laghi_it.json','w'),ensure_ascii=False,separators=(',',':'))
json.dump(RO,open('/tmp/pubz/data/geo/fiumi_it.json','w'),ensure_ascii=False,separators=(',',':'))

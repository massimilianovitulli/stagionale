import sys,os,io,json,gzip,csv,re,math,time,datetime as dt,urllib.request,urllib.parse,unicodedata,numpy as np
sys.path.insert(0,'tools'); from PIL import Image
OUT='/tmp/o'; os.makedirs(OUT,exist_ok=True); UA={'User-Agent':'Foreclime/1.0 (+https://foreclime.com)'}
def get(u,data=None,h={}):
    for k in range(3):
        try: return urllib.request.urlopen(urllib.request.Request(u,headers={**UA,**h},data=data),timeout=170).read()
        except Exception as e: err=repr(e)[:150]; time.sleep(6)
    print('ERR',u[:90],err); return None
# --- 1) heights against Wikidata
def sq(q):
    r=get('https://query.wikidata.org/sparql',urllib.parse.urlencode(dict(query=q,format='json')).encode(),{'Accept':'application/sparql-results+json'}); return json.loads(r)['results']['bindings'] if r else []
pt=lambda s:[float(x) for x in re.search(r'Point\(([-\d.eE]+) ([-\d.eE]+)\)',s).groups()]
nm=lambda s:re.sub(r'[^a-z]','',unicodedata.normalize('NFD',s.lower()).encode('ascii','ignore').decode())
R=sq('SELECT ?l ?c ?e WHERE { ?s wdt:P635 ?i; wdt:P625 ?c; wdt:P2044 ?e; rdfs:label ?l. FILTER(lang(?l)="it") }'); print('wikidata comuni',len(R))
W=[(nm(b['l']['value']),*pt(b['c']['value'])[::-1],float(b['e']['value'])) for b in R if 'Point' in b['c']['value']]; D={}
for w in W: D.setdefault(w[0],[]).append(w)
C=json.load(open('data/comuni.json')); d=[]
for c in C:
    m=[w for w in D.get(nm(c[0]),[]) if abs(w[1]-c[2])<.1 and abs(w[2]-c[3])<.1]
    if m: d.append((c[4]-m[0][3],c[0],c[1],c[4],m[0][3],c[5]))
e=np.array([x[0] for x in d]); print('comuni confrontati',len(d),'mediana',np.median(e),'entro 20 m',round((abs(e)<=20).mean(),3),'entro 50',round((abs(e)<=50).mean(),3),'oltre 100',int((abs(e)>100).sum()))
print('i piu lontani tra i grandi',[x for x in sorted(d,key=lambda x:-abs(x[0])) if x[5]>30000][:40]); json.dump(d,open(OUT+'/com.json','w'),ensure_ascii=False)
R=sq('SELECT ?s ?c ?e ?p WHERE { ?s wdt:P1566 ?g; wdt:P1082 ?p; wdt:P2044 ?e; wdt:P625 ?c. FILTER(?p>250000) ?s wdt:P31/wdt:P279* wd:Q486972. }'); print('wikidata citta',len(R))
json.dump([(*pt(b['c']['value'])[::-1],float(b['e']['value']),float(b['p']['value'])) for b in R if 'Point' in b['c']['value']],open(OUT+'/wd.json','w'))
# --- 2) clouds and rain of the map "Adesso" against the airports
import adx,adx_world as aw
raw=get('https://aviationweather.gov/data/cache/metars.cache.csv.gz'); t=gzip.decompress(raw).decode('utf8','ignore'); i=t.index('raw_text,'); rows=list(csv.reader(io.StringIO(t[i:]))); H=rows[0]; print('metar',len(rows),H[:12],H[20:34])
RB='https://raw.githubusercontent.com/massimilianovitulli/stagionale/'
idx=json.loads(get(RB+'adxw/index.json?x=%d'%time.time())); print('adxw',idx['w'],idx['h'],[f['n'] for f in idx['frames']])
F=[f for f in idx['frames'] if not f.get('fc')][-3:]; P=[]
im={}
for f in F:
    a=Image.open(io.BytesIO(get(RB+f'adxw/W{f["n"]}.webp'))).convert('L'); c=Image.open(io.BytesIO(get(RB+f'adxw/C{f["n"]}.webp'))).convert('RGB'); im[f['n']]=(f['t']/1000,adx.dec(np.array(a)),np.array(c))
print('forme',{k:(v[1].shape,v[2].shape) for k,v in im.items()})
ML=float(aw.merc(aw.LA)); I={h:k for k,h in enumerate(H)}; sk=[k for k,h in enumerate(H) if h=='sky_cover']; sb=[k for k,h in enumerate(H) if h.startswith('cloud_base')]
O=dict(CLR=0,SKC=0,NSC=0,NCD=0,CAVOK=.1,FEW=.19,SCT=.44,BKN=.75,OVC=1,OVX=1)
for r in rows[1:]:
    try: la,lo=float(r[I['latitude']]),float(r[I['longitude']]); T=dt.datetime.fromisoformat(r[I['observation_time']].replace('Z','+00:00')).timestamp()
    except Exception: continue
    if abs(la)>75: continue
    k=min(im,key=lambda n:abs(im[n][0]-T)); 
    if abs(im[k][0]-T)>1500: continue
    A,CC=im[k][1],im[k][2]; y=(ML-float(aw.merc(la)))/(2*ML); x=(lo+180)/360; wy,wx=min(int(y*A.shape[0]),A.shape[0]-1),min(int(x*A.shape[1]),A.shape[1]-1); q=A[max(0,wy-1):wy+2,max(0,wx-1):wx+2]; c=CC[min(int(y*CC.shape[0]),CC.shape[0]-1),min(int(x*CC.shape[1]),CC.shape[1]-1)]/255
    s=[(O[r[a]],float(r[b] or 0)) for a,b in zip(sk,sb) if r[a] in O]; auto='AUTO' in r[0]; wx_=r[I['wx_string']]; 
    P.append((la,lo,float(A[wy,wx]),float(q.max()),*map(float,c),max([z[0] for z in s],default=-1),min([z[1] for z in s if z[0]>=.4],default=0),int(auto),wx_,r[0][:90],T))
json.dump(P,open(OUT+'/met.json','w')); print('punti',len(P))

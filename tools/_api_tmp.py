import sys,os,io,json,re,time,random,zipfile,unicodedata,math,urllib.request,urllib.parse,subprocess,shutil
OUT='/tmp/o'; os.makedirs(OUT,exist_ok=True); sys.stderr=sys.stdout; UA={'User-Agent':'Foreclime/1.0 (+https://foreclime.com)'}
r_=subprocess.run([sys.executable,'-u','tools/city_official.py',OUT],capture_output=True,text=True); print(r_.stdout[-5000:],r_.stderr[-800:])
for f in ('citta_eu','mondo','nordamerica','caraibi','giapponecorea','sudestasiatico','europa','comuni','quote'): shutil.copy(f'data/{f}.json',OUT)
def get(u,data=None,t=120):
    try: return urllib.request.urlopen(urllib.request.Request(u,headers=UA,data=data),timeout=t).read()
    except Exception as e: print('ERR',u[:110],repr(e)[:140]); return None
P='https://photon.komoot.io/api/?'
def ph(q,la=40.67,lo=16.6,n=12): time.sleep(1.1); r=get(P+urllib.parse.urlencode(dict(q=q,limit=n,lat=la,lon=lo)),t=40); return json.loads(r)['features'] if r else None
for q in ('Via Cesare Chiodi Milano','via cesare chiodi','Via Donnino dal Verme Milano','Via Edoardo Bonardi 3 Milano'):
    for f in ph(q) or []: p=f['properties']; print(q,'|',{k:p.get(k) for k in ('name','street','housenumber','city','district','locality','postcode','county','osm_value')},f['geometry']['coordinates'])
# independent list of the streets: the national archive (ANNCSU, Agenzia delle Entrate, CC BY 4.0)
S=[]
for u in ('https://anncsu.open.agenziaentrate.gov.it/age-inspire/opendata/anncsu/getds.php?STRAD_ITA','https://anncsu.open.agenziaentrate.gov.it/age-inspire/opendata/anncsu/getds.php?STRAD_LOMB'):
    r=get(u,t=400)
    if r and r[:2]==b'PK':
        z=zipfile.ZipFile(io.BytesIO(r)); n=z.namelist(); print(u[-10:],len(r),n[:4])
        for f in n:
            if not f.lower().endswith('.csv'): continue
            with z.open(f) as h:
                T=io.TextIOWrapper(h,encoding='utf8',errors='ignore'); H=next(T).strip().split(';'); print(H)
                for l in T: S.append(l.strip().split(';'))
        print('strade',len(S),S[:3]); break
nm=lambda s:re.sub(r'[^a-z0-9 ]',' ',unicodedata.normalize('NFD',s.lower()).encode('ascii','ignore').decode()).split()
C=json.load(open('data/comuni.json')); 
if S:
    L=[h.strip('"').upper() for h in H]; ic=next((i for i,h in enumerate(L) if 'COMUNE' in h and 'CODICE' in h),0); io_=next((i for i,h in enumerate(L) if h.startswith('ODONIMO') or 'ODONIMO' in h),3); print('colonne',ic,io_)
    r=get('https://www.istat.it/storage/codici-unita-amministrative/Elenco-comuni-italiani.csv'); cod={}
    if r:
        for l in r.decode('latin1').splitlines()[1:]:
            a=l.split(';')
            if len(a)>19: cod[a[4].strip()]=a[6].strip(); cod[a[19].strip()]=a[6].strip()
    print('codici',len(cod)); by={}
    for s in S:
        n=cod.get(s[ic].strip('"')) or cod.get(s[ic].strip('"').zfill(6))
        if n: by.setdefault(n,[]).append(s[io_].strip('"'))
    print('comuni con strade',len(by)); random.seed(5); pop={c[0]:c for c in C}; J=[]
    for n,k in (('Milano',60),('Roma',40),('Matera',30),('Bari',25),('Torino',25),('Napoli',25),('Corsico',10),('Altamura',15)):
        J+=[(n,x) for x in random.sample(by.get(n,[]),min(k,len(by.get(n,[]))))]
    sm=[n for n in by if n in pop and pop[n][5]<15000]; J+=[(n,random.choice(by[n])) for n in random.sample(sm,90)]; ok={}; miss=[]
    for n,x in J:
        F=ph(f'{x.title()} {n}'); 
        if F is None: continue
        c=pop.get(n); w=[t for t in nm(x) if len(t)>2 and t not in('via','viale','piazza','corso','vicolo','strada','largo','contrada','delle','della','dei','del','dal','localita','piazzale','traversa')]
        def good(f): p=f['properties']; g=f['geometry']['coordinates']; t=set(nm((p.get('name')or'')+' '+(p.get('street')or''))); return all(q in t for q in w[-1:]) and (sum(q in t for q in w)>=max(1,len(w)-1)) and (not c or math.hypot(g[1]-c[2],(g[0]-c[3])*.75)*111<14)
        k=next((i for i,f in enumerate(F) if good(f)),None); g=n if n in('Milano','Roma','Matera','Bari','Torino','Napoli','Corsico','Altamura') else 'piccoli'; a=ok.setdefault(g,[0,0,0,0]); a[0]+=1; a[1]+=k is not None and k<1; a[2]+=k is not None
        if k is not None: cy=F[k]['properties'].get('city'); a[3]+=cy==n
        else: miss.append((n,x))
    print('cercati / primo / nei 12 / comune giusto',ok); print('mancanti',miss)
    # the missing ones with a second engine
    b=0
    for n,x in miss[:60]:
        time.sleep(1.2); r=get('https://nominatim.openstreetmap.org/search?'+urllib.parse.urlencode(dict(q=f'{x}, {n}, Italia',format='jsonv2',limit=3)),t=40); q=json.loads(r) if r else []; h=[z['display_name'][:70] for z in q if z.get('category')=='highway']; b+=bool(h); print(n,x,h[:1])
    print('trovati dal secondo',b,'su',len(miss[:60]))

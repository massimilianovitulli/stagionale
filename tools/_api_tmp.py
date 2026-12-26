import urllib.request,urllib.parse,json,time,re,subprocess,sys,os,collections
UA={'User-Agent':'Foreclime/1.0 (github.com/massimilianovitulli/stagionale)'}
def g(u,n=500,to=60):
    try: r=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=to); b=r.read(); (n and print('\n##',r.status,len(b),u[:200])); print(b[:n].decode('utf8','replace')) if n else 0; return b
    except Exception as e: print('\n## NO',repr(e)[:160],u[:200])
# alert levels of the Veneto stations
S=re.findall(r'<IDSTAZ>(\d+)</IDSTAZ>.*?<TIPOSTAZ>(\w+)</TIPOSTAZ>.*?<LINKSTAZ>([^<]+)<',g('https://meteo.arpa.veneto.it/meteo/dati_meteo/xml/stazioni_idro.xml',0).decode('latin1'),re.S); T={}; print(len(S))
for i,(a,t,l) in enumerate(S):
    b=g('https://meteo.arpa.veneto.it/meteo/dati_meteo/xml/'+l,0); time.sleep(.4)
    if not b: continue
    x=b.decode('latin1')
    if i==0: print(x[:1500]); 
    for q in re.findall(r'<SENSORE>.*?</SENSORE>',x,re.S):
        G=[re.search(f'<GUARDIA{k}>([^<]*)<',q) for k in (1,2,3)]
        if 'LIVIDRO' in q.upper() and all(G) and all(m.group(1).strip() for m in G):
            v=[float(m.group(1).replace(',','.')) for m in G]
            if v[0]<v[1]<=v[2]: T[a]=v; break
print('soglie Veneto',len(T),list(T.items())[:6]); os.makedirs('/tmp/o',exist_ok=True); json.dump(T,open('/tmp/o/soglie_ve.json','w'),separators=(',',':')); json.dump(T,open('data/geo/soglie_ve.json','w'))
b=g('https://dati.trentino.it/api/3/action/package_show?id=rilevamento-sensori-idrometrici-livello',0)
if b:
    r=json.loads(b)['result']; print(r.get('license_id'),r.get('metadata_modified'),[(x['name'],x['format'],x['url']) for x in r['resources']][:12])
    for x in r['resources'][:3]: g(x['url'],700)
r=subprocess.run([sys.executable,'-u','tools/idrometri.py','/tmp/o/idro'],capture_output=True,text=True);print(r.stdout[-5000:],r.stderr[-2500:])
J=json.load(open('/tmp/o/idro/ora.json'))['s']
for c in ('bs','sc','cl','ca','pu','ml','um','lz','bz','lg','pm','ve'):
    Q=[s for s in J if s['k'][:2]==c]; print(c,len(Q),'soglie',sum('th' in s for s in Q),[(s['n'],s['h'],s.get('r')) for s in Q][:70 if c in('bs','sc') else 12])

import urllib.request,urllib.parse,json,time,collections
UA={'User-Agent':'Foreclime/1.0 (github.com/massimilianovitulli/stagionale)'}
def g(u,n=500,to=90):
    t=time.time()
    try: r=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=to); b=r.read(); print('\n##',r.status,len(b),round(time.time()-t,1),u[:230]); print(b[:n].decode('utf8','replace')); return b
    except urllib.error.HTTPError as e: print('\n## NO',e.code,e.read()[:200],u[:230])
    except Exception as e: print('\n## NO',repr(e)[:160],round(time.time()-t,1),u[:230])
M='https://meteohub.agenziaitaliameteo.it/api/'
b=g(M+'datasets',10); N=[]
if b:
    for d in json.loads(b):
        if d.get('category')=='OBS': N.append(d['id']); print(d['id'],'|',d.get('name'),'|',d.get('attribution'),'|',d.get('license'),'|',d.get('attribution_description'),'|',d.get('is_public'))
now=time.time(); f=lambda s:time.strftime('%Y-%m-%d %H:%M',time.gmtime(s))
def obs(net,extra=''):
    q=f'reftime: >={f(now-3*3600)},<={f(now)};product:B13215;license:CCBY_COMPLIANT'
    return M+'observations?'+urllib.parse.urlencode({'networks':net,'q':q})+extra
for n in [x for x in N if x.startswith('dpcn') or x in('sir-toscana','open-trentino','simnbo','simnpr','spdsra','marefe')]:
    b=g(obs(n),0,120)
    if not b: continue
    try:
        j=json.loads(b); D=j.get('data',j) if isinstance(j,dict) else j; L=[]
        for s in D:
            for p in s.get('prod',[]):
                if p['var']=='B13215' and p['val']: v=p['val'][-1]; L.append((v['ref'],v['val'],p['lev'],s['stat']['lat'],s['stat']['lon'],[x.get('val') for x in s['stat'].get('details',[])][:1]))
        print(n,'stazioni',len(L),'ultimo',max(x[0] for x in L) if L else None,L[:3])
    except Exception as e: print('ERR',repr(e),b[:300])
P='https://utility.arpa.piemonte.it/api_realtime/'
b=g(P+'openapi.json',10)
if b: print([(k,list(v), [p['name'] for p in list(v.values())[0].get('parameters',[])]) for k,v in json.loads(b)['paths'].items()])
g('https://www.arpa.veneto.it/api/risorse/data-meteo/xml/Ultime48ore.xml',900)
g('https://api.arpa.veneto.it/REST/v1/meteo_meteogrammilivello',900)
g('https://meteo.arpa.veneto.it/meteo/dati_meteo/xml/stazioni_idro.xml',700)
g('https://api.arcgis.com',1)

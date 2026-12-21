import urllib.request, json, datetime as dt
def g(u,t=120):
    return urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Foreclime/1.0'}),timeout=t).read()
now=dt.datetime.now(dt.timezone.utc).isoformat()
for c in ['france','spain','netherlands','belgium','poland','czechia','greece','croatia','denmark','italy','switzerland','united-kingdom','romania','bulgaria','hungary','slovakia','serbia','lithuania','latvia','estonia','luxembourg','malta','cyprus','iceland','ireland','montenegro','north-macedonia','bosnia-herzegovina','moldova','israel','ukraine','slovenia']:
    try:
        b=g(f'https://feeds.meteoalarm.org/api/v1/warnings/feeds-{c}'); W=json.loads(b).get('warnings',[])
        act=[w for w in W if any(i.get('expires','')>now for i in w['alert'].get('info',[]))]
        poly=sum(1 for w in act for i in w['alert'].get('info',[])[:1] for a in i.get('area',[]) if a.get('polygon'))
        geo=[gc.get('valueName') for w in act[:3] for i in w['alert'].get('info',[])[:1] for a in i.get('area',[])[:1] for gc in a.get('geocode',[])]
        print('OK',c,round(len(b)/1e6,1),'MB tot',len(W),'attivi',len(act),'con poligono',poly,set(geo),flush=True)
    except Exception as e: print('NO',c,str(e)[:60],flush=True)
for u in ['https://feeds.meteoalarm.org/api/v1/geocodes','https://feeds.meteoalarm.org/api/v1/geocodes/','https://meteoalarm.org/api/v1/geocodes','https://feeds.meteoalarm.org/geocodes','https://www.meteoalarm.org/en/live/page/terms-and-conditions']:
    try: b=g(u,60); print('GEO OK',u,len(b),b[:300])
    except Exception as e: print('GEO NO',u,str(e)[:60])

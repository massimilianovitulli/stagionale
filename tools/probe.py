import urllib.request, json, re, datetime as dt, html
def g(u,t=120): return urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Foreclime/1.0'}),timeout=t).read()
t=g('https://www.meteoalarm.org/en/live/page/terms-and-conditions').decode('utf-8','replace')
txt=re.sub(r'<[^>]+>',' ',t); txt=html.unescape(re.sub(r'\s+',' ',txt))
for k in ('redistribut','commercial','attribution','licen','reuse','re-use','register'):
    for m in list(re.finditer(k,txt,re.I))[:3]: print('TERMS',k,'::',txt[max(0,m.start()-250):m.start()+300])
now=dt.datetime.now(dt.timezone.utc).isoformat()
for c in ['italy','spain','poland','greece','croatia','denmark','slovakia','serbia','netherlands','bosnia-herzegovina','latvia','lithuania','montenegro','france','hungary','bulgaria']:
    W=json.loads(g(f'https://feeds.meteoalarm.org/api/v1/warnings/feeds-{c}')).get('warnings',[])
    A=set()
    for w in W:
        for i in w['alert'].get('info',[])[:1]:
            for a in i.get('area',[]): A.add((a.get('areaDesc'), tuple((x.get('valueName'),x.get('value')) for x in a.get('geocode',[]))))
    print('AREAS',c,len(A),list(A)[:6])

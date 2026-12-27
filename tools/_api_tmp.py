import urllib.request, urllib.parse, json, re, datetime as dt, html
print('PROBE-NAV2')
def get(u, data=None, to=60, h={}):
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,data=data,headers={'User-Agent':'foreclime.com (weather app, info on site)',**h}),timeout=to); return r.status,r.headers.get('content-type'),r.read()
    except urllib.error.HTTPError as e: return e.code,str(e)[:100],e.read()[:600]
    except Exception as e: return 0,repr(e)[:150],b''
def show(n,u,k=500,**a):
    s,c,b=get(u,**a); print('##',n,s,c,len(b)); print(b[:k].decode('utf8','replace').replace('\n',' ')); return b
b=get('https://www.cciss.it/')[2].decode('utf8','replace')
A=[(re.sub(r'<[^>]+>|\s+',' ',t).strip(),html.unescape(u)) for u,t in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>',b,re.S)]
print([a for a in A if re.search('rss|legal|nap|priva|copyr|traffic|cantier|dati|mapp',(a[0]+a[1]).lower())][:40])
for u in ('https://www.cciss.it/note-legali','https://www.cciss.it/web/cciss/note-legali','https://www.cciss.it/copyright','https://www.cciss.it/rss','https://www.cciss.it/web/cciss/rss','https://www.cciss.it/web/cciss/nap','https://www.cciss.it/nap'):
    s,c,x=get(u); t=re.sub(r'\s+',' ',re.sub(r'<script.*?</script>|<style.*?</style>|<[^>]+>',' ',x.decode('utf8','replace'),flags=re.S)); i=max(0,t.lower().find('legal')); print('##',u,s,c,len(x),t[i:i+900])
for u in set(html.unescape(q) for q in re.findall(r'https?://[^"\'\s<>]*(?:rss|xml|kml|json)[^"\'\s<>]*',b)): show('feed',u,500)
s,c,x=get('https://opendata.comune.bologna.it/api/explore/v2.1/catalog/datasets?'+urllib.parse.urlencode({'where':'search("cantieri")','limit':8,'select':'dataset_id,metas'}))
try: print([(d['dataset_id'],d['metas']['default'].get('license'),d['metas']['default'].get('modified'),d['metas']['default'].get('records_count')) for d in json.loads(x)['results']])
except Exception as e: print(s,x[:300])
now=dt.datetime.utcnow().strftime('%Y-%m-%d')
show('bz now','https://mobility.api.opendatahub.com/v2/flat,event/*?limit=2&origin=PROVINCE_BZ&where=evend.gt.'+now,700)
for so in ('a22','trafficevents','roadworks'): show('ann '+so,f'https://tourism.api.opendatahub.com/v1/Announcement?pagesize=2&active=true&source={so}',700)
s,c,x=get('https://tourism.api.opendatahub.com/v1/Announcement?pagesize=1000&active=true')
try:
    import collections; J=json.loads(x); print(J['TotalResults'],collections.Counter((i['_Meta']['Source']) for i in J['Items']),collections.Counter(str(i.get('TagIds')) for i in J['Items']).most_common(12))
except Exception as e: print(repr(e))
h={'Origin':'https://foreclime.com','Referer':'https://foreclime.com/','User-Agent':'Mozilla/5.0'}
for u in ('https://routing.openstreetmap.de/routed-car/route/v1/driving/16.6,40.67;16.55,40.72?steps=true&overview=false','https://router.project-osrm.org/route/v1/driving/16.6,40.67;16.55,40.72?steps=true&overview=false'): show('osrm',u,1300,h=h)
show('valhalla','https://valhalla1.openstreetmap.de/route?json='+urllib.parse.quote(json.dumps({'locations':[{'lat':40.67,'lon':16.6},{'lat':40.72,'lon':16.55}],'costing':'auto','language':'it-IT','units':'kilometers'})),1800,h=h)
D=(dt.datetime.utcnow()-dt.timedelta(days=1)).strftime('%Y%m%d')
for p in ('ifs/0p1/oper/','ifs/0p25/oper/','ifs/0p25/enfo/','aifs-ens/0p25/enfo/','aifs-single/0p25/oper/','ifs/0p25/waef/'):
    s,c,x=get(f'https://data.ecmwf.int/forecasts/{D}/00z/'+p); S=sorted(set(int(q) for q in re.findall(rb'-(\d+)h-',x))); print('##ec',p,s,len(S),S[:3],S[-6:],set(re.findall(rb'h-([a-z\-]+)\.grib2',x)))
B='https://noaa-oar-sfsdev-pds.s3.amazonaws.com/?list-type=2&delimiter=/&max-keys=60&prefix='
for pf in ('experiments/beta3/','experiments/beta3/forecast/','experiments/beta3/forecast/202612/','experiments/beta3/forecast/202612/cpcics/','experiments/beta3/reforecast/12/'):
    s,c,x=get(B+pf); L=[q.decode() for q in re.findall(rb'<Prefix>([^<]+)<',x)][1:]+[q.decode() for q in re.findall(rb'<Key>([^<]+)<',x)]; print('##sfs',pf,L[:25])

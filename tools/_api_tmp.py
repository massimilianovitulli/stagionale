import urllib.request,urllib.parse,json,time
UA={'User-Agent':'Foreclime/1.0 (github.com/massimilianovitulli/stagionale)'}
def g(u,n=500,to=60):
    try: r=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=to); b=r.read(); print('\n##',r.status,len(b),u[:300]); print(b[:n].decode('utf8','replace')); return b
    except urllib.error.HTTPError as e: print('\n## NO',e.code,e.read()[:200],u[:230])
    except Exception as e: print('\n## NO',repr(e)[:160],u[:230])
g('https://aviationweather.gov/api/data/metar?ids=HTZA,HTDA,HTTG,HKMO,HTPE&format=raw&hours=9',3500)
g('https://aviationweather.gov/api/data/taf?ids=HTZA&format=raw',800)
V='latitude=-5.726&longitude=39.298&timezone=UTC&past_days=1&forecast_days=2'
b=g('https://api.open-meteo.com/v1/forecast?'+V+'&current=temperature_2m,precipitation,rain,showers,weather_code,cloud_cover&hourly=precipitation,weather_code,precipitation_probability,cloud_cover,cape',600)
if b:
    h=json.loads(b)['hourly']; print([(t[8:13],p,c,pp,cl) for t,p,c,pp,cl in zip(h['time'],h['precipitation'],h['weather_code'],h['precipitation_probability'],h['cloud_cover'])][24:66])
b=g('https://api.open-meteo.com/v1/forecast?'+V+'&hourly=precipitation&models=ecmwf_ifs025,ecmwf_ifs,gfs_seamless,icon_seamless,ukmo_seamless,meteofrance_seamless,gem_seamless,jma_seamless',10)
if b:
    h=json.loads(b)['hourly']
    for k in h:
        if k!='time': print(k[14:],[x for x in h[k][28:60]])
b=g('https://ensemble-api.open-meteo.com/v1/ensemble?'+V.replace('past_days=1&','')+'&hourly=precipitation&models=ecmwf_ifs025',10)
if b:
    h=json.loads(b)['hourly']; K=[k for k in h if k!='time']; print('ens >0.2mm %',[(h['time'][i][11:13],round(100*sum((h[k][i] or 0)>.2 for k in K)/len(K))) for i in range(6,30)])
now=time.time(); f=lambda s:time.strftime('%Y-%m-%d %H:%M',time.gmtime(s)); M='https://meteohub.agenziaitaliameteo.it/api/observations?'
for n,hh in (('dpcn-sardegna',23),('sir-toscana',23),('open-trentino',23),('arpafvg',23)):
    b=g(M+urllib.parse.urlencode({'networks':n,'q':f'reftime: >={f(now-hh*3600)},<={f(now)};product:B13215;license:CCBY_COMPLIANT'}),200)
g('https://utility.arpa.piemonte.it/api_realtime/pie_anag',1500); g('https://utility.arpa.piemonte.it/api_realtime/status',500)
g('https://webgis.arpa.piemonte.it/server/rest/services/meteorologia_clima/TR_idrometri/MapServer?f=json',1500)
g('https://webgis.arpa.piemonte.it/server/rest/services/meteorologia_clima/TR_idrometri/MapServer/4/query?where=1%3D1&outFields=*&f=json&resultRecordCount=400&outSR=4326',1500)
g('https://dati.trentino.it/api/3/action/package_search?q=idrometric&rows=8',2500)
g('https://dati.trentino.it/api/3/action/package_show?id=rilevamento-sensori-idrometrici-livello',2500)
g('https://meteo.arpa.veneto.it/meteo/dati_meteo/xml/stazioni_idro.xml',3500)
g('https://centrofunzionale.regione.basilicata.it/it/sensoriTempoReale.php?st=I',800)

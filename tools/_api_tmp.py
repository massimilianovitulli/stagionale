import json,urllib.request,sys
C={'tromso':(69.6489,18.9551,10),'matera':(40.6664,16.6043,401),'milano':(45.4643,9.1895,120),'tokyo':(35.6895,139.6917,40),'oslo':(59.9127,10.7461,23),'reykjavik':(64.1355,-21.8954,20)}
o={}
for k,(la,lo,e) in C.items():
    q=f'latitude={la}&longitude={lo}&elevation={e}&timezone=auto'; g=lambda u: json.loads(urllib.request.urlopen(u,timeout=90).read())
    o[k]={'p':[la,lo,e],'ens':g(f'https://ensemble-api.open-meteo.com/v1/ensemble?{q}&daily=temperature_2m_max,temperature_2m_min,precipitation_sum,snowfall_sum&forecast_days=20&models=ecmwf_ifs025_ensemble,ecmwf_aifs025_ensemble,ncep_gefs05,gem_global'),
     'fc':g(f'https://api.open-meteo.com/v1/forecast?{q}&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,precipitation_probability_max,snowfall_sum,wind_gusts_10m_max,sunrise,sunset&current=temperature_2m,weather_code&forecast_days=16'),
     'det':g(f'https://api.open-meteo.com/v1/forecast?{q}&daily=temperature_2m_max,temperature_2m_min,precipitation_sum,snowfall_sum&forecast_days=16&models=best_match,icon_seamless,ecmwf_ifs025,ecmwf_ifs,ecmwf_aifs025_single,gfs_seamless,gem_seamless,ukmo_seamless,meteofrance_seamless')}
    print(k,len(json.dumps(o[k]['ens'])),[x for x in o[k]['ens']['daily']][1:3])
json.dump(o,open('/tmp/o/real.json','w'))

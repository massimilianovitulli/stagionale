import urllib.request, json
D='2026-12-21'
ids=['CH','AT-02','AT-03','AT-04','AT-05','AT-06','AT-07','AT-08','DE-BY','IT-21','IT-23','IT-25','IT-32-BZ','IT-32-TN','IT-34','IT-36','IT-57','IT-MeteoMont','FR','SI','AD','ES','ES-CT','ES-CT-L','GB','NO','SE','FI','PL','SK','CZ','AT','IT']
for i in ids:
    u=f'https://static.avalanche.report/eaws_bulletins/{D}/{D}-{i}.json'
    try:
        j=json.loads(urllib.request.urlopen(u,timeout=30).read()); B=j.get('bulletins',[])
        regs=sum(len(b.get('regions',[])) for b in B); dr=[d.get('mainValue') for b in B for d in b.get('dangerRatings',[])]
        print('OK',i,len(B),'regioni',regs,'esempio',[r.get('regionID') for r in B[0].get('regions',[])][:3] if B else '', set(dr), B[0].get('lang') if B else '', B[0].get('source') if B else '', flush=True)
    except Exception as e: print('NO',i,str(e)[:60],flush=True)
for u in ['https://regions.avalanches.org/micro-regions.geojson','https://raw.githubusercontent.com/eaws/eaws-regions/master/public/micro-regions/AT-07_micro-regions.geojson.json','https://static.avalanche.report/eaws-regions/micro-regions.geojson']:
    try: b=urllib.request.urlopen(u,timeout=60).read(); print('GEO OK',u,len(b))
    except Exception as e: print('GEO NO',u,str(e)[:60])

import urllib.request, json
UA={'User-Agent':'SeasonWeatherz/1.0'}
u='https://www.gdacs.org/gdacsapi/api/polygons/getgeometry?eventtype=TC&eventid=1001353&episodeid=1'
L=json.loads(urllib.request.urlopen(urllib.request.Request('https://www.gdacs.org/gdacsapi/api/events/geteventlist/SEARCH?eventlist=TC&alertlevel=Green;Orange;Red&fromdate=2026-12-10',headers=UA)).read())
for f in L['features']:
    p=f['properties']; u=p['url']['geometry']; print(p['eventname'], u)
    G=json.loads(urllib.request.urlopen(urllib.request.Request(u,headers=UA)).read())
    seen={}
    for g in G['features']:
        k=(g['geometry']['type'], g['properties'].get('Class'), g['properties'].get('polygonlabel'))
        seen.setdefault(k,0); seen[k]+=1
        if seen[k]==1: print(k, {a:b for a,b in g['properties'].items() if a not in ('url','htmldescription','description','icon','iconoverall','affectedcountries')})
    print(seen)
    break

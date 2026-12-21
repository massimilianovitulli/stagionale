import subprocess, json, re, collections
def cu(u, a='Foreclime/1.0 (github.com/massimilianovitulli/stagionale)'): return subprocess.run(['curl','-4','-s','-L','-m','120','-A',a,'-H','Accept: application/geo+json',u],capture_output=True).stdout
d=json.loads(cu('https://api.weather.gov/alerts/active?status=actual'))
F=d['features']; print('ALERTS',len(F),'con geometria',sum(1 for f in F if f.get('geometry')), len(json.dumps(d))//1024,'kB')
p=F[0]['properties']; print('KEYS',list(p)); print('ES',{k:p[k] for k in ('event','severity','urgency','certainty','headline','areaDesc','onset','expires','ends','senderName','messageType')}, p['geocode'], p['affectedZones'][:3])
print('EVENTI',collections.Counter(f['properties']['event'] for f in F).most_common(25))
print('SEV',collections.Counter(f['properties']['severity'] for f in F))
for pg in ['https://www.weather.gov/gis/PublicZones','https://www.weather.gov/gis/Counties','https://www.weather.gov/gis/MarineZones']:
    t=cu(pg,'Mozilla/5.0').decode('utf8','ignore'); print('ZIP',pg,re.findall(r'href="([^"]+\.zip)"',t)[:6])

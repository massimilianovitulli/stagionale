import urllib.request, json, time, socket, collections, re, os
import numpy as np
def get(u, to=90):
    for k in range(3):
        try: return urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'foreclime.com (weather app, info on site)'}),timeout=to).read()
        except Exception as e: err=e; time.sleep(3)
    print('ERR',u[:110],repr(err)[:140]); return b''
g=json.load(open('data/geo/'+[f for f in os.listdir('data/geo') if 'countr' in f or 'nazioni' in f or 'paesi' in f][0])) if [f for f in os.listdir('data/geo') if 'countr' in f or 'nazioni' in f or 'paesi' in f] else None
print(sorted(os.listdir('data/geo'))[:60])
# rough outline of mainland China (lon, lat), good enough to count
P=[(73.6,39.5),(80,42),(80,45),(83,47),(87,49),(91,47),(91,45),(96,42.7),(105,41.6),(110,42.7),(112,45),(116,46.5),(116,49.8),(120,53),(126,53),(131,47.7),(135,48.4),(131,44),(130.5,42.6),(126,41.5),(124.3,40),(121.3,38.7),(122.8,37),(122,30),(120,26),(117,23.4),(113.9,22.55),(110,20.2),(108.5,18.2),(107.8,21.6),(105.3,23.2),(101.5,21.2),(98.8,24),(97.5,28.3),(92,27.7),(88.8,27.4),(81,30.2),(78.7,31.5),(78,35.5),(74.8,37.2)]
def inn(x,y):
    c=False; j=len(P)-1
    for i in range(len(P)):
        (a,b),(d,e)=P[i],P[j]
        if (b>y)!=(e>y) and x<(d-a)*(y-b)/(e-b)+a: c=not c
        j=i
    return c
# Sensor.Community
try:
    D=json.loads(get('https://data.sensor.community/static/v2/data.temp.min.json')); S={}
    for d in D:
        l=d['location']; x,y=float(l['longitude'] or 0),float(l['latitude'] or 0)
        S[l['id']]=(x,y,l.get('country'),l.get('indoor'),{v['value_type']:v['value'] for v in d['sensordatavalues']})
    C=[s for s in S.values() if inn(s[0],s[1])]; print('Sensor.Community luoghi',len(S),'Cina',len(C),'all aperto',sum(1 for s in C if not s[3]),collections.Counter(s[2] for s in C)); print(C[:12])
except Exception as e: print('sc',repr(e))
# openSenseMap
try:
    B=json.loads(get('https://api.opensensemap.org/boxes?bbox=73,18,135,54&minimal=true&exposure=outdoor',150)); now=time.time(); C=[]
    for b in B:
        q=(b.get('currentLocation') or {}).get('coordinates') or b.get('loc',[{}])[0].get('geometry',{}).get('coordinates'); t=b.get('lastMeasurementAt') or b.get('updatedAt') or ''
        if q and inn(q[0],q[1]): C.append((round(q[0],2),round(q[1],2),t[:10]))
    print('openSenseMap riquadro',len(B),'Cina',len(C),'vive da 7 giorni',sum(c[2]>=time.strftime('%Y-%m-%d',time.gmtime(now-7*86400)) for c in C),C[:15])
except Exception as e: print('osm',repr(e))
# CWOP: weather packets of the amateur network (APRS-IS, read only), 6 minutes
for srv in ('cwop.aprs.net','rotate.aprs2.net'):
    try:
        s=socket.create_connection((srv,14580),timeout=20); s.sendall(b'user N0CALL pass -1 vers foreclime-test 0.1 filter r/35/105/2600 t/w\r\n'); s.settimeout(15); t0=time.time(); buf=b''; 
        while time.time()-t0<360:
            try: z=s.recv(65536)
            except socket.timeout: continue
            if not z: break
            buf+=z
        L=[l for l in buf.decode('latin1').splitlines() if not l.startswith('#')]; st={}
        for l in L:
            m=re.search(r'(\d\d)(\d\d\.\d\d)([NS]).(\d\d\d)(\d\d\.\d\d)([EW])',l)
            if m and re.search(r't-?\d\d',l): y=(int(m[1])+float(m[2])/60)*(1 if m[3]=='N' else -1); x=(int(m[4])+float(m[5])/60)*(1 if m[6]=='E' else -1); st[l.split('>')[0]]=(round(x,2),round(y,2))
        C={k:v for k,v in st.items() if inn(*v)}; print(srv,'pacchetti',len(L),'stazioni meteo nel raggio',len(st),'Cina',len(C),list(C.items())[:25])
    except Exception as e: print(srv,repr(e)[:160])

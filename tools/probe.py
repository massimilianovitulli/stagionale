import urllib.request, re, ssl
H={'User-Agent':'Mozilla/5.0 Foreclime probe'}
def g(u, t=40):
    try: r=urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=t); return r.read().decode('utf8','replace')
    except Exception as e: return 'ERR '+str(e)
b=g('https://cloud.arpa.puglia.it/Meteo?id_station=1&year=2026&month=12'); L=b.strip().split('\n'); print('month param', len(L), L[-1][:200])
ok=[]
for i in range(1,80):
    b=g(f'https://cloud.arpa.puglia.it/Meteo?id_station={i}&year=2026&month=12',20)
    if not b.startswith('ERR') and b.count('\n')>1:
        last=b.strip().split('\n')[-1].split(','); ok.append((i,last[2],last[0],last[-2],last[-1]))
print('stations', len(ok)); [print(x) for x in ok]
h=g('https://centrofunzionale.regione.basilicata.it/it/')
print(sorted(set(re.findall(r'(?:href|src)="([^"]+)"',h)))[:80])
print(sorted(set(re.findall(r'["\']([^"\']+\.(?:php|json|xml|csv)[^"\']*)["\']',h)))[:60])

import urllib.request, re, ssl
H={'User-Agent':'Mozilla/5.0 Foreclime probe'}
ctx=ssl.create_default_context(); ctx.check_hostname=False; ctx.verify_mode=ssl.CERT_NONE
def g(u, t=40, c=None):
    try: r=urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=t,context=c); return r.read().decode('utf8','replace')
    except Exception as e: return 'ERR '+str(e)
for u in ['https://cfd.calabria.it/index.php/dati-stazioni/dati-tempo-reale','http://www.cfd.calabria.it/index.php/dati-stazioni/dati-tempo-reale']:
    h=g(u); print(u, h[:200].replace('\n',' '))
    if not h.startswith('ERR'):
        print(sorted(set(re.findall(r'["\']([^"\']*(?:DatiVari|tempo|reale|json|csv|xml|php\?)[^"\']*)["\']',h)))[:60])
h=g('https://www.cfd.calabria.it/index.php/dati-stazioni/dati-tempo-reale', c=ctx); print('noverify', h[:150].replace('\n',' '))
if not h.startswith('ERR'): print(sorted(set(re.findall(r'["\']([^"\']*(?:DatiVari|tempo|reale|json|csv|xml|php\?)[^"\']*)["\']',h)))[:60])

import urllib.request, re
U='https://opendata.dwd.de/weather/nwp/v1/m/icon-d2/p/'
def ls(u):
    t=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Foreclime/1.0'}),timeout=60).read().decode('utf8','replace')
    return [h for h in re.findall(r'href="([^"]+)"',t) if h!='../']
def walk(u,d):
    L=ls(u); print(u, len(L), L[:6], L[-2:], flush=True)
    if d==0: return
    dirs=[h for h in L if h.endswith('/')]
    for h in ([x for x in dirs if 'TOT_PREC' in x.upper()] or dirs[:1]): walk(u+h,d-1)
walk(U,5)

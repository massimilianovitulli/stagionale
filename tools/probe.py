import urllib.request, re
def g(u, t=60):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Foreclime/1.0'}), timeout=t) as r: return r.read()
    except Exception as e: print('ERR', u[-80:], e); return None
def ls(u): y = (g(u) or b'').decode(); L = [h for h in re.findall(r'href="([^"]+)"', y) if h != '../']; print('LS', u.split('/p/')[-1], L[:12]); return L
base = 'https://opendata.dwd.de/weather/nwp/v1/m/icon-eu/p/T/'
u = base + 'lvt1/'; L = ls(u)
for k in range(4):
    if not L: break
    u = u + L[0] if not L[0].startswith('http') else L[0]
    if '850' in ''.join(L): u = u.rsplit('/', 2)[0] + '/' + [x for x in L if '850' in x][0]
    L = ls(u)

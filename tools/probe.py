import urllib.request, re, io
def g(u, t=90):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Foreclime/1.0'}), timeout=t) as r: return r.read()
    except Exception as e: print('ERR', u[:100], e); return None
x = (g('https://view.eumetsat.int/geoserver/mtg_fd/li_afa/ows?service=WMS&request=GetCapabilities&version=1.3.0') or b'').decode('utf-8', 'replace')
i = x.find('<Name>li_afa</Name>'); blk = x[i-200:i+3000]
for m in re.findall(r'<Dimension[^>]*>[^<]{0,300}', blk): print('DIM', m[:400])
print('STYLE', re.findall(r'<Style>\s*<Name>([^<]+)', blk)[:5], re.findall(r'<Abstract>([^<]{0,300})', blk)[:1])
from PIL import Image
u = 'https://view.eumetsat.int/geoserver/ows?service=WMS&request=GetMap&version=1.3.0&layers=mtg_fd:li_afa&styles=&crs=EPSG:4326&bbox=30,-15,62,40&width=1100&height=640&format=image/png&transparent=true'
b = g(u)
if b:
    im = Image.open(io.BytesIO(b)).convert('RGBA'); px = im.getdata(); n = sum(1 for p in px if p[3] > 0)
    from collections import Counter
    print('IMG', im.size, 'pixel', n, Counter(p for p in px if p[3] > 0).most_common(8))

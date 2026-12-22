import urllib.request, re
def g(u, t=90):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Foreclime/1.0'}), timeout=t) as r: return r.read()
    except Exception as e: print('ERR', u[:100], e); return None
x = g('https://view.eumetsat.int/geoserver/ows?service=WMS&request=GetCapabilities&version=1.3.0') or b''
print('CAP', len(x))
for m in re.findall(rb'<Name>([^<]*(?:li|LI|light|Light)[^<]*)</Name>', x): print('LAYER', m)
x = g('https://view.eumetsat.int/geoserver/ows?service=WFS&request=GetCapabilities') or b''
for m in re.findall(rb'<Name>([^<]*(?:li_|LI|light)[^<]*)</Name>', x)[:20]: print('WFS', m)

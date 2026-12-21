import urllib.request, json, re
def g(u, n=900):
    try:
        b=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Foreclime/1.0 (github.com/massimilianovitulli/stagionale)'}),timeout=60).read(); print('OK',u[:100],len(b)); print('   ',re.sub(r'\s+',' ',b[:n].decode('utf-8','replace'))); return b
    except Exception as e: print('NO',u[:100],str(e)[:80])
b=g('https://alerts.fmi.fi/cap/feed/atom_en-GB.xml',1500)
if b:
    m=re.findall(r'<link[^>]*href="([^"]+\.xml)"',b.decode()); print('LINKS',m[:3])
    if m: g(m[0],2500)
j=g('https://www.meteoromania.ro/wp-json/meteoapi/v2/avertizari-generale',2500)
g('https://www.chmi.cz/files/portal/docs/meteo/om/zpravy/data/sivs_aktual.xml',600)
g('https://feeds.meteoalarm.org/api/v1/warnings/feeds-netherlands',300)

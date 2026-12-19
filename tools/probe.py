"""One-off: Toscana coordinates, Piemonte real time, Liguria fields."""
import urllib.request, re, json
UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36'
def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA}), timeout=60) as r:
            b = r.read(); print('OK', r.status, len(b), u[:140]); return b.decode('utf8', 'replace')
    except Exception as e: print('ERR', str(e)[:90], u[:140]); return ''
t = get('https://www.cfr.toscana.it/monitoraggio/stazioni.php?type=termo')
names = re.findall(r'(\w+)\[\d+\] = new Array\(', t); from collections import Counter; print('  TOS vars', Counter(names).most_common(12))
for v, _ in Counter(names).most_common(12):
    m = re.search(re.escape(v) + r'\[5\] = new Array\(([^)]*)\)', t); print('  ', v, m.group(1)[:200] if m else '')
i = t.find('43.'); print('  TOS coords?', re.findall(r'4[2-4]\.\d{3,}', t)[:6], re.findall(r'1[0-2]\.\d{4,}', t)[:6])
print('  TOS head', re.sub(r'\s+', ' ', t[:1500]))
x = get('https://dati.toscana.it/api/3/action/package_search?q=dump+stazioni+meteo&rows=3')
for r in re.findall(r'"url": ?"([^"]+)"', x)[:10]: print('  TOS res', r)
x = get('https://www.dati.gov.it/opendata/api/3/action/package_search?q=Meteo+3R+Piemonte&rows=10')
for tt, u in zip(re.findall(r'"title": ?"([^"]+)"', x)[:40], re.findall(r'"url": ?"([^"]+)"', x)[:40]): pass
print('  PIE titles', [z for z in re.findall(r'"title": ?"([^"]+)"', x) if '3R' in z or 'tempo reale' in z][:10])
print('  PIE urls', [z for z in re.findall(r'"url": ?"([^"]+)"', x) if 'arpa' in z][:12])
x = get('https://omirl.regione.liguria.it/Omirl/rest/stations/Termo'); j = json.loads(x); print('  LIG n', len(j), j[0])
for s in ('Vento', 'Raffica', 'Raffiche', 'Wind'):
    x = get('https://omirl.regione.liguria.it/Omirl/rest/stations/' + s); print('  LIG', s, x[:250])

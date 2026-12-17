"""Venice tide: forecast high/low tides (Comune di Venezia, Centro Previsioni e Segnalazioni Maree, open data) and the last 24 hours
measured at Punta della Salute. Writes <dir>/venezia.json. Levels in cm on the Punta Salute datum (ZMPS)."""
import sys, os, json, re, urllib.request
OUT = os.path.join(sys.argv[1] if len(sys.argv) > 1 else '.', 'venezia.json')
def get(u): return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'SeasonWeatherz/1.0'}), timeout=60).read().decode('utf8', 'replace')
fc = json.loads(get('https://dati.venezia.it/sites/default/files/dataset/opendata/previsione.json'))
ext = [{'t': r['DATA_ESTREMALE'][:16].replace(' ', 'T'), 'k': r['TIPO_ESTREMALE'], 'v': round(float(r['VALORE']))} for r in fc if r.get('VALORE') not in (None, '')]
issued = max(r['DATA_PREVISIONE'] for r in fc)[:16].replace(' ', 'T')
html = get('https://www.comune.venezia.it/sites/default/files/publicCPSM2/stazioni/temporeale/Punta_Salute.html')
rows = re.findall(r'<td>(\d{4}-\d\d-\d\d \d\d:\d\d):\d\d</td><td>(-?\d+\.\d+)</td>', html)
obs = [[t.replace(' ', 'T'), round(float(v) * 100)] for t, v in rows][-288:]
obs = [o for k, o in enumerate(obs) if k % 3 == 0 or k == len(obs) - 1]     # every 15 minutes
json.dump({'issued': issued, 'ext': sorted(ext, key=lambda e: e['t']), 'obs': obs}, open(OUT, 'w'), separators=(',', ':'))
print('Venezia: estremali', len(ext), '· osservazioni', len(obs), '· max previsto', max((e['v'] for e in ext), default=None), 'cm')

"""One-off: Campania one sensor in real time; Umbria count; Umbria gust variable."""
import urllib.request, json
UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36'
def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA}), timeout=40) as r: b = r.read(); print('OK', len(b), u[:170]); return b.decode('utf8', 'replace')
    except Exception as e: print('ERR', str(e)[:80], u[:170]); return ''
C = 'https://centrofunzionale.regione.campania.it/CentroFunzionalePortaleRest/rest/'
L = json.loads(get(C + 'utils/getAllTermometri'))['sensoriBeanList']; print('   CAM termometri', len(L), L[0])
for s in L[:2]:
    t = get(C + f'recuperodati/temporeale/{s["idSensore"]}'); print('   CAM1', t[:700])
    t = get(C + f'utils/getSensoreByIdAndTipo/{s["idSensore"]}/TERMOMETRO'); print('   CAM2', t[:400])
U = 'https://cfumbria.regione.umbria.it/o/api/allerta/get-sensor-values?variabile='
j = json.loads(get(U + '254,0,0/103,2000,-,-/B12101')); print('   UMB n', len(j), j[-1])
for v in ('254,0,0/103,10000,-,-/B11041', '254,0,0/103,10000,-,-/B11002', '205,0,0/103,10000,-,-/B11041'):
    x = get(U + v); print('   UMBg', v, x[:300])

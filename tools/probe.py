import json, urllib.request
def g(u, h=None):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=h or {'User-Agent': 'Foreclime/1.0'}), timeout=90) as r: return r.read()
    except Exception as e: print('ERR', u[:100], e); return None
lt = g('https://www.jma.go.jp/bosai/amedas/data/latest_time.txt'); print('JMA latest', lt)
tab = json.loads(g('https://www.jma.go.jp/bosai/amedas/const/amedastable.json')); k0 = next(iter(tab)); print('JMA tab', len(tab), k0, tab[k0])
import datetime as dt
t = dt.datetime.fromisoformat(lt.decode().strip()); m = json.loads(g(f'https://www.jma.go.jp/bosai/amedas/data/map/{t:%Y%m%d%H%M%S}.json')); k1 = next(iter(m)); print('JMA map', len(m), k1, m[k1])
print('JMA temp', sum(1 for v in m.values() if 'temp' in v))
a = g('https://www.jma.go.jp/bosai/warning/data/warning/130000.json'); print('JMA warn', (a or b'')[:600])
ar = json.loads(g('https://www.jma.go.jp/bosai/common/const/area.json') or b'{}'); print('JMA area keys', list(ar), {k: len(v) for k, v in ar.items()})
for u in ('https://apitempo.inmet.gov.br/estacao/dados/2026-12-22', 'https://apiprevmet3.inmet.gov.br/estacao/proxima/A001', 'https://apitempo.inmet.gov.br/estacoes/T'):
    x = g(u); print('INMET', u, (x or b'')[:300])
for u in ('https://www.bom.gov.au/fwo/IDN60901/IDN60901.94767.json', 'https://api.weather.bom.gov.au/v1/warnings'):
    x = g(u); print('BOM', u, (x or b'')[:300])
for u in ('https://mausam.imd.gov.in/api/current_wx_api.php', 'https://reports.imd.gov.in/'):
    x = g(u); print('IMD', u, (x or b'')[:200])

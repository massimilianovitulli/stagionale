"""One-off: ECMWF ENS open-data index entries and GEFS download timing."""
import urllib.request, json, time, collections, datetime as dt
def get(u, rng=None):
    h = {'User-Agent': 'SeasonWeatherz/1.0'}
    if rng: h['Range'] = 'bytes=%d-%d' % rng
    return urllib.request.urlopen(urllib.request.Request(u, headers=h), timeout=60).read()
for d in ('20261217', '20261218'):
    for hh in ('00', '12'):
        u = f'https://data.ecmwf.int/forecasts/{d}/{hh}z/ifs/0p25/enfo/{d}{hh}0000-12h-enfo-ef.index'
        try:
            L = [json.loads(l) for l in get(u).decode().strip().split('\n')]
            C = collections.Counter((x.get('type'), x.get('levtype'), x.get('param'), x.get('levelist', '')) for x in L)
            print('OK', u, len(L)); print(sorted(C.items())[:80]); print(L[0])
        except Exception as e: print('ERR', u, str(e)[:120])
u = 'https://noaa-gefs-pds.s3.amazonaws.com/gefs.20261217/12/atmos/pgrb2ap5/gep05.t12z.pgrb2a.0p50.f018'
t = time.time(); I = get(u + '.idx').decode(); print('idx', time.time() - t, len(I)); print('\n'.join(l for l in I.split('\n') if any(k in l for k in ('PRMSL', 'TMP:850', 'APCP', 'CRAIN', 'CSNOW', 'CFRZR', 'CICEP', 'MSLET'))))
L = I.strip().split('\n'); off = [int(l.split(':')[1]) for l in L]
for i, l in enumerate(L):
    if 'PRMSL' in l or 'TMP:850 mb' in l:
        t = time.time(); g = get(u, (off[i], off[i + 1] - 1)); print('range', len(g), round(time.time() - t, 2))
t = time.time(); g = get(u); print('whole file', len(g), round(time.time() - t, 2))

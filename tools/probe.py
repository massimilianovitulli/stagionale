"""probe: ECMWF AIFS ENS / single open data: paths, members, params at +24 and +240"""
import urllib.request, json, datetime as dt, collections
now = dt.datetime.utcnow()
for back in (8, 14, 20, 26):
    c = now - dt.timedelta(hours=back); c = c.replace(hour=c.hour // 12 * 12); d, h = c.strftime('%Y%m%d'), c.strftime('%H')
    for kind, path in (('aifs-ens', f'aifs-ens/0p25/enfo/{d}{h}0000-{{f}}h-enfo-ef'), ('aifs-single', f'aifs-single/0p25/oper/{d}{h}0000-{{f}}h-oper-fc')):
        for f in (24, 240):
            u = f'https://data.ecmwf.int/forecasts/{d}/{h}z/{path.format(f=f)}.index'
            try:
                L = [json.loads(l) for l in urllib.request.urlopen(u, timeout=30).read().decode().strip().split('\n')]
                P = collections.Counter((x.get('levtype'), x.get('param'), x.get('levelist', '')) for x in L); nums = {x.get('number') for x in L}
                print(kind, d, h, f, 'messaggi', len(L), 'membri', len(nums), 'esempio', sorted(P)[:40]); print('  tp?', [k for k in P if k[1] in ('tp', 'cp', 'sf', 'ptype', 'msl', '2t') or (k[1] == 't' and k[2] == '850')])
                print('  dimensione', sum(x['_length'] for x in L if (x.get('levtype'), x.get('param'), x.get('levelist', '')) in {('sfc','msl',''),('sfc','2t',''),('sfc','tp',''),('pl','t','850')}) / 1e6, 'MB')
            except Exception as e: print(kind, d, h, f, 'ERR', e)
    break

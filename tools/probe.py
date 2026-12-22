import sys, os, traceback, datetime as dt
sys.path.insert(0, 'tools'); sys.argv = ['x', '/tmp/o']
import mvdeep_eu as M
import json
r = dt.datetime(2026, 12, 21, 12)
import urllib.request
for b in M.EC:
    for s_ in (6, 84):
        uu=f'{b}/{r:%Y%m%d}/{r:%H}z/ifs/0p25/oper/{r:%Y%m%d%H}0000-{s_}h-oper-fc.index'
        try: print('OK', uu, len(urllib.request.urlopen(uu, timeout=30).read()))
        except Exception as e: print('ERR', uu, e)
base = M.EC[1]; u = lambda s, ext: f'{base}/{r:%Y%m%d}/{r:%H}z/ifs/0p25/oper/{r:%Y%m%d%H}0000-{s}h-oper-fc.{ext}'
L = [json.loads(l) for l in M.get(u(6, 'index')).decode().strip().split('\n')]
print([ (x.get('param'), x.get('levtype'), x.get('_length')) for x in L if x.get('param') in ('tp','sf')])
x = next(x for x in L if x.get('param') == 'tp')
raw = M.get(u(6, 'grib2'), (x['_offset'], x['_offset'] + x['_length'] - 1)); print(len(raw))
import eccodes
open('/tmp/a.grib2','wb').write(raw)
with open('/tmp/a.grib2','rb') as fh:
    g = eccodes.codes_grib_new_from_file(fh); print({k: eccodes.codes_get(g, k) for k in ('gridType','Ni','Nj','latitudeOfFirstGridPointInDegrees','latitudeOfLastGridPointInDegrees','longitudeOfFirstGridPointInDegrees','longitudeOfLastGridPointInDegrees')})
try: print([a.shape for a in M.grib_ll(raw)])
except Exception: traceback.print_exc()

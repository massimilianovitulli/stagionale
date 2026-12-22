import urllib.request, re, datetime as dt
B = 'https://smn-ar-wrf.s3.us-west-2.amazonaws.com/'
d = dt.datetime.utcnow()
x = urllib.request.urlopen(B + f'?list-type=2&prefix=DATA/WRF/DET/{d:%Y/%m/%d}/&delimiter=/', timeout=60).read().decode(); print('RUNS', re.findall(r'<Prefix>([^<]+)</Prefix>', x))
x = urllib.request.urlopen(B + f'?list-type=2&prefix=DATA/WRF/DET/{d:%Y/%m/%d}/00/', timeout=60).read().decode(); K = re.findall(r'<Key>([^<]+)</Key>', x); print('N', len(K), K[-3:], set(k.split('_')[1] for k in K))
u = B + 'DATA/WRF/DET/' + f'{d:%Y/%m/%d}/00/WRFDETAR_01H_{d:%Y%m%d}_00_024.nc'
open('/tmp/a.nc', 'wb').write(urllib.request.urlopen(u, timeout=120).read())
import netCDF4
n = netCDF4.Dataset('/tmp/a.nc'); print('DIMS', {k: len(v) for k, v in n.dimensions.items()})
for k, v in n.variables.items(): print('VAR', k, v.shape, getattr(v, 'units', ''), getattr(v, 'long_name', '')[:50])
print('ATTR', {k: str(getattr(n, k))[:80] for k in n.ncattrs()})
for k in n.variables:
    if 'lambert' in k.lower() or 'proj' in k.lower(): print('PROJ', k, {a: getattr(n.variables[k], a) for a in n.variables[k].ncattrs()})

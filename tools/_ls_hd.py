import re, urllib.request, datetime as dt
def g(u, t=60):
    try: return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0 foreclime'}), timeout=t).read()
    except Exception as e: return ('ERR ' + str(e)).encode()
L = lambda u: re.findall(r'href="([^"?]+)"', g(u).decode('utf8', 'replace'))
now = dt.datetime.utcnow() - dt.timedelta(hours=9); r = now.replace(hour=now.hour // 6 * 6, minute=0)
B = 'https://meteohub.agenziaitaliameteo.it/nwp/'; print('MH', L(B)); 
for m in ('ICON-2I_SURFACE_PRESSURE_LEVELS/', 'ICON_2I_RUC/'):
    a = L(B + m); print(m, a[:12]); d = [x for x in a if re.search(r'\d{10}', x)]
    if d: b = L(B + m + d[-1].split('/')[-2 if d[-1].endswith('/') else -1] + '/'); print(d[-1], b[:90]); 
H = 'https://dd.weather.gc.ca/today/model_hrdps/continental/2.5km/'; a = L(H + f'{r:%H}/024/'); print('HRDPS', len(a), sorted({re.sub(r'^.*HRDPS_(.*?)_RLat.*$', r'\1', x) for x in a if 'HRDPS' in x and 'ISBL' not in x}))
U = f'https://met-office-atmospheric-model-data.s3.eu-west-2.amazonaws.com/?list-type=2&prefix=uk-deterministic-2km/{r:%Y%m%dT%H00Z}/{r + dt.timedelta(hours=24):%Y%m%dT%H00Z}-&max-keys=400'
x = g(U).decode(); print('UKV', [(re.sub(r'^.*M-', '', k), s) for k, s in re.findall(r'<Key>([^<]*)</Key>.*?<Size>(\d+)', x)])
import netCDF4
b = g(f'https://smn-ar-wrf.s3.us-west-2.amazonaws.com/DATA/WRF/DET/{r:%Y/%m/%d/%H}/WRFDETAR_01H_{r:%Y%m%d_%H}_024.nc', 300); open('/tmp/s.nc', 'wb').write(b); print(len(b)); d = netCDF4.Dataset('/tmp/s.nc'); print('SMN', [(k, d[k].shape, getattr(d[k], 'units', ''), getattr(d[k], 'long_name', '')) for k in d.variables])
D = 'https://opendata.dwd.de/weather/nwp/v1/m/icon-d2/p/'; print('D2', L(D))

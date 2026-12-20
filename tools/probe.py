"""probe: which fields are in GEFS pgrb2sp25 (0.25°) and pgrb2bp5"""
import urllib.request, datetime as dt
d = (dt.datetime.utcnow() - dt.timedelta(hours=10)); h = d.hour // 6 * 6
for path in (f'pgrb2sp25/gep01.t{h:02d}z.pgrb2s.0p25.f024', f'pgrb2sp25/gep01.t{h:02d}z.pgrb2s.0p25.f240', f'pgrb2sp25/gep01.t{h:02d}z.pgrb2s.0p25.f246'):
    u = f'https://noaa-gefs-pds.s3.amazonaws.com/gefs.{d:%Y%m%d}/{h:02d}/atmos/{path}.idx'
    try: L = urllib.request.urlopen(u, timeout=30).read().decode().strip().split('\n'); print(path, len(L)); [print('  ', l) for l in L]
    except Exception as e: print(path, 'ERR', e)

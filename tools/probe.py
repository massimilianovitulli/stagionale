import urllib.request, re
def head(u):
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Foreclime', 'Range': 'bytes=0-99'}), timeout=60); print('ok', u, r.headers.get('Content-Range'), r.headers.get('Last-Modified'))
    except Exception as e: print('NO', u, repr(e)[:120])
for y in (1991, 2010, 2025, 2026):
    for v in ('cpc_global_temp/tmin', 'cpc_global_temp/tmax', 'cpc_global_precip/precip'): head(f'https://downloads.psl.noaa.gov/Datasets/{v}.{y}.nc')
for v in ('tasmin', 'tasmax'): head(f'https://os.zhdk.cloud.switch.ch/chelsav2/GLOBAL/climatologies/1981-2010/{v}/CHELSA_{v}_01_1981-2010_V.2.1.tif')
head('https://www.ncei.noaa.gov/pub/data/ghcn/daily/by_year/2022.csv.gz'); head('https://noaa-ghcn-pds.s3.amazonaws.com/csv.gz/2022.csv.gz')
